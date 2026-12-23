"""Offline diagnostic: verify displayed source after a same-size/mtime dirty edit."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time
from typing import cast

from native_codegraph_probe import explore_payload, names, native_mcp, write_profile
SOURCE = b'package main\n\nfunc alphaValue() string {\n    return "alpha_value"\n}\n\nfunc main() {\n    println(alphaValue())\n}\n'


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--codegraph", type=Path, required=True)
    binary_arg = cast(object, vars(parser.parse_args())["codegraph"])
    if not isinstance(binary_arg, Path):
        parser.error("Expected a filesystem path")
    binary = binary_arg.resolve(strict=True)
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
        write_profile(profile, binary, repo)
        discovery, lifecycle, registry = native_mcp()
        old_stat = path.stat()
        head = subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"])
        try:
            name = next(n for n in names(discovery.discover_mcp_tools()) if n.endswith("codegraph_explore"))
            def explore(query: str) -> tuple[str, float]:
                start = time.monotonic()
                raw = registry.dispatch(name, {"query": query})
                _, content = explore_payload(raw)
                return content, round(time.monotonic() - start, 3)
            first, before = explore("alphaValue main")
            if "alpha_value" not in first:
                raise RuntimeError("Initial displayed source missing")
            changed = SOURCE.replace(b"alphaValue", b"bravoValue").replace(b"alpha_value", b"bravo_value")
            path.write_bytes(changed)
            os.utime(path, ns=(old_stat.st_atime_ns, old_stat.st_mtime_ns))
            new_stat = path.stat()
            if (new_stat.st_size != old_stat.st_size
                    or new_stat.st_mtime_ns != old_stat.st_mtime_ns
                    or subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"]) != head):
                raise RuntimeError("Dirty edit did not preserve size, mtime_ns, and HEAD")
            result, after = explore("bravoValue main")
            ok = "bravo_value" in result and "alpha_value" not in result
            print(json.dumps({"before_seconds": before, "after_seconds": after,
                              "same_size_mtime_head": True, "current_displayed_bytes": ok,
                              "model_calls": 0}))
            if not ok:
                raise RuntimeError("Current displayed source not proven on first subsequent call")
        finally:
            lifecycle.shutdown_mcp_servers()


if __name__ == "__main__":
    main()
