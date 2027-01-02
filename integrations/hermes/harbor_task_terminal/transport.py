"""Bounded Unix socket transport for trusted Hermes task execution."""

from __future__ import annotations
import asyncio
from dataclasses import dataclass
import json
import os
import posixpath
import re
import socket
import stat
from pathlib import Path
from collections.abc import Awaitable, Callable
from typing import Literal, Protocol, TypedDict, cast, runtime_checkable

MAX_REQUEST_BYTES = 1_048_576
MAX_OUTPUT_BYTES = 4_194_304
MAX_TIMEOUT_SECONDS = 300
_SANDBOX_RE = re.compile(r"hermes-[a-f0-9]{16}\Z")
SUBAGENT_POD_ISOLATION_ENV = "ACE_HARBOR_SUBAGENT_POD_ISOLATION"
BrokerOperation = Literal["spawn", "exec", "pause", "delete"]


class BrokerResponse(TypedDict):
    version: int
    stdout: str
    stderr: str
    returnCode: int


@dataclass(frozen=True, slots=True)
class BrokerRequest:
    version: int
    operation: BrokerOperation
    sandbox: str | None
    command: str
    cwd: str
    timeout_sec: float
    stdin_data: bytes | None


@runtime_checkable
class SandboxHandler(Protocol):
    async def spawn(self, sandbox: str, timeout: float, /) -> object: ...
    async def execute(
        self,
        sandbox: str,
        command: str,
        cwd: str,
        timeout: float,
        stdin_data: bytes | None,
        /,
    ) -> object: ...
    async def delete(self, sandbox: str, timeout: float, /) -> object: ...
    async def close(self) -> None: ...


def _object(value: object) -> dict[object, object]:
    if not isinstance(value, dict):
        raise ValueError("invalid broker object")
    return cast(dict[object, object], value)


def _validate_workspace_and_cwd(workspace_root: object, cwd: object) -> str:
    if (
        not isinstance(workspace_root, str)
        or "\x00" in workspace_root
        or not workspace_root.startswith("/")
        or posixpath.normpath(workspace_root) != workspace_root
        or any(part in {"", ".", ".."} for part in workspace_root.split("/")[1:])
    ):
        raise ValueError("invalid task workspace root")
    if (
        not isinstance(cwd, str)
        or "\x00" in cwd
        or not cwd.startswith("/")
        or posixpath.normpath(cwd) != cwd
    ):
        raise ValueError("invalid task working directory")
    if cwd != workspace_root and not cwd.startswith(workspace_root.rstrip("/") + "/"):
        raise ValueError("working directory is outside task workspace")
    return cwd


def validate_broker_request(
    value: object, workspace_root: object = "/workspace"
) -> BrokerRequest:
    mapping = _object(value)
    version = mapping.get("version")
    if type(version) is not int or version not in (1, 2):
        raise ValueError("unsupported protocol")
    if version == 1:
        if set(mapping) != {"version", "command", "cwd", "timeoutSec", "stdinData"}:
            raise ValueError("invalid request schema")
        operation: BrokerOperation = "exec"
        sandbox: str | None = None
    else:
        if set(mapping) != {
            "version",
            "operation",
            "sandbox",
            "command",
            "cwd",
            "timeoutSec",
            "stdinData",
        }:
            raise ValueError("invalid request schema")
        raw_op = mapping["operation"]
        if raw_op == "spawn":
            operation = "spawn"
        elif raw_op == "exec":
            operation = "exec"
        elif raw_op == "pause":
            operation = "pause"
        elif raw_op == "delete":
            operation = "delete"
        else:
            raise ValueError("invalid operation")
        raw_sandbox = mapping["sandbox"]
        if not isinstance(raw_sandbox, str) or _SANDBOX_RE.fullmatch(raw_sandbox) is None:
            raise ValueError("invalid sandbox identity")
        sandbox = raw_sandbox
    raw_command, cwd_raw, timeout, stdin = (
        mapping["command"],
        mapping["cwd"],
        mapping["timeoutSec"],
        mapping["stdinData"],
    )
    if operation == "exec":
        if (
            not isinstance(raw_command, str)
            or not raw_command
            or "\x00" in raw_command
            or len(raw_command.encode()) > 65536
        ):
            raise ValueError("invalid command")
        command = raw_command
    else:
        if raw_command != "":
            raise ValueError("lifecycle request cannot carry a command")
        command = ""
    cwd = _validate_workspace_and_cwd(workspace_root, cwd_raw)
    if (
        isinstance(timeout, bool)
        or not isinstance(timeout, (int, float))
        or not 0 < timeout <= MAX_TIMEOUT_SECONDS
    ):
        raise ValueError("invalid timeout")
    if operation != "exec" and stdin is not None:
        raise ValueError("lifecycle request cannot carry stdin")
    if stdin is not None and (
        not isinstance(stdin, str) or len(stdin.encode()) > 524288
    ):
        raise ValueError("invalid stdin")
    return BrokerRequest(
        version=version,
        operation=operation,
        sandbox=sandbox,
        command=command,
        cwd=cwd,
        timeout_sec=float(timeout),
        stdin_data=stdin.encode() if stdin is not None else None,
    )


def validate_request(
    value: object, workspace_root: object = "/workspace"
) -> tuple[str, str, float, bytes | None]:
    request = validate_broker_request(value, workspace_root)
    if request.version != 1:
        raise ValueError("unsupported protocol")
    return request.command, request.cwd, request.timeout_sec, request.stdin_data


def validate_result(value: object) -> BrokerResponse:
    value = _object(value)
    out, err, code = (
        value.get("stdout", ""),
        value.get("stderr", ""),
        value.get("return_code"),
    )
    if not isinstance(out, str) or not isinstance(err, str) or type(code) is not int:
        raise ValueError("invalid Harbor result")
    if (
        len(out) > MAX_OUTPUT_BYTES
        or len(err) > MAX_OUTPUT_BYTES
        or len(out.encode()) > MAX_OUTPUT_BYTES
        or len(err.encode()) > MAX_OUTPUT_BYTES
    ):
        return {
            "version": 1,
            "stdout": "",
            "stderr": "task output exceeds limit",
            "returnCode": 125,
        }
    return {"version": 1, "stdout": out, "stderr": err, "returnCode": code}


class HarborTaskExecBroker:
    def __init__(
        self,
        socket_path: str | Path,
        execute: Callable[[str, str, float, bytes | None], Awaitable[object]],
        workspace_root: str = "/workspace",
        *,
        sandbox_handler: SandboxHandler | None = None,
    ) -> None:
        self.socket_path: Path = Path(socket_path)
        self.execute: Callable[[str, str, float, bytes | None], Awaitable[object]] = (
            execute
        )
        self.workspace_root: str = workspace_root
        self.sandbox_handler: SandboxHandler | None = sandbox_handler
        self.server: asyncio.Server | None = None
        self.identity: tuple[int, int] | None = None
        self._active: set[asyncio.Task[object]] = set()

    async def start(self) -> None:
        if (
            self.server is not None
            or self.socket_path.exists()
            or self.socket_path.is_symlink()
        ):
            raise RuntimeError("broker socket path already in use")
        self.socket_path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        parent_info = self.socket_path.parent.stat()
        if not stat.S_ISDIR(parent_info.st_mode) or parent_info.st_uid != os.getuid():
            raise RuntimeError("broker socket parent must be an owner-private directory")
        os.chmod(self.socket_path.parent, 0o700)
        # Parent is already owner-only (0700), preventing non-owner connects without
        # mutating the process-global umask across an asyncio yield point.
        self.server = await asyncio.start_unix_server(
            self._handle, path=str(self.socket_path), limit=MAX_REQUEST_BYTES + 1
        )
        os.chmod(self.socket_path, 0o600)
        info = self.socket_path.lstat()
        if not stat.S_ISSOCK(info.st_mode):
            await self.close()
            raise RuntimeError("broker did not create Unix socket")
        self.identity = (info.st_dev, info.st_ino)

    @property
    def active_requests(self) -> int:
        return len(self._active)

    async def close(self) -> None:
        server = self.server
        if server is not None:
            server.close()
            self.server = None
        # wait_closed can itself await accepted connections on Python 3.13.
        # Cancel and drain request handlers before awaiting server shutdown.
        # Closing the listening socket does not cancel requests already accepted.
        # Do not let an in-flight task continue after the trusted Runner closes.
        current = cast(asyncio.Task[object] | None, asyncio.current_task())
        pending = [task for task in self._active if task is not current]
        for task in pending:
            task.cancel()
        if pending:
            await asyncio.gather(*pending, return_exceptions=True)
        if server is not None:
            await server.wait_closed()
        try:
            info = self.socket_path.lstat()
        except FileNotFoundError:
            info = None
        if (
            info is not None
            and stat.S_ISSOCK(info.st_mode)
            and self.identity == (info.st_dev, info.st_ino)
        ):
            self.socket_path.unlink()
        self.identity = None
        if self.sandbox_handler is not None:
            await self.sandbox_handler.close()

    async def _handle(
        self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        task = cast(asyncio.Task[object] | None, asyncio.current_task())
        if task is not None:
            self._active.add(task)
        try:
            await self._serve_request(reader, writer)
        finally:
            writer.close()
            try:
                await writer.wait_closed()
            except (ConnectionError, OSError):
                pass
            if task is not None:
                self._active.discard(task)

    async def _dispatch_request(self, request: BrokerRequest) -> object:
        handler = self.sandbox_handler
        if request.version == 2 and handler is not None and request.sandbox is not None:
            if request.operation == "spawn":
                return await handler.spawn(request.sandbox, request.timeout_sec)
            if request.operation == "exec":
                return await handler.execute(
                    request.sandbox,
                    request.command,
                    request.cwd,
                    request.timeout_sec,
                    request.stdin_data,
                )
            if request.operation == "delete":
                return await handler.delete(request.sandbox, request.timeout_sec)
            return {"stdout": "", "stderr": "", "return_code": 0}
        if request.operation == "exec":
            return await self.execute(
                request.command, request.cwd, request.timeout_sec, request.stdin_data
            )
        if request.operation == "spawn":
            return await self.execute("true", request.cwd, request.timeout_sec, None)
        return {"stdout": "", "stderr": "", "return_code": 0}

    async def _serve_request(
        self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        response: BrokerResponse
        try:
            raw = await asyncio.wait_for(reader.readline(), timeout=30.0)
            if not raw or len(raw) > MAX_REQUEST_BYTES or not raw.endswith(b"\n"):
                raise ValueError()
            request = validate_broker_request(
                cast(object, json.loads(raw)), self.workspace_root
            )
        except (ValueError, TypeError, json.JSONDecodeError, asyncio.LimitOverrunError, TimeoutError):
            response = {
                "version": 1,
                "stdout": "",
                "stderr": "invalid task request",
                "returnCode": 2,
            }
        else:
            exec_task: asyncio.Task[object] = asyncio.create_task(
                asyncio.wait_for(self._dispatch_request(request), request.timeout_sec)
            )
            disconnect_task: asyncio.Task[bytes] = asyncio.create_task(reader.read(1))
            try:
                done, _ = await asyncio.wait(
                    {exec_task, disconnect_task}, return_when=asyncio.FIRST_COMPLETED
                )
                if disconnect_task in done and exec_task not in done:
                    # Client disconnected (or sent unexpected extra bytes) before completion:
                    # cancel the remote command so it cannot race with subsequent turns.
                    return
                try:
                    result = exec_task.result()
                except TimeoutError:
                    result = {
                        "stdout": "",
                        "stderr": "task command timed out",
                        "return_code": 124,
                    }
                response = validate_result(result)
            except Exception:
                response = {
                    "version": 1,
                    "stdout": "",
                    "stderr": "task execution failed",
                    "returnCode": 1,
                }
            finally:
                for task in (exec_task, disconnect_task):
                    if not task.done():
                        task.cancel()
                    try:
                        await task
                    except BaseException:
                        pass
        try:
            wire = json.dumps(response, separators=(",", ":"), ensure_ascii=False).encode() + b"\n"
            # JSON escaping can exceed the raw stdout/stderr limit.
            if len(wire) > MAX_OUTPUT_BYTES * 2 + 1024:
                wire = b'{"version":1,"stdout":"","stderr":"task output exceeds limit","returnCode":125}\n'
            writer.write(wire)
            await asyncio.wait_for(writer.drain(), timeout=30.0)
        except (ConnectionError, OSError, TimeoutError):
            pass


def request_once(
    socket_path: str | Path,
    value: object,
    timeout_seconds: float,
    workspace_root: str = "/workspace",
) -> BrokerResponse:
    request = validate_broker_request(value, workspace_root)
    wire_request: dict[str, object] = {
        "version": request.version,
        "command": request.command,
        "cwd": request.cwd,
        "timeoutSec": request.timeout_sec,
        "stdinData": request.stdin_data.decode() if request.stdin_data is not None else None,
    }
    if request.version == 2:
        wire_request["operation"] = request.operation
        wire_request["sandbox"] = request.sandbox
    payload = (
        json.dumps(
            wire_request,
            separators=(",", ":"),
            ensure_ascii=False,
        ).encode()
        + b"\n"
    )
    if len(payload) > MAX_REQUEST_BYTES:
        raise ValueError("request exceeds limit")
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as conn:
        conn.settimeout(timeout_seconds)
        conn.connect(str(socket_path))
        conn.sendall(payload)
        chunks = bytearray()
        maximum = MAX_OUTPUT_BYTES * 2 + 1024
        while True:
            part = conn.recv(min(65536, maximum + 1 - len(chunks)))
            if not part:
                break
            chunks.extend(part)
            if len(chunks) > maximum:
                raise ValueError("response exceeds limit")
    if not chunks.endswith(b"\n"):
        raise ConnectionError("incomplete broker response")
    return validate_response(cast(object, json.loads(chunks[:-1])))


def validate_response(value: object) -> BrokerResponse:
    response = _object(value)
    if set(response) != {"version", "stdout", "stderr", "returnCode"}:
        raise ValueError("invalid broker response")
    version, stdout, stderr, code = (
        response["version"],
        response["stdout"],
        response["stderr"],
        response["returnCode"],
    )
    if (
        type(version) is not int
        or version != 1
        or not isinstance(stdout, str)
        or not isinstance(stderr, str)
        or type(code) is not int
    ):
        raise ValueError("invalid broker response")
    return {"version": version, "stdout": stdout, "stderr": stderr, "returnCode": code}


def dispatch_main(argv: list[str]) -> int:
    """Upstream Dispatch program: route primary and isolated child sandboxes through the broker."""
    import shlex
    import sys

    if len(argv) < 2 or _SANDBOX_RE.fullmatch(argv[1]) is None:
        return 2
    operation, sandbox, *command = argv
    isolated = os.environ.get(SUBAGENT_POD_ISOLATION_ENV) == "1"
    if operation == "pause" and not command:
        return 0
    if operation == "delete" and not command:
        if not isolated:
            return 0
    elif operation == "spawn" and not command:
        if not isolated:
            command = ["true"]
    elif operation != "exec" or not command:
        return 2
    root = os.environ["ACE_HARBOR_TASK_WORKSPACE_ROOT"]
    raw = b""
    if operation == "exec":
        raw = sys.stdin.buffer.read(524289)
        if len(raw) > 524288:
            raise ValueError("dispatch stdin exceeds transport capacity")
    raw_timeout = os.environ.get("HERMES_SANDBOX_TIMEOUT")
    if raw_timeout is None or raw_timeout == "":
        timeout_sec = MAX_TIMEOUT_SECONDS
    else:
        if not raw_timeout.isdigit():
            raise ValueError("invalid dispatch timeout")
        parsed_timeout = int(raw_timeout)
        if parsed_timeout <= 0:
            raise ValueError("invalid dispatch timeout")
        timeout_sec = min(parsed_timeout, MAX_TIMEOUT_SECONDS)
    # Do not forward Dispatch passthrough values or synchronize host credentials.
    request: dict[str, object]
    if isolated:
        request = {
            "version": 2,
            "operation": operation,
            "sandbox": sandbox,
            "command": shlex.join(command) if operation == "exec" else "",
            "cwd": root,
            "timeoutSec": timeout_sec,
            "stdinData": raw.decode("utf-8") if raw else None,
        }
    else:
        request = {
            "version": 1,
            "command": shlex.join(command),
            "cwd": root,
            "timeoutSec": timeout_sec,
            "stdinData": raw.decode("utf-8") if raw else None,
        }
    result = request_once(
        os.environ["ACE_HARBOR_TASK_SOCKET"],
        request,
        timeout_sec + 10,
        workspace_root=root,
    )
    sys.stdout.write(result["stdout"])
    sys.stderr.write(result["stderr"])
    return result["returnCode"]


if __name__ == "__main__":
    import sys

    raise SystemExit(dispatch_main(sys.argv[1:]))
