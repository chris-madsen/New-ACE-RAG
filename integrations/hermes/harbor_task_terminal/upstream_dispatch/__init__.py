"""dispatch: bring your own sandbox to Hermes Agent.

    hermes plugins install dispatch
    hermes config set plugins.entries.dispatch.settings.program ~/.hermes/dispatch.sh
    hermes config set terminal.backend dispatch

A program you write turns any infrastructure (Docker, Kubernetes, Apple containers, E2B, a VM pool)
into a Hermes terminal backend: Hermes calls it to spawn, exec in, pause and delete a sandbox per
session. The contract is in ``dispatch_env.py`` and README.md.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from .provider import DispatchProvider


@runtime_checkable
class DispatchContext(Protocol):
    def get_config(self, key: str, default: object = None) -> object: ...
    def register_terminal_environment_provider(self, provider: DispatchProvider) -> object: ...


def register(ctx: object) -> None:
    if not isinstance(ctx, DispatchContext):
        raise RuntimeError("Dispatch registration context unavailable")
    ctx.register_terminal_environment_provider(DispatchProvider(get_config=ctx.get_config))


__all__ = ["DispatchProvider", "register"]
