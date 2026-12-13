"""Offline diagnostic using Hermes's real registry, not a model or a new MCP bridge."""
import argparse
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
QUERY = "How does gin route requests through its middleware chain?"

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--codegraph", type=Path, required=True)
    parser.add_argument("--workspace", type=Path, required=True)
    args = parser.parse_args()
    binary, workspace = args.codegraph.resolve(strict=True), args.workspace.resolve(strict=True)
    if not (workspace / ".codegraph").is_dir():
        parser.error("Use a disposable, already indexed authorized checkout")
    with tempfile.TemporaryDirectory(prefix="new-ace-native-probe-") as directory:
        home = Path(directory)
        profile = home / "profile"
        profile.mkdir(mode=0o700)
        config = json.loads((ROOT / "profiles/native-codegraph.yaml").read_text())
        server = config["mcp_servers"]["codegraph"]
        server["command"] = str(binary)
        server["cwd"] = str(workspace)
        server["args"] = [str(workspace) if item == "@WORKSPACE@" else item for item in server["args"]]
        (profile / "config.yaml").write_text(json.dumps(config))
        # Diagnostic only. Do not inherit provider credentials or real Hermes profile.
        for key in list(os.environ):
            if key not in {"PATH", "PYTHONPATH", "LD_LIBRARY_PATH", "LANG", "LC_ALL", "TZ"}:
                os.environ.pop(key)
        os.environ.update(HOME=str(home), HERMES_HOME=str(profile), CODEGRAPH_TELEMETRY="0")
        os.chdir(workspace)
        from tools.mcp_tool_discovery import discover_mcp_tools
        from tools.mcp_tool_lifecycle import shutdown_mcp_servers
        from tools.registry import registry
        from model_tools import get_tool_definitions
        try:
            t = time.monotonic()
            names = discover_mcp_tools()
            discovery_s = time.monotonic() - t
            name = next(n for n in names if n.endswith("codegraph_explore"))
            tools = {d["function"]["name"] for d in get_tool_definitions(
                quiet_mode=True, skip_tool_search_assembly=True)}
            required = {"read_file", "search_files", "terminal", "patch", "write_file"}
            if not required <= tools:
                raise RuntimeError("Ordinary native tools are missing")
            t = time.monotonic()
            result = registry.dispatch(name, {"query": QUERY})
            elapsed = time.monotonic() - t
            payload = json.loads(result) if isinstance(result, str) else result
            if payload.get("error") or not isinstance(payload.get("result"), str):
                raise RuntimeError("Native MCP invocation failed")
            content = payload["result"]
            file = None
            code = False
            count = 0
            files = set()
            for line in content.splitlines():
                header = re.match(r"^\*\*`([^`]+)`\*\*", line)
                if header and not code:
                    file = header[1]
                    continue
                if line.startswith("```"):
                    code = not code
                    continue
                match = re.match(r"^(\d+)\t(.*)$", line)
                if code and file and match:
                    path = (workspace / file).resolve(strict=True)
                    if not path.is_relative_to(workspace):
                        raise RuntimeError("Returned path escapes workspace")
                    rows = path.read_text().splitlines()
                    index = int(match[1]) - 1
                    if index < 0 or index >= len(rows) or rows[index] != match[2]:
                        raise RuntimeError("Returned source line differs")
                    count += 1
                    files.add(file)
            if not count:
                raise RuntimeError("No verifiable source rows")
            print(json.dumps({"tool": name, "native_tools": sorted(required),
                              "discovery_seconds": round(discovery_s, 3),
                              "explore_seconds": round(elapsed, 3),
                              "result_bytes": len(json.dumps(payload, ensure_ascii=False).encode()),
                              "verified_source_lines": count, "files": sorted(files),
                              "model_invocations": 0, "scope": "local diagnostic; not acceptance"},
                             indent=2))
        finally:
            shutdown_mcp_servers()

if __name__ == "__main__":
    main()
