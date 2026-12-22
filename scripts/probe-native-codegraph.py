"""Offline diagnostic using Hermes's real registry, not a model or a new MCP bridge."""
import argparse
import json
import os
from pathlib import Path
import re
import tempfile
import time
from typing import cast

from native_codegraph_probe import explore_payload, names, native_mcp, native_tool_names, write_profile
QUERY = "How does gin route requests through its middleware chain?"

def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--codegraph", type=Path, required=True)
    parser.add_argument("--workspace", type=Path, required=True)
    args = parser.parse_args()
    binary_arg = cast(object, vars(args)["codegraph"])
    workspace_arg = cast(object, vars(args)["workspace"])
    if not isinstance(binary_arg, Path) or not isinstance(workspace_arg, Path):
        parser.error("Expected filesystem paths")
    binary, workspace = binary_arg.resolve(strict=True), workspace_arg.resolve(strict=True)
    if not (workspace / ".codegraph").is_dir():
        parser.error("Use a disposable, already indexed authorized checkout")
    with tempfile.TemporaryDirectory(prefix="new-ace-native-probe-") as directory:
        home = Path(directory)
        profile = home / "profile"
        profile.mkdir(mode=0o700)
        write_profile(profile, binary, workspace)
        # Diagnostic only. Do not inherit provider credentials or real Hermes profile.
        for key in list(os.environ):
            if key not in {"PATH", "PYTHONPATH", "LD_LIBRARY_PATH", "LANG", "LC_ALL", "TZ"}:
                os.environ.pop(key)
        os.environ.update(HOME=str(home), HERMES_HOME=str(profile), CODEGRAPH_TELEMETRY="0")
        os.chdir(workspace)
        discovery, lifecycle, registry = native_mcp()
        try:
            t = time.monotonic()
            tool_names = names(discovery.discover_mcp_tools())
            discovery_s = time.monotonic() - t
            name = next(n for n in tool_names if n.endswith("codegraph_explore"))
            tools = native_tool_names()
            required = {"read_file", "search_files", "terminal", "patch", "write_file"}
            if not required <= tools:
                raise RuntimeError("Ordinary native tools are missing")
            t = time.monotonic()
            result = registry.dispatch(name, {"query": QUERY})
            elapsed = time.monotonic() - t
            payload, content = explore_payload(result)
            file = None
            code = False
            count = 0
            files: set[str] = set()
            cached_rows: dict[Path, list[str]] = {}
            for line in content.splitlines():
                header = re.match(r"^\*\*`([^`]+)`\*\*", line)
                if header and not code:
                    file = header[1]
                    continue
                if line.startswith("```"):
                    code = not code
                    if not code:
                        file = None
                    continue
                match = re.match(r"^(\d+)\t(.*)$", line)
                if code and file and match:
                    path = (workspace / file).resolve(strict=True)
                    if not path.is_relative_to(workspace):
                        raise RuntimeError("Returned path escapes workspace")
                    rows = cached_rows.get(path)
                    if rows is None:
                        rows = [row.removesuffix("\r") for row in path.read_text(encoding="utf-8").split("\n")]
                        cached_rows[path] = rows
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
            lifecycle.shutdown_mcp_servers()

if __name__ == "__main__":
    main()
