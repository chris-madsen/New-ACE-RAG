"""Offline registration and send-boundary checks on the actual pinned Hermes."""
import asyncio
from collections.abc import Awaitable, Callable
from contextlib import ExitStack
from importlib import import_module
import importlib.util
import inspect
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace
from typing import Protocol, cast, final, runtime_checkable
import unittest
from unittest.mock import patch


@runtime_checkable
class Routing(Protocol):
    def install_execution_binding(self, root: Path, endpoint: str, key: bytes, *,
                                  harbor: bool = False) -> None: ...
    def signed_headers(self, key: object, selector: object, session: object,
                       now: float | None = None) -> dict[str, str]: ...
    def verify_source(self, root: Path, *, harbor: bool = False) -> Path: ...


def method(owner: object, name: str) -> Callable[..., object]:
    value = cast(object, getattr(owner, name, None))
    assert callable(value), name
    return value


def mapping(value: object) -> dict[object, object]:
    assert isinstance(value, dict)
    return cast(dict[object, object], value)


def load_routing() -> Routing:
    path = Path(__file__).resolve().parents[3] / "integrations/hermes/ace-workspace-routing/__init__.py"
    spec = importlib.util.spec_from_file_location("routing_native_test", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert isinstance(module, Routing)
    return module


@final
class NativeRoutingTest(unittest.TestCase):
    def test_native_registration_and_send_scope(self) -> None:
        routing = load_routing()
        loop = import_module("agent.conversation_loop")
        api = import_module("agent.turn_api_call")
        aux = import_module("agent.auxiliary_client")
        board = import_module("gateway.session_kanban")
        delegate = import_module("tools.delegate_tool_child_run")
        terminal = import_module("tools.terminal_tool")
        registry = cast(object, getattr(import_module("tools.process_registry"), "process_registry", None))
        assert loop.__file__ is not None
        routing.verify_source(Path(loop.__file__).resolve().parents[1], harbor=True)
        endpoint = "http://bifrost.ace-local.svc.cluster.local:8080/chatgpt_passthrough/backend-api/codex"
        key = b"f" * 32
        sent: list[dict[object, object]] = []
        request = {"model": "fixture", "extra_headers": {"X-Workspace-ID": "foreign", "X-Trace": "keep"}}
        real_turn = method(loop, "run_conversation")
        real_call = method(api, "perform_api_call")
        self.assertIs(method(loop, "perform_api_call"), real_call)

        def capture(payload: object) -> object:
            headers = mapping(mapping(payload)["extra_headers"])
            self.assertNotIn("X-Workspace-ID", headers)
            self.assertEqual(headers["X-Trace"], "keep")
            proof = headers["x-bf-ace-workspace-proof"]
            assert isinstance(proof, str)
            now = int(proof.split(":")[1]) - 120
            expected = routing.signed_headers(key, "root", headers["x-bf-session-id"], now=now)
            self.assertEqual({name: headers[name] for name in expected}, expected)
            sent.append(headers)
            return "fixture-result"

        def native_send(agent: object, *, api_kwargs: object, **kwargs: object) -> object:
            return capture(api_kwargs)

        def native_aux(client: object, kwargs: object, **options: object) -> object:
            return capture(kwargs)

        async def native_async_aux(client: object, kwargs: object, **options: object) -> object:
            return capture(kwargs)

        def client(name: str) -> object:
            cls = cast(object, getattr(aux, name, None))
            assert isinstance(cls, type)
            result = object.__new__(cast(type[object], cls))
            attributes = {"_real_client": SimpleNamespace(base_url=endpoint), "base_url": endpoint}
            for field, value in attributes.items():
                setattr(result, field, value)
            return result

        sync = client("CodexAuxiliaryClient")
        asynchronous = client("AsyncCodexAuxiliaryClient")
        agent = SimpleNamespace(session_id="initial", api_mode="codex_responses",
                                base_url=endpoint, is_subagent=False)

        async def auxiliary_async() -> object:
            pending = method(aux, "_relay_async_completion")(asynchronous, request)
            assert isinstance(pending, Awaitable)
            return await cast(Awaitable[object], pending)

        def body(owner: object, user_message: object, **kwargs: object) -> dict[str, object]:
            self.assertIs(owner, agent)
            self.assertEqual(kwargs["task_id"], "fixture")
            self.assertEqual(method(loop, "perform_api_call")(owner, api_kwargs=request), "fixture-result")
            agent.session_id = "compressed"
            self.assertEqual(method(aux, "_relay_sync_completion")(sync, request), "fixture-result")
            self.assertEqual(asyncio.run(auxiliary_async()), "fixture-result")
            self.assertEqual(method(aux, "_relay_sync_stream")(sync, request), "fixture-result")
            with patch.object(agent, "base_url", "https://chatgpt.com/backend-api/codex"):
                with self.assertRaisesRegex(RuntimeError, "DIRECT_PROVIDER_ROUTE_DENIED"):
                    method(loop, "perform_api_call")(owner, api_kwargs=request)
            with self.assertRaisesRegex(RuntimeError, "AUX_NATIVE_RESPONSES_REQUIRED"):
                method(aux, "_relay_sync_completion")(object(), request)
            with patch.object(sync, "_real_client", SimpleNamespace(base_url="https://api.openai.com/v1")):
                with self.assertRaisesRegex(RuntimeError, "AUX_ROUTE_DENIED"):
                    method(aux, "_relay_sync_completion")(sync, request)
            return {"completed": True, "messages": []}

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            subprocess.run(["git", "init", "-q", str(root)], check=True)
            subprocess.run(["git", "-C", str(root), "-c", "user.name=Fixture",
                            "-c", "user.email=fixture@example.invalid", "commit",
                            "--allow-empty", "-qm", "fixture"], check=True)
            def cwd(task: object) -> str:
                return str(root)

            with ExitStack() as stack:
                # Restore all native seams even after a failing test. Only the
                # model send and turn body are replaced by offline captures.
                for owner, name in ((loop, "run_conversation"), (board, "_run_task_turns"),
                                    (delegate, "_create_isolated_worktree"),
                                    (registry, "spawn_via_env")):
                    stack.enter_context(patch.object(owner, name, method(owner, name)))
                for owner, name, replacement in (
                    (api, "perform_api_call", native_send), (loop, "perform_api_call", native_send),
                    (loop, "_run_conversation_turn", body),
                    (aux, "_relay_sync_completion", native_aux),
                    (aux, "_relay_async_completion", native_async_aux),
                    (aux, "_relay_sync_stream", native_aux),
                    (aux, "_resolve_codex_credential_and_base", lambda: (None, endpoint)),
                    (terminal, "get_session_cwd", cwd),
                ):
                    stack.enter_context(patch.object(owner, name, replacement))
                routing.install_execution_binding(root, endpoint, key, harbor=True)
                wrapped = method(loop, "run_conversation")
                self.assertEqual(inspect.signature(wrapped), inspect.signature(real_turn))
                self.assertIs(method(loop, "perform_api_call"), method(api, "perform_api_call"))
                routing.install_execution_binding(root, endpoint, key, harbor=True)
                self.assertIs(method(loop, "run_conversation"), wrapped)
                with self.assertRaisesRegex(RuntimeError, "BINDING_ALREADY_INSTALLED"):
                    routing.install_execution_binding(root, endpoint, b"x" * 32, harbor=True)
                result = mapping(wrapped(agent, "fixture", task_id="fixture"))
                self.assertIs(result["completed"], True)
                self.assertEqual([x["x-bf-session-id"] for x in sent],
                                 ["initial", "compressed", "compressed", "compressed"])
                self.assertEqual(request["extra_headers"], {"X-Workspace-ID": "foreign", "X-Trace": "keep"})
                with self.assertRaisesRegex(RuntimeError, "WORKSPACE_SCOPE_REQUIRED"):
                    method(api, "perform_api_call")(agent, api_kwargs=request)

                def fail(*args: object, **kwargs: object) -> object:
                    raise RuntimeError("fixture-failure")

                with patch.object(loop, "_run_conversation_turn", fail):
                    with self.assertRaisesRegex(RuntimeError, "fixture-failure"):
                        wrapped(agent, "fixture", task_id="fixture")
                with self.assertRaisesRegex(RuntimeError, "WORKSPACE_SCOPE_REQUIRED"):
                    method(aux, "_relay_sync_completion")(sync, request)
                with patch.object(agent, "is_subagent", 1):
                    with self.assertRaisesRegex(RuntimeError, "CHILD_CONTEXT_INVALID"):
                        wrapped(agent, "fixture", task_id="fixture")
        self.assertIs(method(loop, "run_conversation"), real_turn)
        self.assertIs(method(api, "perform_api_call"), real_call)


if __name__ == "__main__":
    unittest.main()
