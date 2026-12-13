"""Stream pinned native CodeGraph operations between the trusted Runner and its task pod."""
from __future__ import annotations

import argparse
import json
import os
import posixpath
import re
import shlex
import sys
import threading
from typing import Any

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
        "exec env CODEGRAPH_TELEMETRY=0 /opt/codegraph/bin/codegraph serve --mcp --no-telemetry --path "
        + shlex.quote(root)
    )
    return ["/bin/sh", "-c", shell]


def _validate_pod(api: Any, namespace: str, pod_name: str, expected_uid: str) -> None:
    pod = api.read_namespaced_pod(name=pod_name, namespace=namespace)
    metadata = pod.metadata
    spec = pod.spec
    containers = spec.containers or []
    container = containers[0] if len(containers) == 1 else None
    pod_security = getattr(spec, "security_context", None)
    container_security = getattr(container, "security_context", None)
    run_as_user = getattr(container_security, "run_as_user", None)
    if run_as_user is None:
        run_as_user = getattr(pod_security, "run_as_user", None)
    # The task-side CBM paths are under /root; do not rely on the image USER.
    checks = [
        ("namespace", metadata.namespace == namespace),
        ("uid", metadata.uid == expected_uid),
        ("service_account_name", spec.service_account_name == "new-ace-harbor-task"),
        ("automount_service_account_token", spec.automount_service_account_token is False),
        ("container_count", container is not None),
        ("run_as_user", run_as_user == 0),
        (
            "image_digest",
            container is not None
            and isinstance(container.image, str)
            and re.fullmatch(r".+@sha256:[a-f0-9]{64}", container.image) is not None,
        ),
        # Harbor's GKE pod leaves this unset; Kubernetes defaults a digest-pinned
        # image to IfNotPresent. Both policies keep the image identity immutable.
        (
            "image_pull_policy",
            container is not None
            and container.image_pull_policy in {"Never", "IfNotPresent"},
        ),
        ("volumes", not spec.volumes),
    ]
    mismatches = [name for name, matches in checks if not matches]
    if mismatches:
        raise RuntimeError(
            "Harbor task pod identity does not match the workspace-only contract: "
            + ", ".join(mismatches)
        )


def _update(ws: Any, timeout: float) -> None:
    """Drain TLS plaintext already buffered by OpenSSL before polling the fd."""
    transport = getattr(getattr(ws, "sock", None), "sock", None)
    pending = getattr(transport, "pending", None)
    if not ws.is_open() or pending is None or not pending():
        ws.update(timeout=timeout)
        return

    # Kubernetes SDK 35.0.0 WSClient.update polls only the underlying fd.
    # Reuse websocket-client's frame decoder; retain the SDK channel buffers
    # and exit-status contract when the next frame is already in TLS memory.
    from kubernetes.stream.ws_client import STDERR_CHANNEL, STDOUT_CHANNEL
    from websocket import ABNF

    opcode, frame = ws.sock.recv_data_frame(True)
    if opcode == ABNF.OPCODE_CLOSE:
        ws._connected = False
    elif opcode in (ABNF.OPCODE_BINARY, ABNF.OPCODE_TEXT) and len(frame.data) > 1:
        channel, data = frame.data[0], frame.data[1:]
        if channel in (STDOUT_CHANNEL, STDERR_CHANNEL):
            ws._all.write(data)
        ws._channels[channel] = ws._channels.get(channel, b"") + data


def _stdio(ws: Any, mode: str, *, workspace_root: str | None = None) -> int:
    input_done = threading.Event()
    input_error: list[BaseException] = []

    def send_input() -> None:
        try:
            while data := sys.stdin.buffer.read1(65536):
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
            if output:
                sys.stdout.buffer.write(output)
                sys.stdout.buffer.flush()
            if error_output:
                sys.stderr.buffer.write(error_output)
                sys.stderr.buffer.flush()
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
        api: Any = None, stream_fn=None) -> int:
    env = dict(os.environ if environment is None else environment)
    namespace, pod_name, pod_uid = _identity(env)
    command = remote_command(mode, env, tool)
    if api is None or stream_fn is None:
        from kubernetes import client, config
        from kubernetes.stream import stream
        config.load_incluster_config()
        api = client.CoreV1Api()
        stream_fn = stream
    _validate_pod(api, namespace, pod_name, pod_uid)
    ws = stream_fn(
        api.connect_get_namespaced_pod_exec,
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
    return _stdio(ws, mode, workspace_root=_workspace(env))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("mcp",))
    parser.add_argument("--quiet", action="store_true")
    parser.add_argument("tool", nargs="?")
    arguments = parser.parse_args()
    try:
        code = run(arguments.mode, tool=arguments.tool)
    except Exception:
        sys.stderr.write("CodeGraph task stream failed closed.\n")
        raise SystemExit(1)
    raise SystemExit(code)


if __name__ == "__main__":
    main()
