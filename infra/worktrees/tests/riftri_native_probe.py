"""Checked access to the actual pinned Hermes Git hardening helpers."""
from importlib import import_module
from pathlib import Path
from typing import Protocol, cast, runtime_checkable


@runtime_checkable
class NativeGitHardening(Protocol):
    def noninteractive_repo_git_env(self, cwd: Path) -> object: ...
    def harden_git_argv(self, args: list[str]) -> object: ...


def native_hardening() -> NativeGitHardening:
    module = import_module("hermes_cli._subprocess_compat")
    if not isinstance(module, NativeGitHardening):
        raise RuntimeError("Pinned Hermes Git hardening helpers unavailable")
    return module


def hardened_env(native: NativeGitHardening, cwd: Path) -> dict[str, str]:
    result = native.noninteractive_repo_git_env(cwd)
    assert isinstance(result, dict), "Hermes Git hardening discovery failed"
    values = cast(dict[object, object], result)
    assert all(isinstance(key, str) and isinstance(value, str) for key, value in values.items())
    return cast(dict[str, str], values)


def hardened_argv(native: NativeGitHardening, argv: list[str]) -> list[str]:
    result = native.harden_git_argv(argv)
    assert isinstance(result, list)
    values = cast(list[object], result)
    assert all(isinstance(value, str) for value in values)
    return cast(list[str], values)
