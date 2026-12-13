"""Prove actual compiler and architecture failures in disposable source files."""
from contextlib import contextmanager
from pathlib import Path
import sys
from collections.abc import Generator

from gate import ESLINT, QUALITY, ROOT, PyrightReport, run


@contextmanager
def temporary_source(relative: str, content: str) -> Generator[Path, None, None]:
    path = ROOT / relative
    with path.open("x", encoding="utf-8") as file:
        _ = file.write(content)
    try:
        yield path
    finally:
        path.unlink()


def verify() -> None:
    with temporary_source("src/new_ace/domain/_quality_probe.py", """
from typing import Any, Literal

def unchecked(value: Any) -> int:
    return value

def choose(value: Literal["a", "b"]) -> int:
    match value:
        case "a":
            return 1
    return 0
""") as path:
        raw = run([str(ROOT / ".venv/bin/basedpyright"), "--project",
                   str(ROOT / "pyproject.toml"), "--pythonpath", sys.executable,
                   "--outputjson", str(path)], (0, 1))
        rules = {d.rule for d in PyrightReport.model_validate_json(raw).generalDiagnostics}
        if not {"reportExplicitAny", "reportMatchNotExhaustive"} <= rules:
            raise RuntimeError(f"Python negative probes did not trigger: {rules}")

    with temporary_source("src/_quality_probe.mjs", """
/** @type {string} */
export const bad = 1;
""") as path:
        raw = run(["node", "node_modules/typescript-native/bin/tsc", "--ignoreConfig", "--strict",
                   "--noEmit", "--allowJs", "--checkJs", "--target", "ES2022",
                   "--module", "NodeNext", str(path)], (0, 1, 2))
        if "TS2322" not in raw or path.name not in raw:
            raise RuntimeError("JavaScript checkJs negative probe did not fail")

    with temporary_source("src/_quality_probe.ts", """
export function choose(value: "a" | "b"): number {
    switch (value) {
        case "a": return 1;
    }
    return 0;
}
""") as path:
        raw = run(["node", "node_modules/eslint/bin/eslint.js", "--config",
                   str(QUALITY / "eslint.config.mjs"), "--format", "json", str(path)], (0, 1))
        rules = {msg.ruleId for report in ESLINT.validate_json(raw) for msg in report.messages}
        if "@typescript-eslint/switch-exhaustiveness-check" not in rules:
            raise RuntimeError(f"TypeScript exhaustive switch probe did not fail: {rules}")

    with temporary_source("src/new_ace/domain/_quality_probe.py",
                          "from new_ace.adapters.harbor_usage import HarborUsageReader\n"):
        raw = run([str(ROOT / ".venv/bin/lint-imports"), str(ROOT / "pyproject.toml"),
                   "--no-cache"], (0, 1))
        if "Domain is independent of adapters BROKEN" not in raw:
            raise RuntimeError("Architecture negative probe did not break the layer contract")

    print("PASS: Python Any and missing match, JavaScript type mismatch, TS missing switch, forbidden domain dependency all rejected")


if __name__ == "__main__":
    verify()
