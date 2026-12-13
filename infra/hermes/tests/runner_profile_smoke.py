"""Actual Harbor adapter import and matched profile test, inside the built image."""
import yaml
from scripts.harbor_hermes_codex_oauth import HermesCodexOAuth
endpoint = "http://bifrost.ace-local.svc.cluster.local:8080/chatgpt_passthrough/backend-api/codex"
native = yaml.safe_load(HermesCodexOAuth._provider_config("model: fixture", "medium", False, endpoint, "/workspace/trpc"))
graph = yaml.safe_load(HermesCodexOAuth._provider_config("model: fixture", "medium", False, endpoint, "/workspace/trpc", codegraph_enabled=True))
assert native.pop("mcp_servers") == {}
servers = graph.pop("mcp_servers")
assert set(servers) == {"codegraph"}
assert graph == native
assert native["model"]["base_url"] == endpoint
assert native["tools"]["tool_search"]["enabled"] == "off"
assert HermesCodexOAuth._retrieval_tool_args(False) == ["--toolsets", "terminal,file"]
assert HermesCodexOAuth._retrieval_tool_args(True) == ["--toolsets", "terminal,file,codegraph"]
assert "KUBERNETES_SERVICE_HOST" in servers["codegraph"]["env"]
print("PASS: real Harbor adapter matched profiles; original CodeGraph stdio only in treatment")

# Exercise the actual adapter's setup method before the OAuth session.
import asyncio
import json
from pathlib import Path
import tempfile
from scripts.harbor_kubernetes_exec_proxy import prepare_index_command

async def check_index_setup():
    runner = object.__new__(HermesCodexOAuth)
    calls = []
    task = {"uid": "fixture-pod"}
    root = "/workspace/trpc"
    async def execute(environment, observed_task, command, cwd, timeout, stdin_data):
        calls.append((observed_task, command, cwd, timeout, stdin_data))
        return {"return_code": 0, "stdout": json.dumps({"initialized": True,
                "projectPath": root, "version": "1.6.7", "fileCount": 110,
                "nodeCount": 2669, "edgeCount": 8074, "index": {"state": "complete"}})}
    runner._execute_task_command = execute
    with tempfile.TemporaryDirectory() as directory:
        receipts = []
        runner._write_private_artifact = lambda path, data: receipts.append((path, json.loads(data)))
        runner.logs_dir = Path(directory)
        await runner._prepare_codegraph_index(None, task, root)
        assert calls == [(task, prepare_index_command(), root, 120, None)]
        assert receipts[0][0].name == "codegraph-index.json"
        assert receipts[0][1]["taskPodUid"] == task["uid"]
        assert receipts[0][1]["fileCount"] == 110

asyncio.run(check_index_setup())
