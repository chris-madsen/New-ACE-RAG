"""Verify the exact reviewed fork and historical patch receipts; never apply patches."""
from collections.abc import Mapping
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
from typing import cast

ROOT = Path(__file__).resolve().parents[2]


def _object(value: object) -> Mapping[object, object]:
    if not isinstance(value, dict):
        raise ValueError("Expected receipt object")
    return cast(dict[object, object], value)


def _read(path: Path) -> Mapping[object, object]:
    return _object(cast(object, json.loads(path.read_text())))


def _string(raw: Mapping[object, object], key: str) -> str:
    value = raw.get(key)
    if not isinstance(value, str) or not value:
        raise ValueError(f"Invalid receipt field: {key}")
    return value


@dataclass(frozen=True, slots=True)
class RuntimeIdentity:
    repository: str
    revision: str
    tree: str

    @classmethod
    def from_receipt(cls, raw: Mapping[object, object]) -> "RuntimeIdentity":
        result = cls(_string(raw, "hermesRepository"), _string(raw, "hermesRevision"),
                     _string(raw, "hermesTree"))
        if not all(re.fullmatch(r"[a-f0-9]{40}", sha) for sha in (result.revision, result.tree)):
            raise ValueError("Invalid Hermes revision or tree")
        return result


def _hashes(raw: Mapping[object, object], key: str, *, flat: bool = False) -> dict[str, str]:
    result: dict[str, str] = {}
    for name, digest in _object(raw.get(key)).items():
        if not isinstance(name, str) or not isinstance(digest, str):
            raise ValueError(f"Invalid hash receipt: {key}")
        path = PurePosixPath(name)
        if (not name or path.is_absolute() or ".." in path.parts or path.as_posix() != name
                or name == "." or (flat and len(path.parts) != 1)
                or re.fullmatch(r"[a-f0-9]{64}", digest) is None):
            raise ValueError(f"Invalid hash receipt: {key}")
        result[name] = digest
    if not result:
        raise ValueError(f"Empty hash receipt: {key}")
    return result


def verify(source: Path) -> None:
    pin = _read(ROOT / "infra/hermes/native-runtime.json")
    inputs = _read(ROOT / "infra/oci-images/runner-image-inputs.json")
    identity = RuntimeIdentity.from_receipt(pin)
    if identity != RuntimeIdentity.from_receipt(inputs):
        raise ValueError("Runner and native runtime pin disagree")
    source_hashes = _hashes(pin, "sourceSha256")
    patch_hashes = _hashes(pin, "historicalPatchSha256", flat=True)

    def git(*args: str) -> str:
        return subprocess.check_output(["git", "-C", str(source), *args], text=True).strip()

    if Path(git("rev-parse", "--show-toplevel")).resolve(strict=True) != source:
        raise ValueError("Hermes checkout path must be the repository root")
    if git("rev-parse", "HEAD") != identity.revision or git("rev-parse", "HEAD^{tree}") != identity.tree:
        raise ValueError("Wrong pinned Hermes checkout")
    if git("status", "--porcelain", "--untracked-files=all"):
        raise ValueError("Hermes source checkout is not clean")
    for path, digest in source_hashes.items():
        target = source / path
        if target.is_symlink() or not target.is_file():
            raise ValueError(f"Native source must be a regular file: {path}")
        if hashlib.sha256(target.read_bytes()).hexdigest() != digest:
            raise ValueError(f"Native source mismatch: {path}")
    patch_dir = ROOT / "infra/patches/hermes"
    if {p.name for p in patch_dir.glob("*.patch")} != set(patch_hashes):
        raise ValueError("Unexpected patch receipt set")
    for name, digest in patch_hashes.items():
        target = patch_dir / name
        if target.is_symlink() or not target.is_file():
            raise ValueError(f"Historical patch must be a regular file: {name}")
        if hashlib.sha256(target.read_bytes()).hexdigest() != digest:
            raise ValueError(f"Historical patch mismatch: {name}")
    print(f"Verified Hermes {identity.revision}: {len(source_hashes)} source hashes, {len(patch_hashes)} historical patches")


if __name__ == "__main__":
    verify(Path(sys.argv[1]).resolve(strict=True))
