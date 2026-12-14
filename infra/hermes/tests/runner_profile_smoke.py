"""Actual Harbor adapter import and matched profile test, inside the built image."""
import asyncio
from collections.abc import Awaitable, Mapping
from importlib import import_module
import json
from pathlib import Path
import stat
import tempfile
from typing import cast
from unittest.mock import patch


def mapping(value: object) -> dict[str, object]:
    assert isinstance(value, dict)
    result = cast(dict[object, object], value)
    assert all(isinstance(key, str) for key in result)
    return cast(dict[str, object], result)


def native_call(owner: object, name: str, *args: object, **kwargs: object) -> object:
    # Private Runner seams are intentional in this exact-image smoke test.
    method = cast(object, getattr(owner, name, None))
    assert callable(method)
    return method(*args, **kwargs)


runner_class = cast(object, getattr(import_module("scripts.harbor_hermes_codex_oauth"), "HermesCodexOAuth", None))
assert isinstance(runner_class, type)
runner_type = cast(type[object], runner_class)
endpoint = "http://bifrost.ace-local.svc.cluster.local:8080/chatgpt_passthrough/backend-api/codex"
root = "/workspace/trpc"


def profile(codegraph_enabled: bool) -> dict[str, object]:
    raw = native_call(runner_type, "_provider_config", "model: fixture", "medium", False,
                      endpoint, root, codegraph_enabled=codegraph_enabled)
    assert isinstance(raw, str)
    return mapping(native_call(import_module("yaml"), "safe_load", raw))


native, graph = profile(False), profile(True)
assert native.pop("mcp_servers") == {}
servers = mapping(graph.pop("mcp_servers"))
assert set(servers) == {"codegraph"}
assert graph == native
assert mapping(native["model"])["base_url"] == endpoint
assert mapping(mapping(native["tools"])["tool_search"])["enabled"] == "off"
assert native_call(runner_type, "_retrieval_tool_args", False) == ["--toolsets", "terminal,file"]
assert native_call(runner_type, "_retrieval_tool_args", True) == ["--toolsets", "terminal,file,codegraph"]
assert "KUBERNETES_SERVICE_HOST" in mapping(mapping(servers["codegraph"])["env"])
print("PASS: real Harbor adapter matched profiles; original CodeGraph stdio only in treatment")


async def check_index_setup() -> None:
    runner = object.__new__(runner_type)
    calls: list[tuple[Mapping[str, object], str, str, float, bytes | None]] = []
    task: dict[str, object] = {"uid": "fixture-pod"}
    status: dict[str, object] = {
        "initialized": True, "projectPath": root, "version": "1.6.7", "fileCount": 110,
        "nodeCount": 2669, "edgeCount": 8074, "index": {"state": "complete"},
    }

    async def execute(environment: object, observed_task: Mapping[str, object], command: str,
                      cwd: str, timeout: float, stdin_data: bytes | None) -> dict[str, object]:
        calls.append((observed_task, command, cwd, timeout, stdin_data))
        return {"return_code": 0, "stdout": json.dumps(status), "stderr": ""}

    async def prepare() -> None:
        pending = native_call(runner, "_prepare_codegraph_index", None, task, root)
        assert isinstance(pending, Awaitable)
        await cast(Awaitable[object], pending)

    with tempfile.TemporaryDirectory() as directory:
        logs = Path(directory)
        with patch.object(runner, "_execute_task_command", execute), patch.object(runner, "logs_dir", logs, create=True):
            await prepare()
            command = native_call(import_module("scripts.harbor_kubernetes_exec_proxy"), "prepare_index_command")
            assert isinstance(command, str)
            assert calls == [(task, command, root, 120, None)]
            receipt_path = logs / "codegraph-index.json"
            receipt = mapping(cast(object, json.loads(receipt_path.read_text())))
            assert receipt["taskPodUid"] == task["uid"]
            assert receipt["fileCount"] == 110
            assert receipt["workspaceRoot"] == root
            assert stat.S_IMODE(receipt_path.stat().st_mode) == 0o600
            receipt_path.unlink()
            status["projectPath"] = "/wrong-workspace"
            try:
                await prepare()
            except RuntimeError as error:
                assert str(error) == "CodeGraph task index is not bound to the task workspace"
            else:
                raise AssertionError("Wrong-workspace index was accepted")
            assert not receipt_path.exists()


asyncio.run(check_index_setup())
