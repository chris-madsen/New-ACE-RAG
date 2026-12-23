from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import sys
import unittest
from pathlib import Path
from typing import cast, final

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from infra.scripts.harbor_oauth_lease import KubernetesLeaseLock, LeaseLostError


@final
class ApiError(Exception):
    def __init__(self, status: int) -> None:
        self.status = status


@dataclass
class Metadata:
    name: str
    namespace: str
    resource_version: str = "1"


@dataclass
class Spec:
    holder_identity: str
    lease_duration_seconds: int
    acquire_time: datetime
    renew_time: datetime
    lease_transitions: int = 0


@dataclass
class Lease:
    metadata: Metadata
    spec: Spec


@final
class FakeApiClient:
    def __init__(self) -> None:
        self.closed = False

    def close(self) -> None:
        self.closed = True


def lease_dict(value: object) -> dict[object, object]:
    assert isinstance(value, dict)
    return cast(dict[object, object], value)


@final
class FakeLeaseApi:
    def __init__(self) -> None:
        self.value: Lease | dict[object, object] | None = None
        self.fail_replace = False
        self.api_client = FakeApiClient()

    @property
    def holder(self) -> object:
        return lease_dict(lease_dict(self.value)["spec"])["holderIdentity"]

    def read_namespaced_lease(self, name: str, namespace: str) -> object:
        if self.value is None:
            raise ApiError(404)
        return self.value

    def create_namespaced_lease(self, namespace: str, body: object) -> object:
        if self.value is not None:
            raise ApiError(409)
        self.value = lease_dict(body)
        return body

    def replace_namespaced_lease(self, name: str, namespace: str, body: object) -> object:
        if self.fail_replace:
            raise ApiError(409)
        if isinstance(body, Lease):
            if not isinstance(self.value, Lease) or body.metadata.resource_version != self.value.metadata.resource_version:
                raise ApiError(409)
            body.metadata.resource_version = str(int(self.value.metadata.resource_version) + 1)
            self.value = body
        else:
            updated = lease_dict(body)
            metadata = lease_dict(updated["metadata"])
            current_metadata = lease_dict(lease_dict(self.value)["metadata"])
            if metadata.get("resourceVersion") != current_metadata.get("resourceVersion"):
                raise ApiError(409)
            version = current_metadata.get("resourceVersion", "1")
            assert isinstance(version, str)
            metadata["resourceVersion"] = str(int(version) + 1)
            self.value = updated
        return body


class HarborOAuthLeaseTests(unittest.IsolatedAsyncioTestCase):
    async def test_acquires_and_releases_without_deleting_the_lease(self) -> None:
        now = datetime.now(timezone.utc)
        api = FakeLeaseApi()
        lock = KubernetesLeaseLock(api, "ace-harbor-trusted", now=lambda: now, heartbeat_seconds=15)
        async with lock:
            self.assertEqual(api.holder, lock.identity)
            self.assertEqual(lease_dict(lease_dict(api.value)["metadata"])["name"], "ace-harbor-oauth-refresh")
        self.assertEqual(api.holder, "")
        self.assertIsNotNone(api.value)

    async def test_closes_its_owned_api_client_after_release(self) -> None:
        api = FakeLeaseApi()
        lock = KubernetesLeaseLock(api, "ace-harbor-trusted")
        await lock.close()
        self.assertTrue(api.api_client.closed)

    async def test_waits_until_an_existing_lease_expires(self) -> None:
        now = [datetime.now(timezone.utc)]
        api = FakeLeaseApi()
        api.value = Lease(
            Metadata("ace-harbor-oauth-refresh", "ace-harbor-trusted"),
            Spec("another-runner", 2, now[0], now[0], 0),
        )

        async def advance(_seconds: float) -> None:
            now[0] += timedelta(seconds=1)

        lock = KubernetesLeaseLock(api, "ace-harbor-trusted", now=lambda: now[0],
                                   sleep=advance, heartbeat_seconds=15, acquire_timeout_seconds=5)
        async with lock:
            assert isinstance(api.value, Lease)
            self.assertEqual(api.value.spec.holder_identity, lock.identity)
            self.assertEqual(api.value.spec.lease_transitions, 1)

    async def test_invalid_transitions_cannot_be_taken_over(self) -> None:
        api = FakeLeaseApi()
        now = datetime.now(timezone.utc)
        api.value = {
            "metadata": {"resourceVersion": "1"},
            "spec": {"holderIdentity": "", "leaseTransitions": True},
        }
        lock = KubernetesLeaseLock(api, "ace-harbor-trusted", now=lambda: now)
        with self.assertRaises(RuntimeError):
            await lock.acquire()
        self.assertEqual(api.holder, "")

    async def test_invalid_active_lease_cannot_be_taken_over(self) -> None:
        now = datetime.now(timezone.utc)
        for spec in (
            {"holderIdentity": "other", "leaseDurationSeconds": True, "renewTime": now},
            {"holderIdentity": "other", "leaseDurationSeconds": 60},
            {"holderIdentity": 42, "leaseDurationSeconds": 1, "renewTime": now - timedelta(seconds=2)},
        ):
            api = FakeLeaseApi()
            api.value = {"metadata": {"resourceVersion": "1"}, "spec": spec}
            lock = KubernetesLeaseLock(api, "ace-harbor-trusted", now=lambda: now)
            with self.assertRaises(ValueError):
                await lock.acquire()
            self.assertEqual(api.holder, spec["holderIdentity"])

    def test_requires_lease_operations(self) -> None:
        with self.assertRaises(TypeError):
            KubernetesLeaseLock(object(), "ace-harbor-trusted")

    async def test_heartbeat_conflict_marks_lock_lost_and_fails_closed(self) -> None:
        api = FakeLeaseApi()
        lock = KubernetesLeaseLock(
            api, "ace-harbor-trusted", heartbeat_seconds=0.01,
            sleep=lambda _: asyncio.sleep(0),
        )
        await lock.acquire()
        await lock.start_heartbeat()
        api.fail_replace = True
        await asyncio.wait_for(lock.lost.wait(), 1)
        with self.assertRaises(LeaseLostError):
            lock.assert_held()
        api.fail_replace = False
        await lock.release()


    async def test_reacquiring_same_identity_renews_expired_lease(self) -> None:
        now = datetime.now(timezone.utc)
        api = FakeLeaseApi()
        api.value = Lease(
            Metadata("ace-harbor-oauth-refresh", "ace-harbor-trusted", "1"),
            Spec("same-runner", 10, now - timedelta(seconds=30), now - timedelta(seconds=25), 0),
        )
        lock = KubernetesLeaseLock(api, "ace-harbor-trusted", identity="same-runner", now=lambda: now)
        await lock.acquire()
        assert isinstance(api.value, Lease)
        self.assertEqual(api.value.spec.renew_time, now)
        self.assertEqual(api.value.spec.lease_duration_seconds, 60)
        self.assertEqual(api.value.metadata.resource_version, "2")
        await lock.release()

    async def test_assert_held_fails_when_local_monotonic_deadline_expires(self) -> None:
        clock = [100.0]
        api = FakeLeaseApi()
        lock = KubernetesLeaseLock(api, "ace-harbor-trusted", monotonic=lambda: clock[0])
        await lock.acquire()
        clock[0] = 200.0
        with self.assertRaises(LeaseLostError):
            lock.assert_held()
        self.assertTrue(lock.lost.is_set())
        await lock.release()

    async def test_naive_iso_string_timestamp_normalizes_to_utc(self) -> None:
        now = datetime(2026, 12, 22, 12, 0, 0, tzinfo=timezone.utc)
        api = FakeLeaseApi()
        api.value = {
            "metadata": {"resourceVersion": "1"},
            "spec": {
                "holderIdentity": "other-runner",
                "leaseDurationSeconds": 10,
                "renewTime": "2026-12-22T11:59:00",
            },
        }
        lock = KubernetesLeaseLock(api, "ace-harbor-trusted", now=lambda: now)
        await lock.acquire()
        self.assertEqual(api.holder, lock.identity)
        await lock.release()


if __name__ == "__main__":
    unittest.main()
