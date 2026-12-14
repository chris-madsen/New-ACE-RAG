"""Stream pinned native CodeGraph operations between the trusted Runner and its task pod."""
from __future__ import annotations

import argparse
from collections.abc import Callable
from importlib import import_module
import os
import posixpath
import re
import shlex
import sys
import threading
from typing import BinaryIO, Protocol, cast, runtime_checkable

TASK_NAMESPACE = "ACE_HARBOR_TASK_NAMESPACE"
TASK_POD = "ACE_HARBOR_TASK_POD"
TASK_UID = "ACE_HARBOR_TASK_POD_UID"
_NAME = re.compile(r"[a-z0-9](?:[-a-z0-9]{0,61}[a-z0-9])?\Z")


def _identity(environment: dict[str, str]) -> tuple[str, str, str]:
    namespace = environment.get(TASK_NAMESPACE, "")
    pod = environment.get(TASK_POD, "")
    uid = environment.get(TASK_UID, "")
    if not _NAME.fullmatch(namespace) or not _NAME.fullmatch(pod) or not re.fullmatch(r"[a-f0-9-]{36}", uid):
        raise ValueError("Harbor task Kubernetes identity is malformed")
    return namespace, pod, uid


def _workspace(environment: dict[str, str]) -> str:
    root = environment.get("ACE_HARBOR_TASK_WORKSPACE_ROOT", "")
    if (not root.startswith("/workspace/") or posixpath.normpath(root) != root
            or ".." in root.split("/")):
        raise ValueError("Invalid task workspace")
    return root


def prepare_index_command() -> str:
    """Original CodeGraph lifecycle, executed in the task's bound cwd."""
    binary = "env CODEGRAPH_TELEMETRY=0 /opt/codegraph/bin/codegraph"
    return (
        f"if test -d .codegraph; then {binary} sync --quiet . >&2; "
        f"else {binary} init --yes --local-only . >&2; fi && "
        f"{binary} status --json ."
    )


def remote_command(mode: str, environment: dict[str, str], tool: str | None = None) -> list[str]:
    if mode != "mcp" or tool is not None:
        raise ValueError("Only original CodeGraph stdio is supported")
    _identity(environment)
    root = _workspace(environment)
    shell = (
        f"cd -- {shlex.quote(root)} && "
        # Use the upstream adaptive budget and exact node reader, not a local truncator.
        "exec env CODEGRAPH_TELEMETRY=0 CODEGRAPH_MCP_TOOLS=explore,node CODEGRAPH_EXPLORE_MAX_CHARS=12000 "
        "/opt/codegraph/bin/codegraph serve --mcp --no-telemetry --path "
        + shlex.quote(root)
    )
    return ["/bin/sh", "-c", shell]


def _attribute(value: object, name: str) -> object:
    return cast(object, getattr(value, name, None))


def _method(value: object, name: str) -> Callable[..., object]:
    method = _attribute(value, name)
    if not callable(method):
        raise TypeError(f"Kubernetes SDK operation unavailable: {name}")
    return method


def validate_pod(api: object, namespace: str, pod_name: str, expected_uid: str) -> None:
    pod = _method(api, "read_namespaced_pod")(name=pod_name, namespace=namespace)
    metadata = _attribute(pod, "metadata")
    spec = _attribute(pod, "spec")
    raw_containers = _attribute(spec, "containers")
    containers = cast(list[object], raw_containers) if isinstance(raw_containers, list) else []
    container = containers[0] if len(containers) == 1 else None
    pod_security = _attribute(spec, "security_context")
    container_security = _attribute(container, "security_context")
    run_as_user = _attribute(container_security, "run_as_user")
    if run_as_user is None:
        run_as_user = _attribute(pod_security, "run_as_user")
    image = _attribute(container, "image")
    volumes = _attribute(spec, "volumes")
    # The task-side CBM paths are under /root; do not rely on the image USER.
    checks = [
        ("namespace", _attribute(metadata, "namespace") == namespace),
        ("uid", _attribute(metadata, "uid") == expected_uid),
        ("service_account_name", _attribute(spec, "service_account_name") == "new-ace-harbor-task"),
        ("automount_service_account_token", _attribute(spec, "automount_service_account_token") is False),
        ("container_count", container is not None),
        ("run_as_user", type(run_as_user) is int and run_as_user == 0),
        (
            "image_digest",
            container is not None
            and isinstance(image, str)
            and re.fullmatch(r".+@sha256:[a-f0-9]{64}", image) is not None,
        ),
        # Kubernetes defaults a digest-pinned image to IfNotPresent.
        (
            "image_pull_policy",
            container is not None
            and _attribute(container, "image_pull_policy") in ("Never", "IfNotPresent"),
        ),
        ("volumes", volumes is None or (isinstance(volumes, list) and not volumes)),
    ]
    mismatches = [name for name, matches in checks if not matches]
    if mismatches:
        raise RuntimeError(
            "Harbor task pod identity does not match the workspace-only contract: "
            + ", ".join(mismatches)
        )


@runtime_checkable
class BinaryStream(Protocol):
    def is_open(self) -> bool: ...
    def update(self, *, timeout: float) -> None: ...
    def write_stdin(self, data: bytes) -> None: ...
    def read_stdout(self, *, timeout: float) -> object: ...
    def read_stderr(self, *, timeout: float) -> object: ...
    def close(self) -> None: ...
    @property
    def returncode(self) -> object: ...


def _set_connection_state(ws: object, field: str, connected: bool) -> None:
    if type(_attribute(ws, field)) is not bool:
        raise TypeError("Invalid Kubernetes SDK connection state")
    setattr(ws, field, connected)


def _update(ws: BinaryStream, timeout: float) -> None:
    """Drain TLS plaintext already buffered by OpenSSL before polling the fd."""
    socket = _attribute(ws, "sock")
    transport = _attribute(socket, "sock")
    pending = _attribute(transport, "pending")
    if not ws.is_open() or pending is None:
        ws.update(timeout=timeout)
        return
    if not callable(pending):
        raise TypeError("Invalid Kubernetes stream TLS transport")
    buffered = pending()
    if type(buffered) is not int or buffered < 0:
        raise TypeError("Invalid Kubernetes stream TLS buffer size")
    if not buffered:
        ws.update(timeout=timeout)
        return

    # Kubernetes SDK 35.0.0 WSClient.update polls only the underlying fd.
    # Reuse websocket-client's frame decoder and original SDK channel buffers.
    sdk = import_module("kubernetes.stream.ws_client")
    abnf = _attribute(import_module("websocket"), "ABNF")
    decoded = _method(socket, "recv_data_frame")(True)
    if not isinstance(decoded, tuple):
        raise TypeError("Invalid Kubernetes stream frame")
    parts = cast(tuple[object, ...], decoded)
    if len(parts) != 2:
        raise TypeError("Invalid Kubernetes stream frame")
    opcode, frame = parts
    if opcode == _attribute(abnf, "OPCODE_CLOSE"):
        _set_connection_state(ws, "_connected", False)
    elif opcode in (_attribute(abnf, "OPCODE_BINARY"), _attribute(abnf, "OPCODE_TEXT")):
        payload = _attribute(frame, "data")
        if not isinstance(payload, bytes):
            raise TypeError("Kubernetes binary stream returned a non-binary frame")
        if len(payload) <= 1:
            return
        channel, data = payload[0], payload[1:]
        channels = _attribute(ws, "_channels")
        if not isinstance(channels, dict):
            raise TypeError("Invalid Kubernetes stream channel buffer")
        buffers = cast(dict[object, object], channels)
        previous = buffers.get(channel, b"")
        if not isinstance(previous, bytes):
            raise TypeError("Invalid Kubernetes binary channel buffer")
        if channel in (_attribute(sdk, "STDOUT_CHANNEL"), _attribute(sdk, "STDERR_CHANNEL")):
            _method(_attribute(ws, "_all"), "write")(data)
        buffers[channel] = previous + data


def _write_output(stream: BinaryIO, data: object) -> None:
    # The pinned SDK returns an empty str even in binary mode when no frame is ready.
    if isinstance(data, bytes):
        if data:
            stream.write(data)
            stream.flush()
    elif data != "":
        raise TypeError("Kubernetes stream returned non-binary output")


def _stdio(ws: BinaryStream, mode: str, *, workspace_root: str | None = None) -> int:
    input_done = threading.Event()
    input_error: list[BaseException] = []

    def send_input() -> None:
        try:
            read = _method(sys.stdin.buffer, "read1")
            while True:
                data = read(65536)
                if not isinstance(data, bytes):
                    raise TypeError("CodeGraph stdin is not binary")
                if not data:
                    break
                ws.write_stdin(data)
        except BaseException as error:
            input_error.append(error)
        finally:
            input_done.set()

    sender = threading.Thread(target=send_input, name="new-ace-codegraph-stdin", daemon=True)
    sender.start()
    try:
        while ws.is_open():
            # A rejected hook/CLI request never reaches the remote read.
            # Close promptly instead of waiting indefinitely for its output.
            if input_done.is_set() and input_error:
                raise RuntimeError("CodeGraph task stream failed") from input_error[0]
            _update(ws, timeout=0.25)
            # SDK reads default to an unbounded wait when a channel is empty.
            output = ws.read_stdout(timeout=0)
            error_output = ws.read_stderr(timeout=0)
            _write_output(sys.stdout.buffer, output)
            _write_output(sys.stderr.buffer, error_output)
            if mode == "mcp" and input_done.is_set():
                ws.close()
        if input_error:
            raise RuntimeError("CodeGraph task stream failed") from input_error[0]
        return_code = ws.returncode
        if type(return_code) is not int:
            raise RuntimeError("CodeGraph task stream returned no exit status")
        return return_code
    finally:
        if ws.is_open():
            ws.close()


def run(mode: str, *, tool: str | None = None, environment: dict[str, str] | None = None,
        api: object = None, stream_fn: Callable[..., object] | None = None) -> int:
    env = dict(os.environ if environment is None else environment)
    namespace, pod_name, pod_uid = _identity(env)
    command = remote_command(mode, env, tool)
    if api is None or stream_fn is None:
        _method(import_module("kubernetes.config"), "load_incluster_config")()
        api = _method(import_module("kubernetes.client"), "CoreV1Api")()
        stream_fn = _method(import_module("kubernetes.stream"), "stream")
    validate_pod(api, namespace, pod_name, pod_uid)
    ws = stream_fn(
        _method(api, "connect_get_namespaced_pod_exec"),
        pod_name,
        namespace,
        command=command,
        stdin=True,
        stdout=True,
        stderr=True,
        tty=False,
        _preload_content=False,
        binary=True,
    )
    if not isinstance(ws, BinaryStream):
        raise TypeError("Kubernetes exec did not return a binary stream")
    return _stdio(ws, mode, workspace_root=_workspace(env))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("mcp",))
    parser.add_argument("--quiet", action="store_true")
    parser.add_argument("tool", nargs="?")
    arguments = parser.parse_args()
    try:
        mode, tool = _attribute(arguments, "mode"), _attribute(arguments, "tool")
        if not isinstance(mode, str) or (tool is not None and not isinstance(tool, str)):
            raise ValueError("Invalid CodeGraph operation")
        code = run(mode, tool=tool)
    except Exception:
        sys.stderr.write("CodeGraph task stream failed closed.\n")
        raise SystemExit(1) from None
    raise SystemExit(code)


if __name__ == "__main__":
    main()
