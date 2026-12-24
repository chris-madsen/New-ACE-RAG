from collections.abc import Callable, Mapping
import hashlib
import hmac
import importlib.util
import os
import subprocess
import shlex
import sqlite3
from contextlib import closing
from types import SimpleNamespace
from pathlib import Path
import tempfile
import unittest
from typing import Protocol, cast, runtime_checkable

@runtime_checkable
class Routing(Protocol):
    def docker_worktree_settings(self, root: str | Path, terminal: object) -> dict[str, object]: ...
    def docker_host_cwd(self, root: str | Path, cwd: object) -> Path: ...
    def read_key(self, path: str | Path) -> bytes: ...
    def active_terminal_backend(self, child: bool, root: str | Path | None = None) -> str: ...
    def check_docker_worktrees(self, root: str | Path, terminal: object) -> None: ...
    def check_private_planning_mounts(self, root: str | Path, terminal: object) -> None: ...
    def native_background_command(self, command: object, cwd: object) -> str: ...
    def managed_context(self, value: object) -> Mapping[str, object]: ...
    def live_managed_selector(self, root: str | Path, context: object, *,
                              claim_is_live: Callable[[Mapping[str, object]], object],
                              get_task: Callable[[sqlite3.Connection, str], object]) -> str: ...
    def validate_endpoint(self, endpoint: object, *, harbor: bool = False) -> str: ...
    def workspace_routing_key_for_binding(self, config: object) -> bytes: ...
    def workspace_routing_key(self, key: object, workspace_id: object, root: str | Path) -> bytes: ...
    def workspace_routing_key_for_identity(self, key: object, workspace_id: object, root: object) -> bytes: ...
    def configured_auxiliary_endpoint(self, base: object, endpoint: str, model: object,
                                      resolve_native_base: Callable[[str], object]) -> str: ...
    def selector_for(self, root: str | Path, cwd: str | Path, child: bool, child_id: object = None) -> str: ...
    def signed_headers(self, key: object, selector: object, session: object,
                       now: float | None = None) -> dict[str, str]: ...
    def bind_headers(self, request: object, key: object, selector: object, session: object) -> dict[str, object]: ...


def load_routing() -> Routing:
    root = Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location("routing", root / "integrations/hermes/ace-workspace-routing/__init__.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert isinstance(module, Routing)
    return module


routing = load_routing()


class WorktreeRouting(unittest.TestCase):
    def test_harbor_service_endpoint_is_scoped_to_prederived_binding(self) -> None:
        endpoint = "http://bifrost.ace-local.svc.cluster.local:8080/chatgpt_passthrough/backend-api/codex"
        self.assertEqual(routing.validate_endpoint(endpoint, harbor=True), endpoint)
        with self.assertRaisesRegex(RuntimeError, "GATEWAY_ENDPOINT_INVALID"):
            routing.validate_endpoint(endpoint)
        for invalid in (
            endpoint.replace(":8080", ":8081"),
            endpoint.replace("bifrost.ace-local.svc.cluster.local", "other.ace-local.svc.cluster.local"),
            "https://chatgpt.com/backend-api/codex",
        ):
            with self.subTest(endpoint=invalid), self.assertRaisesRegex(RuntimeError, "GATEWAY_ENDPOINT_INVALID"):
                routing.validate_endpoint(invalid, harbor=True)

    def test_prederived_gateway_workspace_key_is_loaded_without_rebinding_to_task_root(self) -> None:
        derived = bytes.fromhex("a1" * 32)
        with tempfile.TemporaryDirectory() as temporary:
            keyfile = Path(temporary) / "workspace-routing-key"
            keyfile.write_text(derived.hex())
            os.chmod(keyfile, 0o600)
            self.assertEqual(
                routing.workspace_routing_key_for_binding({"routingKeyFile": str(keyfile)}),
                derived,
            )

    def test_remote_workspace_routing_key_matches_the_canonical_host_identity(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = str(Path(temporary).resolve())
            key = bytes.fromhex("5a" * 32)
            host_key = routing.workspace_routing_key(key, "ace-local-workspace-v2", root)
            remote_key = routing.workspace_routing_key_for_identity(
                key, "ace-local-workspace-v2", root)
            self.assertEqual(remote_key, host_key)
            for invalid in ("relative", "/workspace/../repo", "/workspace//repo", "/workspace/repo/"):
                with self.subTest(root=invalid), self.assertRaisesRegex(
                        RuntimeError, "ACE_HERMES_WORKSPACE_ROOT_INVALID"):
                    routing.workspace_routing_key_for_identity(key, "ace-local-workspace-v2", invalid)

    def test_auxiliary_route_uses_native_config_and_rejects_foreign_endpoint(self) -> None:
        endpoint = "http://127.0.0.1:8080/chatgpt_passthrough/backend-api/codex"
        canonical = "https://chatgpt.com/backend-api/codex"
        config = {"provider": "openai-codex", "base_url": endpoint}
        calls: list[str] = []
        def resolve(base: str) -> str:
            calls.append(base)
            return endpoint
        self.assertEqual(routing.configured_auxiliary_endpoint(
            canonical, endpoint, config, resolve), endpoint)
        self.assertEqual(calls, [canonical])
        self.assertEqual(routing.configured_auxiliary_endpoint(
            endpoint + "/", endpoint, config, resolve), endpoint)
        self.assertEqual(calls, [canonical])
        for foreign in ("https://api.openai.com/v1", "http://127.0.0.1:9999/v1", ""):
            with self.subTest(foreign=foreign):
                with self.assertRaisesRegex(RuntimeError, "AUX_ROUTE_DENIED"):
                    routing.configured_auxiliary_endpoint(foreign, endpoint, config, resolve)
        with self.assertRaisesRegex(RuntimeError, "AUX_ROUTE_DENIED"):
            routing.configured_auxiliary_endpoint(canonical, endpoint, config, lambda _: canonical)
        for wrong in ({}, {"provider": "openai", "base_url": endpoint},
                      {"provider": "openai-codex", "base_url": canonical}):
            with self.subTest(config=wrong):
                with self.assertRaisesRegex(RuntimeError, "AUX_PROFILE_ROUTE_MISMATCH"):
                    routing.configured_auxiliary_endpoint(endpoint, endpoint, wrong, resolve)


    def test_signed_headers_preserve_wire_format(self) -> None:
        key = bytes.fromhex("5a" * 32)
        selector = "hermes-worktree:.worktrees/subagent-child"
        session = "session:123"
        headers = routing.signed_headers(key, selector, session, now=1000)
        expected = hmac.new(key, ("ace-hermes-worktree-v1\n" + selector + "\n" + session + "\n1120").encode(), hashlib.sha256).hexdigest()
        self.assertEqual(headers, {
            "x-bf-session-id": session, "x-bf-ace-workspace": selector,
            "x-bf-ace-workspace-proof": "v1:1120:" + expected,
        })

    def test_binding_replaces_all_routing_aliases_without_mutating_request(self) -> None:
        key = bytes(32)
        original = {"X-BF-ACE-WORKSPACE": "forged", "X-Bf-Session-Id": "foreign",
                    "X-WORKSPACE-ID": "foreign", "X-ACE-WORKSPACE-ID": "foreign",
                    "x-bf-workspace-id": "foreign", "x-bf-ace-workspace-proof": "fake",
                    "X-Correlation-ID": "keep"}
        request = {"model": "fixture", "extra_headers": original}
        bound = routing.bind_headers(request, key, "root", "session")
        headers = bound["extra_headers"]
        assert isinstance(headers, dict)
        checked = cast(dict[object, object], headers)
        self.assertEqual(checked["X-Correlation-ID"], "keep")
        self.assertEqual(checked["x-bf-ace-workspace"], "root")
        self.assertEqual(checked["x-bf-session-id"], "session")
        self.assertEqual(len(checked), 4)
        self.assertEqual(original["X-BF-ACE-WORKSPACE"], "forged")
        self.assertEqual(bound["model"], "fixture")

    def test_invalid_key_selector_and_headers_are_rejected(self) -> None:
        key = bytes(32)
        for selector in ("other", "hermes-worktree:.worktrees/subagent-../escape",
                         "hermes-worktree:.worktrees/subagent-" + "x" * 500):
            with self.assertRaises(RuntimeError):
                routing.signed_headers(key, selector, "session", now=1000)
        for invalid_key in (b"", b"short", "not bytes"):
            with self.assertRaises(RuntimeError):
                routing.signed_headers(invalid_key, "root", "session", now=1000)
        for headers in (False, {"custom": 123}, {42: "invalid"}):
            with self.assertRaises(RuntimeError):
                routing.bind_headers({"extra_headers": headers}, key, "root", "session")

    def test_registered_child_worktree_cannot_inherit_root_or_another_child(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            subprocess.run(["git", "init", "-q", str(root)], check=True)
            subprocess.run(["git", "-C", str(root), "-c", "user.name=Fixture",
                            "-c", "user.email=fixture@example.invalid",
                            "commit", "--allow-empty", "-qm", "fixture"], check=True)
            child = root / ".worktrees" / "subagent-child"
            subprocess.run(["git", "-C", str(root), "worktree", "add", "-q",
                            "--detach", str(child), "HEAD"], check=True)
            self.assertEqual(routing.selector_for(root, root, False), "root")
            self.assertEqual(routing.selector_for(root, child, True, "child"),
                             "hermes-worktree:.worktrees/subagent-child")
            with self.assertRaisesRegex(RuntimeError, "CHILD_WORKTREE_REQUIRED"):
                routing.selector_for(root, root, True, "child")
            with self.assertRaisesRegex(RuntimeError, "CHILD_WORKTREE_MISMATCH"):
                routing.selector_for(root, child, True, "other")


    def test_docker_workspace_flags_reject_integer_equivalents(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            settings = routing.docker_worktree_settings(root, {})
            routing.check_docker_worktrees(root, settings)
            for name in ("docker_run_as_host_user", "docker_mount_cwd_to_workspace",
                         "container_persistent", "docker_persist_across_processes"):
                with self.subTest(name=name), self.assertRaisesRegex(RuntimeError, "DOCKER_WORKTREE_CONFIG_REQUIRED"):
                    routing.check_docker_worktrees(root, {**settings, name: int(bool(settings[name]))})

    def test_docker_mounts_preserve_only_valid_unrelated_mounts(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            settings = routing.docker_worktree_settings(root, {"docker_volumes": ["/data:/extra:ro"]})
            routing.check_docker_worktrees(root, settings)
            with self.assertRaisesRegex(RuntimeError, "PLANNING_SHARED_MOUNT_DENIED"):
                routing.check_private_planning_mounts(root, settings)
            for volumes in (False, "/data:/extra:ro", ["/data:/workspace/"]):
                with self.subTest(volumes=volumes), self.assertRaisesRegex(RuntimeError, "DOCKER_.*(INVALID|CONFLICT)"):
                    routing.docker_worktree_settings(root, {"docker_volumes": volumes})

    def test_background_command_keeps_shell_quoting_and_rejects_bad_types(self) -> None:
        cwd = "/workspace/a b;echo bad"
        self.assertEqual(routing.native_background_command("pwd", cwd),
                         "cd -- " + shlex.quote(cwd) + " || exit $?;\npwd")
        for value in (None, False, 7):
            with self.assertRaisesRegex(RuntimeError, "BACKGROUND_COMMAND_INVALID"):
                routing.native_background_command(value, cwd)


    def test_managed_context_freezes_typed_identity_only(self) -> None:
        context: dict[str, object] = {
            "db": "/fixture/board.db", "board": "board", "task_id": "task",
            "run_id": 1, "claim_lock": "claim", "profile": "worker",
            "workspace": "/fixture/worktree", "branch": "worker-branch",
        }
        result = routing.managed_context({**context, "prompt": "not retained"})
        self.assertEqual(result, {**context, "goal_mode": False})
        for bad in ({"run_id": True}, {"run_id": "1"}, {"goal_mode": 1}, {"claim_lock": ""}):
            with self.subTest(bad=bad), self.assertRaisesRegex(RuntimeError, "KANBAN_FRAME_INVALID"):
                routing.managed_context({**context, **bad})

    def test_managed_claim_requires_exact_live_card_and_second_check(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            subprocess.run(["git", "init", "-q", str(root)], check=True)
            subprocess.run(["git", "-C", str(root), "-c", "user.name=Fixture",
                            "-c", "user.email=fixture@example.invalid",
                            "commit", "--allow-empty", "-qm", "fixture"], check=True)
            workspace = root / ".worktrees" / "subagent-card"
            subprocess.run(["git", "-C", str(root), "worktree", "add", "-q",
                            "-b", "worker-branch", str(workspace), "HEAD"], check=True)
            db = root / "board.db"
            with closing(sqlite3.connect(db)) as conn:
                conn.execute("CREATE TABLE fixture (id TEXT)")
            context: dict[str, object] = {
                "db": str(db), "board": "board", "task_id": "task", "run_id": 1,
                "claim_lock": "claim", "profile": "worker", "workspace": str(workspace),
                "branch": "worker-branch", "goal_mode": False,
            }
            card = SimpleNamespace(status="running", current_run_id=1, claim_lock="claim",
                                   assignee="worker", workspace_kind="worktree",
                                   workspace_path=str(workspace), branch_name="worker-branch", goal_mode=False)
            def get_task(conn: sqlite3.Connection, task_id: str) -> object:
                self.assertEqual(task_id, "task")
                with self.assertRaises(sqlite3.OperationalError):
                    conn.execute("INSERT INTO fixture VALUES ('forbidden')")
                return card
            def live(binding: Mapping[str, object]) -> bool:
                return binding["claim_lock"] == "claim"
            self.assertEqual(routing.live_managed_selector(root, context, claim_is_live=live, get_task=get_task),
                             "hermes-worktree:.worktrees/subagent-card")
            card.current_run_id = True
            with self.assertRaisesRegex(RuntimeError, "KANBAN_CARD_BINDING_CHANGED"):
                routing.live_managed_selector(root, context, claim_is_live=live, get_task=get_task)
            card.current_run_id = 1
            with self.assertRaisesRegex(RuntimeError, "KANBAN_CLAIM_STALE"):
                routing.live_managed_selector(root, context, claim_is_live=lambda _: 1, get_task=get_task)
            claims = iter((True, False))
            with self.assertRaisesRegex(RuntimeError, "KANBAN_CLAIM_STALE"):
                routing.live_managed_selector(root, context, claim_is_live=lambda _: next(claims), get_task=get_task)

    def test_docker_host_cwd_rejects_traversal_and_relative_paths(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            self.assertEqual(routing.docker_host_cwd(root, "/workspace/sub"), root / "sub")
            for bad in ("/workspace/../escape", "/workspace/sub/../../escape", "relative", "   ", "/workspace/a\x00b"):
                with self.subTest(cwd=bad), self.assertRaisesRegex(RuntimeError, "SESSION_CWD_REQUIRED"):
                    routing.docker_host_cwd(root, bad)

    def test_docker_mounts_reject_noncanonical_nested_and_ancestor_workspace_targets(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            for bad in (
                ["/attacker:/workspace/."],
                ["/attacker:/workspace//."],
                ["/attacker:/workspace/.git"],
                [f"/attacker:{root}/.worktrees/subagent-1"],
                ["/attacker:/"],
                ["/attacker:"],
                ["/attacker:/tmp/../workspace"],
            ):
                with self.subTest(volumes=bad), self.assertRaisesRegex(RuntimeError, "DOCKER_.*(INVALID|CONFLICT)"):
                    routing.docker_worktree_settings(root, {"docker_volumes": bad})

    def test_selector_for_rejects_relative_and_whitespace_cwd(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            for bad in (".", "sub", "   "):
                with self.subTest(cwd=bad), self.assertRaisesRegex(RuntimeError, "SESSION_CWD_REQUIRED"):
                    routing.selector_for(root, bad, False)

    def test_read_key_rejects_hardlinked_key_file(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            keyfile = Path(directory) / "key"
            link = Path(directory) / "key-hardlink"
            keyfile.write_text("a" * 64)
            os.chmod(keyfile, 0o600)
            os.link(keyfile, link)
            with self.assertRaisesRegex(RuntimeError, "ROUTING_KEY_PERMISSIONS"):
                routing.read_key(keyfile)

    def test_active_terminal_backend_docker_requires_root_and_accepts_valid_root(self) -> None:
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            settings = routing.docker_worktree_settings(root, {})
            fake_config = SimpleNamespace(load_config_readonly=lambda: {"terminal": settings})
            fake_terminal = SimpleNamespace(_session_scope=lambda: SimpleNamespace(env_type="docker"))

            def fake_import(name: str) -> object:
                if name == "hermes_cli.config":
                    return fake_config
                if name == "tools.terminal_tool":
                    return fake_terminal
                raise ImportError(name)

            with patch.object(routing, "import_module", side_effect=fake_import):
                self.assertEqual(routing.active_terminal_backend(False, root), "docker")
                with self.assertRaisesRegex(RuntimeError, "DOCKER_WORKTREE_CONFIG_REQUIRED"):
                    routing.active_terminal_backend(False)
