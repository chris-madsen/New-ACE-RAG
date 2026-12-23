"""Pinned pnpm distribution and native Hermes terminal settings.

Only bootstrap/mount configuration; pnpm owns package layout, sharing, lockfile,
integrity checks and maintenance. No alternative dependency manager.
"""
from __future__ import annotations

import base64
import hashlib
from collections.abc import Mapping
from http.client import HTTPResponse
import json
import os
from pathlib import Path
import posixpath
import stat
import shlex
import shutil
import subprocess
import tarfile
import tempfile
import urllib.request
from typing import cast

VERSION = "11.29.0"
ARCHIVE_URL = "https://registry.npmjs.org/pnpm/-/pnpm-11.29.0.tgz"
# Same fixed-output digest as nix/pnpm.nix.
ARCHIVE_SHA256 = base64.b64decode("KRC2QNZQT2gqEbSzvKlmj/gS1B3XojzRWWlExEIU23E=").hex()

BEGIN = "<!-- ACE managed package-manager preference -->"
END = "<!-- /ACE managed package-manager preference -->"
GUIDANCE = """For JavaScript/TypeScript work, use pnpm, not npm or npx. In ACE use pinned pnpm 11.29.0, pnpm install --frozen-lockfile --ignore-scripts, pnpm run and pnpm exec. Reuse the persistent pnpm store and metadata cache. Each worktree has its own node_modules links. Never prune the shared store or remove another worktree's dependencies on agent exit. Do not mix npm and pnpm installations in one worktree. A different project's explicit package-manager contract or a named legacy CI/provenance qualification is an exception, not the default."""


def profile_guidance(previous: str) -> str:
    """Update only the managed preference block, preserving user-authored text."""
    block = BEGIN + "\n" + GUIDANCE + "\n" + END
    if BEGIN not in previous and END not in previous:
        return previous + ("\n\n" if previous else "") + block + "\n"
    if previous.count(BEGIN) != 1 or previous.count(END) != 1:
        raise RuntimeError("Ambiguous ACE package-manager preference")
    start, end = previous.index(BEGIN), previous.index(END)
    if start >= end:
        raise RuntimeError("Invalid ACE package-manager preference")
    return previous[:start] + block + previous[end + len(END):]


def private_dir(path: str | Path) -> Path:
    path = Path(path)
    path.mkdir(parents=True, mode=0o700, exist_ok=True)
    info = path.lstat()
    if (not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid()
            or (stat.S_IMODE(info.st_mode) & 0o077) != 0):
        raise RuntimeError("Invalid pnpm state directory")
    return path.resolve(strict=True)


def state_dirs(state: str | Path, root: str | Path) -> tuple[Path, Path]:
    state = private_dir(state)
    root = Path(root).resolve(strict=True)
    if state.is_relative_to(root) or root.is_relative_to(state) or ":" in str(state):
        raise RuntimeError("pnpm state must be outside the disposable worktrees")
    return private_dir(state / "store"), private_dir(state / "cache")


def environment(store: str | Path, cache: str | Path) -> dict[str, str]:
    return {"PNPM_CONFIG_STORE_DIR": str(store), "PNPM_CONFIG_CACHE_DIR": str(cache)}


def verify_archive(path: str | Path) -> None:
    with open(path, "rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != ARCHIVE_SHA256:
            raise RuntimeError("Pinned pnpm archive checksum mismatch")


def _object(value: object, label: str) -> dict[str, object]:
    if not isinstance(value, dict):
        raise RuntimeError(f"Invalid {label}")
    result: dict[str, object] = {}
    for key, entry in cast(dict[object, object], value).items():
        if not isinstance(key, str):
            raise RuntimeError(f"Invalid {label}")
        result[key] = entry
    return result


def prepare_distribution(state: str | Path, archive: str | Path | None = None) -> tuple[Path, Path]:
    """Install exact published package once, from the pinned distribution bytes."""
    state = private_dir(state)
    cached = state / ("pnpm-" + VERSION + ".tgz")
    if cached.is_symlink():
        raise RuntimeError("Invalid pnpm archive path")
    if archive is not None:
        verify_archive(archive)
        if Path(archive).resolve() != cached.resolve():
            shutil.copyfile(archive, cached)
    elif not cached.exists():
        with tempfile.NamedTemporaryFile(dir=state, delete=False) as output:
            temporary = Path(output.name)
            try:
                response = cast(object, urllib.request.urlopen(ARCHIVE_URL, timeout=60))
                if not isinstance(response, HTTPResponse):
                    raise RuntimeError("Invalid pinned pnpm archive response")
                with response:
                    shutil.copyfileobj(response, output)
                output.flush()
                verify_archive(temporary)
                os.replace(temporary, cached)
            finally:
                temporary.unlink(missing_ok=True)
    verify_archive(cached)
    package = state / ("pnpm-" + VERSION)
    if package.is_symlink():
        raise RuntimeError("Invalid pinned pnpm distribution path")
    if not package.exists():
        with tempfile.TemporaryDirectory(dir=state) as directory:
            with tarfile.open(cached, "r:gz") as source:
                source.extractall(directory, filter="data")
            extracted = Path(directory) / "package"
            if not extracted.is_dir():
                raise RuntimeError("Pinned pnpm package missing")
            os.replace(extracted, package)
    if package.is_symlink() or not package.is_dir():
        raise RuntimeError("Invalid pinned pnpm distribution path")
    manifest = _object(cast(object, json.loads((package / "package.json").read_text())), "pnpm manifest")
    if manifest.get("name") != "pnpm" or manifest.get("version") != VERSION:
        raise RuntimeError("Pinned pnpm distribution identity mismatch")
    bins = _object(manifest.get("bin"), "pnpm manifest bin")
    relative_entry = bins.get("pnpm")
    if not isinstance(relative_entry, str) or not relative_entry:
        raise RuntimeError("Invalid pinned pnpm entrypoint")
    entry = (package / relative_entry).resolve(strict=True)
    if not entry.is_relative_to(package.resolve()):
        raise RuntimeError("Invalid pinned pnpm entrypoint")
    launcher = state / "pnpm"
    if launcher.is_symlink() or (launcher.exists() and not launcher.is_file()):
        raise RuntimeError("Invalid pnpm launcher")
    # Use the stock terminal image's Node. Mount the actual distribution read-only.
    script = ("#!/bin/sh\nexec node " + shlex.quote(str(entry)) + ' "$@"\n').encode("utf-8")
    with tempfile.NamedTemporaryFile(dir=state, prefix=".pnpm-launcher-", delete=False) as output:
        temp_launcher = Path(output.name)
        try:
            _ = output.write(script)
            output.flush()
            os.fsync(output.fileno())
            os.chmod(temp_launcher, 0o755)
            os.replace(temp_launcher, launcher)
        finally:
            temp_launcher.unlink(missing_ok=True)
    return package, launcher


def _canonical_mount_target(target: str) -> str:
    if not target or not target.startswith("/") or "\x00" in target or ".." in Path(target).parts:
        raise RuntimeError("Invalid Docker volume")
    normalized = posixpath.normpath(target)
    return "/" + normalized.lstrip("/") if normalized.startswith("//") else normalized


def docker_settings(terminal: Mapping[str, object], store: str | Path, cache: str | Path,
                    distribution: str | Path, launcher: str | Path) -> dict[str, object]:
    for item in (store, cache, distribution, launcher):
        text = str(item)
        if not text or ":" in text or "\x00" in text:
            raise RuntimeError("Invalid pnpm mount path")
    required = [f"{store}:{store}", f"{cache}:{cache}",
                f"{distribution}:{distribution}:ro", f"{launcher}:/usr/local/bin/pnpm:ro"]
    targets = {_canonical_mount_target(value.split(":")[1]) for value in required}
    extra: list[str] = []
    volumes = terminal.get("docker_volumes")
    if volumes is None:
        volumes = []
    if not isinstance(volumes, (list, tuple)):
        raise RuntimeError("Invalid Docker volumes")
    for value in cast("list[object] | tuple[object, ...]", volumes):
        if value in required:
            continue
        if not isinstance(value, str) or "\x00" in value:
            raise RuntimeError("Invalid Docker volume")
        parts = value.split(":")
        if len(parts) not in (2, 3) or not parts[0] or not parts[1]:
            raise RuntimeError("Invalid Docker volume")
        if _canonical_mount_target(parts[1]) in targets:
            raise RuntimeError("Conflicting pnpm Docker mount")
        extra.append(value)
    raw_env = terminal.get("docker_env")
    docker_env = {} if raw_env is None else _object(raw_env, "Docker environment")
    return {**terminal, "docker_volumes": extra + required,
            "docker_env": {**docker_env, **environment(store, cache)}}


def verify_host_pnpm() -> None:
    executable = shutil.which("pnpm")
    if not executable or subprocess.check_output(
        [executable, "--version"], text=True, timeout=30
    ).strip() != VERSION:
        raise RuntimeError("Host mode requires pinned pnpm 11.29.0 (nix develop)")
