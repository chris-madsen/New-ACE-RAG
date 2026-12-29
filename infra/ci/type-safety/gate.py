"""Strict first-party diagnostics with an immutable, shrinking legacy allowance."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
from typing import final

from pydantic import BaseModel, TypeAdapter

ROOT = Path(__file__).resolve().parents[3]
QUALITY = ROOT / "infra/ci/type-safety"
BASELINE = QUALITY / "legacy-diagnostics.json"
BASELINE_PATH = BASELINE.relative_to(ROOT).as_posix()
type Ledger = dict[str, dict[str, int]]
LEDGER: TypeAdapter[Ledger] = TypeAdapter(Ledger)


@final
class PyrightDiagnostic(BaseModel):
    file: str
    rule: str | None = None
    severity: str
    message: str


@final
class PyrightReport(BaseModel):
    generalDiagnostics: list[PyrightDiagnostic]


@final
class RuffDiagnostic(BaseModel):
    filename: str
    code: str | None
    message: str


@final
class ESLintMessage(BaseModel):
    ruleId: str | None
    severity: int
    message: str
    fatal: bool = False


@final
class ESLintReport(BaseModel):
    filePath: str
    messages: list[ESLintMessage]


RUFF: TypeAdapter[list[RuffDiagnostic]] = TypeAdapter(list[RuffDiagnostic])
ESLINT: TypeAdapter[list[ESLintReport]] = TypeAdapter(list[ESLintReport])
TS_LINE = re.compile(r"^(.+)\(\d+,\d+\): error (TS\d+): (.*)$")


def _run_process(args: list[str], allowed: tuple[int, ...] = (0,)) -> subprocess.CompletedProcess[str]:
    proc = subprocess.run(args, cwd=ROOT, capture_output=True, text=True, check=False)
    if proc.returncode not in allowed:
        raise RuntimeError(f"{args[0]} failed ({proc.returncode}): {proc.stderr}\n{proc.stdout[:2000]}")
    return proc


def run(args: list[str], allowed: tuple[int, ...] = (0,)) -> str:
    return _run_process(args, allowed).stdout


def record(ledger: dict[str, Counter[str]], tool: str, file: str,
           rule: str, message: str) -> None:
    path = Path(file)
    path = (ROOT / path).resolve() if not path.is_absolute() else path.resolve()
    relative = path.relative_to(ROOT).as_posix()
    normalized = message.replace(str(ROOT), "<repo>")
    digest = hashlib.sha256(normalized.encode()).hexdigest()[:32]
    fingerprint = ":".join(digest[i:i + 8] for i in range(0, 32, 8))
    ledger.setdefault(relative, Counter())[f"{tool}:{rule}:{fingerprint}"] += 1


def collect() -> Ledger:
    ledger: dict[str, Counter[str]] = {}
    pyright = run([str(ROOT / ".venv/bin/basedpyright"), "--project",
                   str(ROOT / "pyproject.toml"), "--pythonpath", sys.executable,
                   "--outputjson"], (0, 1))
    for diag in PyrightReport.model_validate_json(pyright).generalDiagnostics:
        record(ledger, "pyright", diag.file, diag.rule or diag.severity, diag.message)
    ruff = run([str(ROOT / ".venv/bin/ruff"), "check", "--config",
                str(ROOT / "pyproject.toml"), "--output-format", "json",
                "."], (0, 1))
    for diag in RUFF.validate_json(ruff):
        record(ledger, "ruff", diag.filename, diag.code or "unknown", diag.message)
    ts_proc = _run_process(["node", "node_modules/typescript-native/bin/tsc", "-p",
                            str(QUALITY / "tsconfig.json"), "--pretty", "false"], (0, 1, 2))
    if ts_proc.stderr.strip():
        raise RuntimeError(f"TypeScript check wrote unexpected stderr: {ts_proc.stderr[:2000]}")
    ts_matches = 0
    for line in ts_proc.stdout.splitlines():
        match = TS_LINE.match(line)
        if match:
            file, rule, message = match.groups()
            record(ledger, "ts", file, rule, message)
            ts_matches += 1
        elif line.strip() and not line.startswith((" ", "\t")):
            raise RuntimeError(f"Unattributed compiler diagnostic: {line}")
    if ts_proc.returncode != 0 and ts_matches == 0:
        raise RuntimeError(f"TypeScript check failed ({ts_proc.returncode}) without attributed diagnostics")
    eslint = run(["node", "node_modules/eslint/bin/eslint.js", "--config",
                  str(QUALITY / "eslint.config.mjs"), "--format", "json",
                  "--no-error-on-unmatched-pattern",
                  "**/*.{mjs,js,ts,cjs,mts,cts,tsx,jsx}"], (0, 1))
    for report in ESLINT.validate_json(eslint):
        for msg in report.messages:
            if msg.fatal:
                raise RuntimeError(f"ESLint fatal diagnostic in {report.filePath}: {msg.message}")
            record(ledger, "eslint", report.filePath, msg.ruleId or "unknown", msg.message)
    return {path: dict(sorted(counter.items())) for path, counter in sorted(ledger.items())}


def strict_path(path: str) -> bool:
    return path.startswith(("src/", "infra/ci/type-safety/")) or path == "infra/release/github-app-auth.mjs"


def additions(actual: Ledger, allowed: Ledger) -> Ledger:
    return {path: extra for path, diagnostics in actual.items()
            if (extra := {key: count - allowed.get(path, {}).get(key, 0)
                          for key, count in diagnostics.items()
                          if count > allowed.get(path, {}).get(key, 0)})}


def validate_baseline(allowed: Ledger, base: str | None) -> None:
    if any(strict_path(path) for path in allowed):
        raise RuntimeError("Strict paths cannot have legacy diagnostic allowances")
    if any(count <= 0 for diagnostics in allowed.values() for count in diagnostics.values()):
        raise RuntimeError("Nonpositive legacy allowance")
    if base is None:
        return
    if re.fullmatch(r"[a-f0-9]{40}", base) is None:
        raise ValueError("Expected an exact Git base SHA")
    paths = set(run(["git", "ls-tree", "-r", "--name-only", base]).splitlines())
    if not set(allowed) <= paths:
        raise RuntimeError("Legacy allowances cannot cover newly added files")
    if BASELINE_PATH in paths:
        old = LEDGER.validate_json(run(["git", "show", f"{base}:{BASELINE_PATH}"]))
        if additions(allowed, old):
            raise RuntimeError("Legacy allowances may shrink, never increase")
    # New suppression comments are not a way around the type-safety gate.
    diff_base = run(["git", "merge-base", base, "HEAD"]).strip()
    diff = run(["git", "diff", "--unified=0", diff_base, "--", "*.py", "*.pyi", "*.ts", "*.js", "*.mjs", "*.cjs", "*.mts", "*.cts", "*.tsx", "*.jsx"])
    check_suppression_diff(diff)


JS_TS_SUFFIXES = (".js", ".mjs", ".cjs", ".ts", ".mts", ".cts", ".jsx", ".tsx")


def check_suppression_diff(diff: str) -> None:
    suppression = re.compile(r"(?:#\s*(?:(?:basedpyright|pyright|ruff|flake8)\s*:|type\s*:\s*ignore\b|noqa\b)|@ts-(?:ignore|nocheck|expect-error)\b|(?:/\*|//)\s*eslint(?:\s|[-*])|eslint-disable)", re.IGNORECASE)
    multiline_eslint = re.compile(r"^\s*\*?\s*eslint(?:\s|[-*])", re.IGNORECASE)
    current_path: str | None = None
    in_block_comment = False
    for line in diff.splitlines():
        if line.startswith("+++ "):
            target = line[4:].strip()
            current_path = target[2:] if target.startswith("b/") else None
            in_block_comment = False
            continue
        if line.startswith("@@ "):
            in_block_comment = False
            continue
        if not line.startswith("+") or line.startswith("+++"):
            continue
        added = line[1:]
        if suppression.search(added):
            # The policy's own regex literal in gate.py is not a suppression comment.
            if current_path == "infra/ci/type-safety/gate.py" and added.lstrip().startswith("suppression = re.compile("):
                continue
            raise RuntimeError("New unchecked suppression comment; repair the boundary instead")
        if current_path is not None and current_path.endswith(JS_TS_SUFFIXES):
            if in_block_comment and multiline_eslint.search(added):
                raise RuntimeError("New unchecked suppression comment; repair the boundary instead")
            open_index = added.rfind("/*")
            close_index = added.rfind("*/")
            if open_index != -1 and open_index > close_index:
                in_block_comment = True
            elif close_index != -1 and in_block_comment:
                in_block_comment = False


def write_baseline(ledger: Ledger) -> None:
    rows = (json.dumps(path) + ":" + json.dumps(diag, separators=(",", ":"), sort_keys=True)
            for path, diag in sorted(ledger.items()))
    BASELINE.write_text("{\n" + ",\n".join(rows) + "\n}\n")


def main() -> None:
    actual = collect()
    if sys.argv[1:] == ["--initialize"]:
        if BASELINE.exists():
            raise RuntimeError("Refusing to overwrite an existing legacy baseline")
        strict = {path: diag for path, diag in actual.items() if strict_path(path)}
        if strict:
            print(json.dumps(strict, indent=2))
            raise RuntimeError("New/migrated paths must pass without allowances")
        write_baseline(actual)
        return
    if len(sys.argv) > 2:
        raise RuntimeError("Expected at most one base commit SHA")
    allowed = LEDGER.validate_json(BASELINE.read_text())
    pruning = sys.argv[1:] == ["--prune"]
    validate_baseline(allowed, sys.argv[1] if len(sys.argv) == 2 and not pruning else None)
    new = additions(actual, allowed)
    count = sum(sum(diag.values()) for diag in actual.values())
    if new:
        print(json.dumps(new, indent=2))
        raise RuntimeError("Type safety regression; run the individual checkers for messages")
    stale = additions(allowed, actual)
    if pruning:
        write_baseline(actual)
    elif stale:
        raise RuntimeError("Legacy diagnostics improved: run gate.py --prune and commit the shrinking baseline")
    print(f"PASS: strict new/migrated paths; {count} remaining recorded legacy diagnostics")


if __name__ == "__main__":
    main()
