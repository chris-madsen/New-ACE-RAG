from __future__ import annotations

import asyncio
from collections.abc import Callable
import hashlib
import json
from types import SimpleNamespace
import os
import sys
import tempfile
import unittest
from pathlib import Path
from typing import cast, final
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from integrations.hermes.harbor_task_terminal.transport import (
    HarborTaskExecBroker,
    request_once,
    validate_request,
    validate_response,
)


@final
class HarborTaskTerminalTransportTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.socket = Path(self.temp.name) / "task.sock"
        self.calls: list[tuple[str, str, float, bytes | None]] = []

        async def execute(command: str, cwd: str, timeout_sec: float, stdin_data: bytes | None) -> object:
            self.calls.append((command, cwd, timeout_sec, stdin_data))
            return {"stdout": "remote output\n", "stderr": "", "return_code": 0}

        self.broker = HarborTaskExecBroker(self.socket, execute)
        await self.broker.start()

    async def asyncTearDown(self) -> None:
        await self.broker.close()
        self.temp.cleanup()

    async def test_dispatch_program_passes_argv_and_stdin_through_bound_broker(self) -> None:
        import subprocess
        program = str(Path(__file__).resolve().parents[1] / "integrations/hermes/harbor_task_terminal/transport.py")
        env = {**os.environ, "ACE_HARBOR_TASK_SOCKET": str(self.socket),
               "ACE_HARBOR_TASK_WORKSPACE_ROOT": "/workspace"}
        async def run(*args: str, payload: bytes = b"") -> subprocess.CompletedProcess[bytes]:
            return await asyncio.to_thread(subprocess.run, [sys.executable, program, *args],
                                           input=payload, capture_output=True, env=env, check=False)
        sandbox = "hermes-" + "a" * 16
        result = await run("exec", sandbox, "bash", "-c", "cat", payload=b"fixture")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout, b"remote output\n")
        self.assertEqual(self.calls, [("bash -c cat", "/workspace", 300, b"fixture")])
        self.assertEqual((await run("delete", sandbox)).returncode, 0)
        self.assertEqual(len(self.calls), 1, "Dispatch must not delete Harbor's pod")

    async def test_v1_request_executes_only_through_bound_harbor_environment(self) -> None:
        response = await asyncio.to_thread(request_once, self.socket, {
            "version": 1, "command": "pwd", "cwd": "/workspace",
            "timeoutSec": 20, "stdinData": None,
        }, 5)
        self.assertEqual(response, {"version": 1, "stdout": "remote output\n", "stderr": "", "returnCode": 0})
        self.assertEqual(self.calls, [("pwd", "/workspace", 20, None)])
        self.assertEqual(self.socket.stat().st_mode & 0o777, 0o600)

    async def test_rejects_environment_injection_and_path_escape(self) -> None:
        for extra in [
            {"env": {"HERMES_AUTH_JSON_PATH": "/tmp/auth.json"}},
            {"cwd": "/workspace/../tmp"},
        ]:
            request = {"version": 1, "command": "pwd", "cwd": "/workspace", "timeoutSec": 20, "stdinData": None, **extra}
            with self.subTest(extra=extra), self.assertRaises((ValueError, RuntimeError)):
                await asyncio.to_thread(request_once, self.socket, request, 5)
        self.assertEqual(self.calls, [])

    async def test_rejects_oversized_request_without_dispatch(self) -> None:
        request = {"version": 1, "command": "x" * (2 * 1024 * 1024), "cwd": "/workspace", "timeoutSec": 20, "stdinData": None}
        with self.assertRaises((ValueError, RuntimeError)):
            await asyncio.to_thread(request_once, self.socket, request, 5)
        self.assertEqual(self.calls, [])

    async def test_client_rejects_an_unavailable_socket_without_local_fallback(self) -> None:
        missing = Path(self.temp.name) / "missing.sock"
        with self.assertRaises((FileNotFoundError, ConnectionError, OSError)):
            await asyncio.to_thread(request_once, missing, {
                "version": 1, "command": "touch /tmp/should-not-run",
                "cwd": "/workspace", "timeoutSec": 20, "stdinData": None,
            }, 1)
        self.assertEqual(self.calls, [])


    async def test_timeout_cancels_the_bound_harbor_exec(self) -> None:
        started = asyncio.Event()
        cancelled = asyncio.Event()

        async def execute(command: str, cwd: str, timeout_sec: float, stdin_data: bytes | None) -> object:
            started.set()
            try:
                await asyncio.Event().wait()
            finally:
                cancelled.set()

        await self.broker.close()
        self.broker = HarborTaskExecBroker(self.socket, execute)
        await self.broker.start()
        response = await asyncio.to_thread(request_once, self.socket, {
            "version": 1, "command": "sleep 10", "cwd": "/workspace",
            "timeoutSec": 0.05, "stdinData": None,
        }, 2)
        await asyncio.wait_for(started.wait(), 1)
        await asyncio.wait_for(cancelled.wait(), 1)
        self.assertEqual(response["returnCode"], 124)

    async def test_client_disconnect_cancels_active_harbor_exec(self) -> None:
        import socket

        started = asyncio.Event()
        cancelled = asyncio.Event()

        async def execute(command: str, cwd: str, timeout_sec: float, stdin_data: bytes | None) -> object:
            started.set()
            try:
                await asyncio.Event().wait()
            finally:
                cancelled.set()

        await self.broker.close()
        self.broker = HarborTaskExecBroker(self.socket, execute)
        await self.broker.start()
        payload = json.dumps({
            "version": 1, "command": "sleep 60", "cwd": "/workspace",
            "timeoutSec": 60, "stdinData": None,
        }, separators=(",", ":")).encode() + b"\n"
        conn = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            conn.connect(str(self.socket))
            conn.sendall(payload)
            await asyncio.wait_for(started.wait(), 2)
        finally:
            conn.close()
        await asyncio.wait_for(cancelled.wait(), 2)

    async def test_broker_shutdown_cancels_active_request_without_returning_success(self) -> None:
        started = asyncio.Event()
        cancelled = asyncio.Event()

        async def execute(command: str, cwd: str, timeout_sec: float, stdin_data: bytes | None) -> object:
            started.set()
            try:
                await asyncio.Event().wait()
            finally:
                cancelled.set()

        await self.broker.close()
        self.broker = HarborTaskExecBroker(self.socket, execute)
        await self.broker.start()
        request = {
            "version": 1, "command": "long-running", "cwd": "/workspace",
            "timeoutSec": 30, "stdinData": None,
        }
        client = asyncio.create_task(asyncio.to_thread(request_once, self.socket, request, 5))
        await asyncio.wait_for(started.wait(), 2)
        await asyncio.wait_for(self.broker.close(), 2)
        await asyncio.wait_for(cancelled.wait(), 2)
        with self.assertRaises((ConnectionError, OSError)):
            await asyncio.wait_for(client, 2)
        self.assertEqual(self.broker.active_requests, 0)
        self.assertFalse(self.socket.exists())

    async def test_output_is_capped_before_crossing_the_socket(self) -> None:
        await self.broker.close()

        async def execute(command: str, cwd: str, timeout_sec: float, stdin_data: bytes | None) -> object:
            return {"stdout": "x" * (5 * 1024 * 1024), "stderr": "", "return_code": 0}

        self.broker = HarborTaskExecBroker(self.socket, execute)
        await self.broker.start()
        response = await asyncio.to_thread(request_once, self.socket, {
            "version": 1, "command": "large-output", "cwd": "/workspace",
            "timeoutSec": 5, "stdinData": None,
        }, 10)
        self.assertEqual(response, {"version": 1, "stdout": "", "stderr": "task output exceeds limit", "returnCode": 125})

    async def test_json_escaping_cannot_exceed_the_client_frame_limit(self) -> None:
        await self.broker.close()

        async def execute(command: str, cwd: str, timeout_sec: float, stdin_data: bytes | None) -> object:
            # Each raw field fits, but JSON escape expansion doubles newline bytes.
            return {"stdout": "\n" * (3 * 1024 * 1024), "stderr": "\n" * (3 * 1024 * 1024), "return_code": 0}

        self.broker = HarborTaskExecBroker(self.socket, execute)
        await self.broker.start()
        response = await asyncio.to_thread(request_once, self.socket, {
            "version": 1, "command": "large-escaped-output", "cwd": "/workspace",
            "timeoutSec": 5, "stdinData": None,
        }, 12)
        self.assertEqual(response, {"version": 1, "stdout": "", "stderr": "task output exceeds limit", "returnCode": 125})

    async def test_nul_bytes_are_rejected_before_task_dispatch(self) -> None:
        for modification in ({"command": "echo\x00secret"}, {"cwd": "/workspace/path\x00private"}):
            request = {
                "version": 1, "command": "pwd", "cwd": "/workspace",
                "timeoutSec": 5, "stdinData": None, **modification,
            }
            with self.subTest(modification=modification), self.assertRaises(ValueError):
                await asyncio.to_thread(request_once, self.socket, request, 2)
        self.assertEqual(self.calls, [])

    async def test_bound_workspace_root_can_use_a_non_default_absolute_task_path(self) -> None:
        request = {
            "version": 1, "command": "pwd", "cwd": "/tmp/repo", "timeoutSec": 5,
            "stdinData": None,
        }
        command, cwd, _, _ = validate_request(request, "/tmp/repo")
        self.assertEqual((command, cwd), ("pwd", "/tmp/repo"))
        with self.assertRaises(ValueError):
            validate_request({**request, "cwd": "/tmp/repo/../secrets"}, "/tmp/repo")

class HarborResponseValidationTests(unittest.TestCase):
    def test_response_requires_integer_protocol_version_and_exit_code(self) -> None:
        good = {"version": 1, "stdout": "", "stderr": "", "returnCode": 0}
        self.assertEqual(validate_response(good), good)
        for malformed in ({"version": True}, {"version": 1.0}, {"returnCode": False}):
            with self.assertRaises(ValueError):
                validate_response({**good, **malformed})


def profile_row(raw: str) -> dict[str, object]:
    value = cast(object, json.loads(raw))
    assert isinstance(value, dict)
    mapping = cast(dict[object, object], value)
    assert all(isinstance(key, str) for key in mapping)
    return cast(dict[str, object], mapping)


def compact_fixture(value: object) -> bytes:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")


class HarborRoundProfileTests(unittest.TestCase):
    def test_native_hooks_report_metadata_without_request_content(self) -> None:
        from integrations.hermes.harbor_task_terminal import (
            ROUND_PROFILE_ENV, register_round_profile,
        )

        @final
        class Context:
            def __init__(self) -> None:
                self.hooks: dict[str, Callable[..., None]] = {}

            def register_hook(self, name: str, callback: Callable[..., None]) -> None:
                self.hooks[name] = callback

        ctx = Context()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "profile.jsonl"
            path.touch(mode=0o600)
            with patch.dict(os.environ, {ROUND_PROFILE_ENV: str(path)}):
                register_round_profile(ctx)
            self.assertEqual(len(ctx.hooks), 5)
            first = [{"type": "message", "role": "user", "content": "private-user"}]
            extra = {"type": "function_call_output", "call_id": "private-call", "output": "private-source"}
            schema = {"bytes": 234, "count": 4, "sha256": "a" * 64}
            base = {"session_id": "private-session", "turn_id": "private-turn",
                    "api_request_id": "request-1", "api_call_count": 1,
                    "retry_count": 0, "started_at": 1.0,
                    "system_prompt": 'with the "codebase-memory" skill preloaded private-prompt',
                    "request_tool_profile": schema, "approx_input_tokens": 500}
            ctx.hooks["pre_api_request"](**base, request_messages=first, request={"body": {
                "model": "private-model", "reasoning": {"effort": "high"}, "store": False,
                "parallel_tool_calls": True, "temperature": 0.5, "seed": 7, "secret": "private-header"}})
            self.assertEqual(first, [{"type": "message", "role": "user", "content": "private-user"}])
            usage = {"input_tokens": 100, "cache_read_tokens": 400, "cache_write_tokens": 0,
                     "output_tokens": 30, "reasoning_tokens": 0, "prompt_tokens": 500,
                     "total_tokens": 530, "request_count": 1}
            ctx.hooks["post_api_request"](**base, usage=usage, assistant_tool_call_count=2, ended_at=2)
            ctx.hooks["post_tool_call"](**base, result="private-source", tool_call_id="private-call",
                                         args={"path": "private-path"}, duration_ms=10)
            ctx.hooks["pre_api_request"](**{**base, "api_request_id": "request-2", "api_call_count": 2},
                                          request_messages=[*first, extra])
            ctx.hooks["api_request_error"](**base, status_code=429, retryable=True,
                                           error={"message": "private-error"})
            ctx.hooks["post_auxiliary_call"](**base, usage=None)
            raw = path.read_text()
            self.assertNotIn("private-", raw)
            rows = [profile_row(line) for line in raw.splitlines()]
            self.assertEqual([r["event"] for r in rows], ["pre", "post", "tool", "pre", "error", "auxiliary"])
            self.assertEqual(rows[0]["toolSchema"], schema)
            self.assertEqual(rows[0]["inputBytes"], len(compact_fixture(first)))
            self.assertEqual(rows[0]["inputSha256"], hashlib.sha256(compact_fixture(first)).hexdigest())
            self.assertEqual(rows[0]["requestControls"], {"modelSha256": hashlib.sha256(b"private-model").hexdigest(),
                "reasoningEffort": "high", "store": False, "parallel_tool_calls": True, "temperature": 0.5, "seed": 7})
            self.assertNotEqual(rows[0]["inputSha256"], rows[3]["inputSha256"])
            self.assertIsNone(rows[3]["requestControls"])
            self.assertEqual(rows[0]["repeatedItemBytesByKind"], {})
            self.assertTrue(rows[0]["cbmSkillPreloadMarker"])
            self.assertEqual(rows[0]["requestSha256"], rows[1]["requestSha256"])
            self.assertEqual(rows[1]["usage"], usage)
            self.assertEqual(rows[2]["resultBytes"], len("private-source"))
            self.assertEqual(rows[2]["toolCallSha256"], hashlib.sha256(b"private-call").hexdigest())
            self.assertEqual(rows[3]["repeatedItemBytesByKind"], {"user": len(compact_fixture(first[0]))})
            self.assertEqual(rows[3]["inputItemBytesByKind"], {"user": len(compact_fixture(first[0])), "tool_output": len(compact_fixture(extra))})
            self.assertEqual(rows[4]["statusCode"], 429)
            self.assertIsNone(rows[5]["usage"])
            # Missing/invalid telemetry does not manufacture zero usage or fail the agent.
            ctx.hooks["pre_api_request"](**{**base, "request_tool_profile": None}, request_messages=None)
            self.assertIsNone(profile_row(path.read_text().splitlines()[-1])["toolSchema"])
            # Native hook data cannot select a different event or coerce a numeric digest.
            ctx.hooks["pre_api_request"](**{**base, "request_tool_profile": {**schema, "sha256": 10**63}},
                                         _event="post", request_messages=[])
            last = profile_row(path.read_text().splitlines()[-1])
            self.assertEqual(last["event"], "pre")
            self.assertIsNone(last["toolSchema"])
            # Never follow a replaced path into a different artifact.
            original = Path(directory) / "original"
            path.rename(original)
            path.symlink_to(original)
            ctx.hooks["post_api_request"](**base, usage=usage)
            self.assertEqual(len(original.read_text().splitlines()), 8)

    def test_disabled_profile_does_not_register_hooks(self) -> None:
        from integrations.hermes.harbor_task_terminal import ROUND_PROFILE_ENV, register_round_profile

        @final
        class Context:
            def __init__(self) -> None:
                self.hooks: dict[str, Callable[..., None]] = {}

            def register_hook(self, name: str, callback: Callable[..., None]) -> None:
                self.hooks[name] = callback

        ctx = Context()
        with patch.dict(os.environ, {ROUND_PROFILE_ENV: ""}):
            register_round_profile(ctx)
        self.assertEqual(ctx.hooks, {})

    def test_backend_value_error_returns_code_1_and_utf8_avoids_ascii_bloat(self) -> None:
        async def failing_backend(command: str, cwd: str, timeout: float, stdin: bytes | None) -> dict[str, object]:
            if command == "fail":
                raise ValueError("internal backend bug")
            return {"stdout": "\u043f" * 200000, "stderr": "", "return_code": 0}

        async def run_check() -> tuple[dict[str, object], dict[str, object]]:
            with tempfile.TemporaryDirectory(prefix="ace-term-") as directory:
                sock = Path(directory) / "broker.sock"
                broker = HarborTaskExecBroker(sock, failing_backend)
                await broker.start()
                try:
                    failed = await asyncio.to_thread(
                        request_once, sock,
                        {"version": 1, "command": "fail", "cwd": "/workspace", "timeoutSec": 10, "stdinData": None}, 5.0,
                    )
                    utf8 = await asyncio.to_thread(
                        request_once, sock,
                        {"version": 1, "command": "utf8", "cwd": "/workspace", "timeoutSec": 10,
                         "stdinData": "\u043f" * 200000}, 5.0,
                    )
                    return dict(failed), dict(utf8)
                finally:
                    await broker.close()

        failed, utf8 = asyncio.run(run_check())
        self.assertEqual(failed["returnCode"], 1)
        self.assertEqual(failed["stderr"], "task execution failed")
        self.assertEqual(utf8["returnCode"], 0)
        self.assertEqual(utf8["stdout"], "\u043f" * 200000)


    def test_dispatch_main_forwards_bounded_timeout(self) -> None:
        from integrations.hermes.harbor_task_terminal import transport
        captured: list[dict[str, object]] = []

        def fake_request(_socket: object, value: object, socket_timeout: float, workspace_root: str) -> dict[str, object]:
            assert isinstance(value, dict)
            entry = {str(k): v for k, v in cast(dict[object, object], value).items()}
            entry["socketTimeout"] = socket_timeout
            entry["root"] = workspace_root
            captured.append(entry)
            return {"version": 1, "stdout": "", "stderr": "", "returnCode": 0}

        def read_empty(_n: int) -> bytes:
            return b""

        stdin_mock = SimpleNamespace(buffer=SimpleNamespace(read=read_empty))
        with (
            patch.object(transport, "request_once", side_effect=fake_request),
            patch.object(sys, "stdin", stdin_mock),
            patch.dict(os.environ, {
                "ACE_HARBOR_TASK_SOCKET": "/tmp/fake.sock",
                "ACE_HARBOR_TASK_WORKSPACE_ROOT": "/workspace/repo",
                "HERMES_SANDBOX_TIMEOUT": "45",
            }),
        ):
            code = transport.dispatch_main(["exec", "hermes-0123456789abcdef", "echo", "hi"])
        self.assertEqual(code, 0)
        self.assertEqual(captured[0]["timeoutSec"], 45)
        self.assertEqual(captured[0]["socketTimeout"], 55)


    def test_broker_start_preserves_process_umask_and_accepts_symlinked_private_parent(self) -> None:
        async def noop_backend(command: str, cwd: str, timeout: float, stdin: bytes | None) -> dict[str, object]:
            return {"stdout": "", "stderr": "", "return_code": 0}

        async def run_check() -> tuple[int, int]:
            with tempfile.TemporaryDirectory(prefix="ace-term-") as directory:
                real_dir = Path(directory) / "real"
                real_dir.mkdir(mode=0o700)
                link_dir = Path(directory) / "link"
                link_dir.symlink_to(real_dir)
                before_umask = os.umask(0o022)
                os.umask(before_umask)
                broker = HarborTaskExecBroker(link_dir / "broker.sock", noop_backend)
                await broker.start()
                try:
                    after_umask = os.umask(0o022)
                    os.umask(after_umask)
                    sock_mode = (link_dir / "broker.sock").lstat().st_mode & 0o777
                    return after_umask - before_umask, sock_mode
                finally:
                    await broker.close()

        delta, sock_mode = asyncio.run(run_check())
        self.assertEqual(delta, 0)
        self.assertEqual(sock_mode, 0o600)

    def test_harbor_provider_check_requirements_and_probe_require_task_availability(self) -> None:
        from types import ModuleType
        from typing import Protocol
        from integrations.hermes import harbor_task_terminal as plugin

        class FakeBaseProvider:
            pass

        class ProviderChecks(Protocol):
            def check_requirements(self, config: dict[str, object]) -> bool: ...
            def probe(self) -> tuple[str, str]: ...

        agent_mod = ModuleType("agent")
        provider_mod = ModuleType("agent.terminal_env_provider")
        provider_mod.__dict__["TerminalEnvironmentProvider"] = FakeBaseProvider
        agent_mod.__dict__["terminal_env_provider"] = provider_mod
        providers: list[object] = []

        @final
        class FakeContext:
            def register_terminal_environment_provider(self, provider: object) -> object:
                providers.append(provider)
                return None

            def register_hook(self, name: str, callback: object) -> object:
                return None

        with patch.dict(sys.modules, {
            "agent": agent_mod,
            "agent.terminal_env_provider": provider_mod,
        }):
            plugin.register(FakeContext())
            self.assertEqual(len(providers), 1)
            provider = cast(ProviderChecks, providers[0])
            with patch.dict(os.environ, {}, clear=False):
                os.environ.pop(plugin.SOCKET_ENV, None)
                self.assertFalse(provider.check_requirements({}))
                status, detail = provider.probe()
                self.assertEqual(status, "needs_setup")
                self.assertIn("Harbor task binding", detail)
            with patch.object(provider, "is_available", return_value=True):
                self.assertTrue(provider.check_requirements({}))
                self.assertEqual(provider.probe(), ("ready", ""))

    def test_v2_isolated_sandbox_routing_and_cleanup(self) -> None:
        from integrations.hermes.harbor_task_terminal.transport import (
            SUBAGENT_POD_ISOLATION_ENV,
            dispatch_main,
            validate_broker_request,
        )

        events: list[tuple[str, str, str]] = []
        closed = False

        @final
        class FakeSandboxHandler:
            async def spawn(self, sandbox: str, timeout: float) -> object:
                del timeout
                events.append(("spawn", sandbox, ""))
                return {"stdout": "", "stderr": "", "return_code": 0}

            async def execute(
                self,
                sandbox: str,
                command: str,
                cwd: str,
                timeout: float,
                stdin_data: bytes | None,
            ) -> object:
                del cwd, timeout, stdin_data
                events.append(("exec", sandbox, command))
                return {"stdout": f"{sandbox}:{command}\n", "stderr": "", "return_code": 0}

            async def delete(self, sandbox: str, timeout: float) -> object:
                del timeout
                events.append(("delete", sandbox, ""))
                return {"stdout": "", "stderr": "", "return_code": 0}

            async def close(self) -> None:
                nonlocal closed
                closed = True

        async def noop_exec(
            _command: str, _cwd: str, _timeout: float, _stdin: bytes | None
        ) -> object:
            raise AssertionError("v2 request should route through sandbox_handler")

        with self.assertRaises(ValueError):
            validate_broker_request({
                "version": 2,
                "operation": "spawn",
                "sandbox": "bad-id",
                "command": "",
                "cwd": "/workspace",
                "timeoutSec": 10,
                "stdinData": None,
            })
        with self.assertRaises(ValueError):
            validate_broker_request({
                "version": 2,
                "operation": "spawn",
                "sandbox": "hermes-0123456789abcdef",
                "command": "echo nope",
                "cwd": "/workspace",
                "timeoutSec": 10,
                "stdinData": None,
            })

        def read_empty(_n: int) -> bytes:
            return b""

        async def run_isolated() -> tuple[int, int, int]:
            with tempfile.TemporaryDirectory(prefix="ace-v2-") as directory:
                sock = Path(directory) / "broker.sock"
                broker = HarborTaskExecBroker(
                    sock, noop_exec, sandbox_handler=FakeSandboxHandler()
                )
                await broker.start()
                try:
                    sandbox = "hermes-0123456789abcdef"
                    env = {
                        "ACE_HARBOR_TASK_SOCKET": str(sock),
                        "ACE_HARBOR_TASK_WORKSPACE_ROOT": "/workspace",
                        SUBAGENT_POD_ISOLATION_ENV: "1",
                    }
                    stdin_mock = SimpleNamespace(buffer=SimpleNamespace(read=read_empty))
                    with patch.dict(os.environ, env, clear=False), patch.object(sys, "stdin", stdin_mock):
                        rc_spawn = await asyncio.to_thread(dispatch_main, ["spawn", sandbox])
                        rc_exec = await asyncio.to_thread(dispatch_main, ["exec", sandbox, "echo", "hi"])
                        rc_del = await asyncio.to_thread(dispatch_main, ["delete", sandbox])
                    return rc_spawn, rc_exec, rc_del
                finally:
                    await broker.close()

        self.assertEqual(asyncio.run(run_isolated()), (0, 0, 0))
        self.assertEqual(
            events,
            [
                ("spawn", "hermes-0123456789abcdef", ""),
                ("exec", "hermes-0123456789abcdef", "echo hi"),
                ("delete", "hermes-0123456789abcdef", ""),
            ],
        )
        self.assertTrue(closed)


if __name__ == "__main__":
    unittest.main()
