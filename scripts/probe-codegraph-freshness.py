"""Offline diagnostic: verify displayed source after a same-size/mtime dirty edit."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
SOURCE = b'package main\n\nfunc alphaValue() string {\n    return "alpha_value"\n}\n\nfunc main() {\n    println(alphaValue())\n}\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--codegraph", type=Path, required=True)
    binary = parser.parse_args().codegraph.resolve(strict=True)
    with tempfile.TemporaryDirectory(prefix="new-ace-freshness-") as tmp:
        base = Path(tmp)
        repo, profile, home = (base / x for x in ("repo", "profile", "home"))
        for directory in (repo, profile, home):
            directory.mkdir(mode=0o700)
        for key in list(os.environ):
            if key not in {"PATH", "PYTHONPATH", "LD_LIBRARY_PATH", "LANG", "LC_ALL", "TZ"}:
                os.environ.pop(key)
        os.environ.update(HOME=str(home), HERMES_HOME=str(profile), CODEGRAPH_TELEMETRY="0")
        subprocess.run(["git", "init", "-q", str(repo)], check=True)
        path = repo / "main.go"
        path.write_bytes(SOURCE)
        subprocess.run(["git", "-C", str(repo), "add", "main.go"], check=True)
        subprocess.run(["git", "-C", str(repo), "-c", "user.name=New ACE fixture",
                        "-c", "user.email=fixture@example.invalid", "commit", "-qm", "fixture"], check=True)
        subprocess.run([str(binary), "init", "--yes", "--local-only", str(repo)], check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30)
        config = json.loads((ROOT / "profiles/native-codegraph.yaml").read_text())
        server = config["mcp_servers"]["codegraph"]
        server["command"], server["cwd"] = str(binary), str(repo)
        server["args"] = [str(repo) if x == "@WORKSPACE@" else x for x in server["args"]]
        (profile / "config.yaml").write_text(json.dumps(config))
        from tools.mcp_tool_discovery import discover_mcp_tools
        from tools.mcp_tool_lifecycle import shutdown_mcp_servers
        from tools.registry import registry
        old_stat = path.stat()
        head = subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"])
        try:
            name = next(n for n in discover_mcp_tools() if n.endswith("codegraph_explore"))
            def explore(query):
                start = time.monotonic()
                raw = registry.dispatch(name, {"query": query})
                obj = json.loads(raw) if isinstance(raw, str) else raw
                return obj["result"], round(time.monotonic() - start, 3)
            first, before = explore("alphaValue main")
            if "alpha_value" not in first:
                raise RuntimeError("Initial displayed source missing")
            changed = SOURCE.replace(b"alphaValue", b"bravoValue").replace(b"alpha_value", b"bravo_value")
            path.write_bytes(changed)
            os.utime(path, ns=(old_stat.st_atime_ns, old_stat.st_mtime_ns))
            assert path.stat().st_size == old_stat.st_size
            assert path.stat().st_mtime_ns == old_stat.st_mtime_ns
            assert subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"]) == head
            result, after = explore("bravoValue main")
            ok = "bravo_value" in result and "alpha_value" not in result
            print(json.dumps({"before_seconds": before, "after_seconds": after,
                              "same_size_mtime_head": True, "current_displayed_bytes": ok,
                              "model_calls": 0}))
            if not ok:
                raise RuntimeError("Current displayed source not proven on first subsequent call")
        finally:
            shutdown_mcp_servers()


if __name__ == "__main__":
    main()
