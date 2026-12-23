"""Crash-recoverable Kubernetes Lease for one Harbor OAuth refresh transaction."""
from __future__ import annotations

import asyncio
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import time
import uuid
from collections.abc import Awaitable, Callable
from types import TracebackType
from typing import Protocol, cast, runtime_checkable


class LeaseLostError(RuntimeError):
    """The Harbor OAuth refresh transaction no longer owns its Lease."""


@runtime_checkable
class LeaseApi(Protocol):
    def read_namespaced_lease(self, name: str, namespace: str) -> object: ...
    def create_namespaced_lease(self, namespace: str, body: object) -> object: ...
    def replace_namespaced_lease(self, name: str, namespace: str, body: object) -> object: ...


def _get(value: object, key: str, api_key: str | None = None, default: object = None) -> object:
    if isinstance(value, dict):
        mapping = cast(dict[object, object], value)
        return mapping.get(api_key or key, mapping.get(key, default))
    return cast(object, getattr(value, key, default))


def _set(value: object, key: str, item: object, api_key: str | None = None) -> None:
    if isinstance(value, dict):
        cast(dict[object, object], value)[api_key or key] = item
    else:
        setattr(value, key, item)


def _time(value: object) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if isinstance(value, str):
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
    raise ValueError("Kubernetes Lease contains an invalid timestamp")


def _status(error: BaseException) -> int | None:
    value = cast(object, getattr(error, "status", None))
    return value if type(value) is int else None


class KubernetesLeaseLock:
    """Acquire, renew and release one namespaced Lease without deleting its record."""

    def __init__(
        self,
        api: object,
        namespace: str,
        *,
        name: str = "ace-harbor-oauth-refresh",
        identity: str | None = None,
        lease_seconds: int = 60,
        heartbeat_seconds: float = 15,
        acquire_timeout_seconds: float = 600,
        now: Callable[[], datetime] | None = None,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        monotonic: Callable[[], float] = time.monotonic,
    ) -> None:
        if not namespace or not name or lease_seconds < 10:
            raise ValueError("Kubernetes OAuth Lease identity or duration is invalid")
        if heartbeat_seconds <= 0 or heartbeat_seconds >= lease_seconds / 2:
            raise ValueError("Kubernetes OAuth Lease heartbeat is outside its safe bound")
        if acquire_timeout_seconds <= 0:
            raise ValueError("Kubernetes OAuth Lease wait deadline must be positive")
        if not isinstance(api, LeaseApi):
            raise TypeError("Kubernetes Lease API does not provide required operations")
        self.api: LeaseApi = api
        self.namespace: str = namespace
        self.name: str = name
        self.identity: str = identity or str(uuid.uuid4())
        self.lease_seconds: int = lease_seconds
        self.heartbeat_seconds: float = heartbeat_seconds
        self.acquire_timeout_seconds: float = acquire_timeout_seconds
        self.now: Callable[[], datetime] = now or (lambda: datetime.now(timezone.utc))
        self.sleep: Callable[[float], Awaitable[None]] = sleep
        self.monotonic: Callable[[], float] = monotonic
        self.lost: asyncio.Event = asyncio.Event()
        self._held: bool = False
        self._lease_deadline: float | None = None
        self._heartbeat_task: asyncio.Task[None] | None = None

    @staticmethod
    def _new_lease(name: str, namespace: str, identity: str, now: datetime, duration: int) -> dict[str, object]:
        return {
            "apiVersion": "coordination.k8s.io/v1",
            "kind": "Lease",
            "metadata": {"name": name, "namespace": namespace},
            "spec": {
                "holderIdentity": identity,
                "leaseDurationSeconds": duration,
                "acquireTime": now,
                "renewTime": now,
                "leaseTransitions": 0,
            },
        }

    def _expired(self, lease: object, now: datetime) -> bool:
        spec = _get(lease, "spec", default={})
        duration = _get(spec, "lease_duration_seconds", "leaseDurationSeconds")
        renewed = _time(_get(spec, "renew_time", "renewTime"))
        acquired = _time(_get(spec, "acquire_time", "acquireTime"))
        timestamp = renewed or acquired
        if type(duration) is not int or duration < 1 or timestamp is None:
            raise ValueError("Invalid active Kubernetes Lease expiry")
        return timestamp + timedelta(seconds=duration) <= now

    def _take_over(self, lease: object, now: datetime) -> object:
        updated = deepcopy(lease)
        spec = _get(updated, "spec")
        transitions = _get(spec, "lease_transitions", "leaseTransitions", 0)
        if transitions is None:
            transitions = 0
        if type(transitions) is not int or transitions < 0:
            raise ValueError("Kubernetes Lease contains invalid transitions")
        _set(spec, "holder_identity", self.identity, "holderIdentity")
        _set(spec, "lease_duration_seconds", self.lease_seconds, "leaseDurationSeconds")
        _set(spec, "acquire_time", now, "acquireTime")
        _set(spec, "renew_time", now, "renewTime")
        _set(spec, "lease_transitions", transitions + 1, "leaseTransitions")
        return updated

    async def acquire(self) -> None:
        if self._held:
            raise RuntimeError("Kubernetes OAuth Lease is already held by this lock")
        deadline = time.monotonic() + self.acquire_timeout_seconds
        while True:
            now = self.now()
            try:
                current = await asyncio.to_thread(self.api.read_namespaced_lease, self.name, self.namespace)
            except Exception as error:
                if _status(error) != 404:
                    raise RuntimeError("Could not read the Harbor OAuth refresh Lease") from None
                try:
                    body = self._new_lease(self.name, self.namespace, self.identity, now, self.lease_seconds)
                    started = self.monotonic()
                    await asyncio.to_thread(self.api.create_namespaced_lease, self.namespace, body)
                    self._held = True
                    self._lease_deadline = started + self.lease_seconds
                    return
                except Exception as create_error:
                    if _status(create_error) != 409:
                        raise RuntimeError("Could not create the Harbor OAuth refresh Lease") from None
            else:
                spec = _get(current, "spec", default={})
                holder = _get(spec, "holder_identity", "holderIdentity")
                if holder is not None and not isinstance(holder, str):
                    raise ValueError("Invalid Kubernetes Lease holder")
                if holder == self.identity:
                    try:
                        renewed = deepcopy(current)
                        renewed_spec = _get(renewed, "spec")
                        _set(renewed_spec, "lease_duration_seconds", self.lease_seconds, "leaseDurationSeconds")
                        _set(renewed_spec, "renew_time", now, "renewTime")
                        started = self.monotonic()
                        await asyncio.to_thread(
                            self.api.replace_namespaced_lease, self.name, self.namespace, renewed
                        )
                        self._held = True
                        self._lease_deadline = started + self.lease_seconds
                        return
                    except Exception as renew_error:
                        if _status(renew_error) != 409:
                            raise RuntimeError("Could not renew the Harbor OAuth refresh Lease") from None
                elif holder in (None, "") or self._expired(current, now):
                    try:
                        updated = self._take_over(current, now)
                        started = self.monotonic()
                        await asyncio.to_thread(
                            self.api.replace_namespaced_lease, self.name, self.namespace, updated
                        )
                        self._held = True
                        self._lease_deadline = started + self.lease_seconds
                        return
                    except Exception as update_error:
                        if _status(update_error) != 409:
                            raise RuntimeError("Could not take ownership of the Harbor OAuth refresh Lease") from None
            if time.monotonic() >= deadline:
                raise TimeoutError("Timed out waiting for the Harbor OAuth refresh Lease")
            await self.sleep(min(1.0, max(0.0, deadline - time.monotonic())))

    async def start_heartbeat(self) -> None:
        if not self._held:
            raise RuntimeError("Cannot renew an unowned Harbor OAuth Lease")
        if self._heartbeat_task is not None:
            raise RuntimeError("Harbor OAuth Lease heartbeat is already running")
        self._heartbeat_task = asyncio.create_task(self._heartbeat())

    async def _heartbeat(self) -> None:
        request_timeout = max(2.0, min(float(self.lease_seconds) / 2.0, self.heartbeat_seconds))
        while True:
            await self.sleep(self.heartbeat_seconds)
            try:
                current = await asyncio.wait_for(
                    asyncio.to_thread(self.api.read_namespaced_lease, self.name, self.namespace),
                    timeout=request_timeout,
                )
                spec = _get(current, "spec", default={})
                if (_get(spec, "holder_identity", "holderIdentity") != self.identity
                        or self._expired(current, self.now())):
                    raise LeaseLostError("Harbor OAuth refresh Lease ownership expired")
                updated = deepcopy(current)
                _set(_get(updated, "spec"), "renew_time", self.now(), "renewTime")
                started = self.monotonic()
                await asyncio.wait_for(
                    asyncio.to_thread(
                        self.api.replace_namespaced_lease, self.name, self.namespace, updated
                    ),
                    timeout=request_timeout,
                )
                self._lease_deadline = started + self.lease_seconds
            except asyncio.CancelledError:
                raise
            except Exception:
                self.lost.set()
                return

    def assert_held(self) -> None:
        if self._lease_deadline is not None and self.monotonic() >= self._lease_deadline:
            self.lost.set()
        if not self._held or self.lost.is_set():
            raise LeaseLostError("Harbor OAuth refresh Lease is no longer owned")

    async def release(self) -> None:
        if self._heartbeat_task is not None:
            self._heartbeat_task.cancel()
            try:
                await self._heartbeat_task
            except asyncio.CancelledError:
                pass
            self._heartbeat_task = None
        if not self._held:
            return
        try:
            current = await asyncio.to_thread(self.api.read_namespaced_lease, self.name, self.namespace)
            spec = _get(current, "spec", default={})
            if _get(spec, "holder_identity", "holderIdentity") != self.identity:
                self.lost.set()
                raise LeaseLostError("Harbor OAuth refresh Lease changed owners before release")
            updated = deepcopy(current)
            _set(_get(updated, "spec"), "holder_identity", "", "holderIdentity")
            _set(_get(updated, "spec"), "renew_time", self.now(), "renewTime")
            await asyncio.to_thread(
                self.api.replace_namespaced_lease, self.name, self.namespace, updated
            )
        except LeaseLostError:
            raise
        except Exception:
            self.lost.set()
            raise LeaseLostError("Could not safely release the Harbor OAuth refresh Lease") from None
        finally:
            self._held = False
            self._lease_deadline = None

    async def close(self) -> None:
        """Close the per-session Kubernetes client after the Lease is released."""
        if self._held:
            raise RuntimeError("Cannot close a held Harbor OAuth Lease client")
        api_client = _get(self.api, "api_client")
        close = _get(api_client, "close")
        if close is not None:
            if not callable(close):
                raise TypeError("Kubernetes Lease client close is not callable")
            await asyncio.to_thread(cast(Callable[[], object], close))

    async def __aenter__(self) -> "KubernetesLeaseLock":
        await self.acquire()
        try:
            await self.start_heartbeat()
        except BaseException:
            await self.release()
            raise
        return self

    async def __aexit__(self, _exc_type: type[BaseException] | None, _exc: BaseException | None, _traceback: TracebackType | None) -> None:
        await self.release()
