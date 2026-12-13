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
