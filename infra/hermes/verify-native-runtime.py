"""Verify the exact reviewed fork and historical patch receipts; never apply patches."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]

def verify(source):
    pin = json.loads((ROOT / "infra/hermes/native-runtime.json").read_text())
    inputs = json.loads((ROOT / "infra/oci-images/runner-image-inputs.json").read_text())
    for key in ("hermesRepository", "hermesRevision", "hermesTree"):
        if pin[key] != inputs[key]:
            raise ValueError(f"Runner and native runtime pin disagree: {key}")
    def git(*args):
        return subprocess.check_output(["git", "-C", str(source), *args], text=True).strip()
    if git("rev-parse", "HEAD") != pin["hermesRevision"] or git("rev-parse", "HEAD^{tree}") != pin["hermesTree"]:
        raise ValueError("Wrong pinned Hermes checkout")
    if git("status", "--porcelain", "--untracked-files=all"):
        raise ValueError("Hermes source checkout is not clean")
    for path, digest in pin["sourceSha256"].items():
        if hashlib.sha256((source / path).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Native source mismatch: {path}")
    patch_dir = ROOT / "infra/patches/hermes"
    if {p.name for p in patch_dir.glob("*.patch")} != set(pin["historicalPatchSha256"]):
        raise ValueError("Unexpected patch receipt set")
    for name, digest in pin["historicalPatchSha256"].items():
        if hashlib.sha256((patch_dir / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Historical patch mismatch: {name}")
    print(f"Verified Hermes {pin['hermesRevision']}: {len(pin['sourceSha256'])} source hashes, {len(pin['historicalPatchSha256'])} historical patches")

if __name__ == "__main__":
    verify(Path(sys.argv[1]).resolve(strict=True))
