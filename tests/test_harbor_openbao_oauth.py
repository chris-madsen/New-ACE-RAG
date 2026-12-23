from __future__ import annotations

import asyncio
import json
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import TracebackType
from infra.scripts.harbor_oauth_lease import KubernetesLeaseLock
from typing import ClassVar, cast, final
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from infra.scripts.harbor_openbao_oauth import OpenBaoClient, OpenBaoError, OpenBaoLogin, single_codex_row, validate_auth_store


VALID_AUTH: dict[str, object] = {"credential_pool": {"openai-codex": [{"auth_type": "oauth", "access_token": "synthetic-access", "refresh_token": "synthetic-refresh"}]}}


class OpenBaoFixture(BaseHTTPRequestHandler):
    requests: ClassVar[list[tuple[str, str, str | None, object]]] = []
    conflict: ClassVar[bool] = False

    def log_message(self, format: str, *args: object) -> None:
        return

    def _respond(self, status: int, value: dict[str, object]) -> None:
        body = json.dumps(value).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self) -> None:
        body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
        payload = cast(object, json.loads(body or b"{}"))
        type(self).requests.append(("POST", self.path, self.headers.get("X-Vault-Token"), payload))
        if self.path == "/v1/auth/kubernetes/login":
            self._respond(200, {"auth": {"client_token": "fixture-openbao-token", "lease_duration": 60, "renewable": True}})
        elif self.path == "/v1/kv/data/ace/local/harbor-hermes-oauth":
            if type(self).conflict:
                self._respond(409, {"errors": ["stale CAS synthetic-refresh"]})
            else:
                self._respond(200, {"data": {"version": 8}})
        elif self.path == "/v1/auth/token/revoke-self":
            self.send_response(204)
            self.end_headers()
        else:
            self._respond(404, {"errors": ["not found"]})

    def do_GET(self) -> None:
        type(self).requests.append(("GET", self.path, self.headers.get("X-Vault-Token"), None))
        if self.path == "/v1/kv/data/ace/local/harbor-hermes-oauth":
            self._respond(200, {"data": {"data": {"auth_json": json.dumps(VALID_AUTH)}, "metadata": {"version": 7}}})
        else:
            self._respond(404, {"errors": ["not found"]})


@final
class OpenBaoOAuthTests(unittest.TestCase):
    server: ClassVar[ThreadingHTTPServer]
    thread: ClassVar[threading.Thread]
    address: ClassVar[str]
    @classmethod
    def setUpClass(cls) -> None:
        OpenBaoFixture.requests = []
        OpenBaoFixture.conflict = False
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), OpenBaoFixture)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.address = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)

    def setUp(self) -> None:
        OpenBaoFixture.requests = []
        OpenBaoFixture.conflict = False
        self.temp = tempfile.TemporaryDirectory()
        self.jwt = Path(self.temp.name) / "service-account.jwt"
        self.jwt.write_text("eyJhbGciOiJub25lIn0.eyJzdWIiOiJzeW50aGV0aWMifQ.c2ln", encoding="utf-8")
        self.client = OpenBaoClient(self.address, "ace-harbor-hermes-oauth", self.jwt, timeout_seconds=2)

    def tearDown(self) -> None:
        self.temp.cleanup()

    def test_openbao_origin_is_loopback_only(self) -> None:
        for address in (
            "https://attacker.example",
            f"http://user:secret@127.0.0.1:{self.server.server_port}",
            f"http://user@localhost:{self.server.server_port}",
        ):
            with self.subTest(address=address), self.assertRaises(ValueError):
                OpenBaoClient(address, "ace-harbor-hermes-oauth", self.jwt)

    def test_projected_service_account_token_symlink_is_readable(self) -> None:
        target = Path(self.temp.name) / "rotated-token"
        target.write_text(self.jwt.read_text(encoding="utf-8"), encoding="utf-8")
        self.jwt.unlink()
        self.jwt.symlink_to(target)
        self.assertEqual(self.client.login().lease_duration, 60)

    def test_auth_json_validation_accepts_both_upstream_store_shapes(self) -> None:
        validate_auth_store(json.dumps(VALID_AUTH).encode())
        legacy = {"providers": {"openai-codex": {"auth_mode": "chatgpt", "tokens": {"access_token": "a", "refresh_token": "r"}}}}
        validate_auth_store(json.dumps(legacy).encode())

    def test_openbao_login_read_cas_write_and_revoke_stay_token_free_in_diagnostics(self) -> None:
        login = self.client.login()
        auth, version = self.client.read_auth_store(login.token)
        validate_auth_store(auth)
        updated = json.dumps(VALID_AUTH).encode()
        self.client.write_auth_store(login.token, version, updated)
        self.client.revoke(login.token)
        self.assertEqual(version, 7)
        self.assertEqual(OpenBaoFixture.requests[0][1], "/v1/auth/kubernetes/login")
        self.assertEqual(OpenBaoFixture.requests[0][3], {"role": "ace-harbor-hermes-oauth", "jwt": "eyJhbGciOiJub25lIn0.eyJzdWIiOiJzeW50aGV0aWMifQ.c2ln"})
        writes = [r for r in OpenBaoFixture.requests if r[1] == "/v1/kv/data/ace/local/harbor-hermes-oauth" and r[0] == "POST"]
        self.assertEqual(len(writes), 1)
        self.assertEqual(writes[0][2], "fixture-openbao-token")
        self.assertEqual(object_dict(writes[0][3])["options"], {"cas": 7})
        self.assertNotIn("fixture-openbao-token", repr(self.client))
        self.assertEqual(OpenBaoFixture.requests[-1][1], "/v1/auth/token/revoke-self")
        with self.assertRaises(ValueError):
            self.client.write_auth_store(login.token, True, updated)

    def test_cas_conflict_fails_closed_without_echoing_openbao_response(self) -> None:
        OpenBaoFixture.conflict = True
        login = self.client.login()
        with self.assertRaises(OpenBaoError) as caught:
            self.client.write_auth_store(login.token, 7, json.dumps(VALID_AUTH).encode())
        self.assertNotIn("synthetic-refresh", str(caught.exception))
        self.assertNotIn("fixture-openbao-token", str(caught.exception))

    def test_malformed_auth_store_is_rejected_without_fallback(self) -> None:
        malformed = {"credential_pool": {"openai-codex": [{"auth_type": "oauth",
            "access_token": {"not": "a token"}, "refresh_token": "fixture"}]}}
        for value in [b"{}", b"not-json", b"[]", json.dumps(malformed)]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                validate_auth_store(value)



class SharedOAuthIdentityTests(unittest.TestCase):
    def test_qualified_row_preserves_authoritative_route(self) -> None:
        row = {"id": "fixture", "auth_type": "oauth", "access_token": "a",
               "refresh_token": "r", "base_url": "http://legacy.invalid/codex"}
        raw = json.dumps({"credential_pool": {"openai-codex": [row]}}).encode()
        self.assertEqual(single_codex_row(raw), row)
        for extra in (row, {**row, "auth_type": "api_key"}):
            multiple = json.dumps({"credential_pool": {"openai-codex": [row, extra]}}).encode()
            self.assertIsNone(single_codex_row(multiple))


def object_dict(value: object) -> dict[object, object]:
    assert isinstance(value, dict)
    return cast(dict[object, object], value)


@final
class FakeOAuthLock:
    def __init__(self) -> None:
        self.lost = asyncio.Event()
        self.released = False
        self.closed = False

    async def acquire(self) -> None:
        pass

    async def start_heartbeat(self) -> None:
        pass

    def assert_held(self) -> None:
        if self.lost.is_set():
            raise RuntimeError("lease lost")

    async def release(self) -> None:
        self.released = True

    async def close(self) -> None:
        self.closed = True

    async def __aenter__(self) -> FakeOAuthLock:
        await self.acquire()
        await self.start_heartbeat()
        return self

    async def __aexit__(self, exc_type: type[BaseException] | None,
                        exc: BaseException | None, traceback: TracebackType | None) -> None:
        await self.release()


@final
class FakeOAuthClient:
    def __init__(self, raw: bytes) -> None:
        self.raw = raw
        self.writes: list[tuple[str, int, bytes]] = []
        self.revoked: list[str] = []
        self.version: int = 7
        self.fail_final_cas = False
        self.login_result = OpenBaoLogin("fixture-openbao-token", 60, True)

    def login(self) -> OpenBaoLogin:
        return self.login_result

    def read_auth_store(self, token: str) -> tuple[bytes, int]:
        assert token == "fixture-openbao-token"
        try:
            validate_auth_store(self.raw)
        except ValueError:
            raise OpenBaoError("Uncertain refresh is fenced") from None
        return self.raw, self.version

    def _write(self, token: str, version: int, raw: bytes) -> int:
        if version != self.version:
            raise OpenBaoError("CAS conflict")
        self.writes.append((token, version, raw))
        self.raw = raw
        self.version += 1
        return self.version

    def write_auth_store(self, token: str, version: int, raw: bytes) -> int:
        if self.fail_final_cas:
            raise OpenBaoError("CAS conflict")
        return self._write(token, version, raw)

    def write_pending_refresh(self, token: str, version: int, raw: bytes) -> int:
        return self._write(token, version, json.dumps({"ace_harbor_pending_refresh": {
            "previous_auth_json": raw.decode()}}).encode())

    def renew(self, token: str) -> OpenBaoLogin:
        return self.login_result

    def revoke(self, token: str) -> None:
        self.revoked.append(token)


@final
class OpenBaoOAuthStoreSessionTests(unittest.IsolatedAsyncioTestCase):
    async def test_stages_rotated_auth_only_in_runner_memory_and_cas_writes_then_cleans(self) -> None:
        from infra.scripts.harbor_openbao_oauth import OpenBaoOAuthStoreSession
        initial = json.dumps({"providers": {"openai-codex": {
            "auth_mode": "chatgpt", "tokens": {"access_token": "a", "refresh_token": "r"}}}}).encode()
        updated = json.dumps({"providers": {"openai-codex": {
            "auth_mode": "chatgpt", "tokens": {"access_token": "b", "refresh_token": "s"}}}}).encode()
        with tempfile.TemporaryDirectory() as directory:
            auth_path = Path(directory) / "auth.json"
            client, lease = FakeOAuthClient(initial), FakeOAuthLock()
            async with OpenBaoOAuthStoreSession(client, lease, auth_path):
                self.assertEqual(auth_path.read_bytes(), initial)
                self.assertEqual(auth_path.stat().st_mode & 0o777, 0o600)
                auth_path.write_bytes(updated)
            self.assertEqual(client.writes, [("fixture-openbao-token", 7, updated)])
            self.assertEqual(client.revoked, ["fixture-openbao-token"])
            self.assertTrue(lease.released)
            self.assertTrue(lease.closed)
            self.assertFalse(auth_path.exists())

    async def test_lease_loss_fails_closed_and_still_revokes_and_removes_auth(self) -> None:
        from infra.scripts.harbor_openbao_oauth import OpenBaoOAuthStoreSession
        initial = json.dumps({"providers": {"openai-codex": {
            "auth_mode": "chatgpt", "tokens": {"access_token": "a", "refresh_token": "r"}}}}).encode()
        with tempfile.TemporaryDirectory() as directory:
            auth_path = Path(directory) / "auth.json"
            client, lease = FakeOAuthClient(initial), FakeOAuthLock()
            with self.assertRaises(OpenBaoError):
                async with OpenBaoOAuthStoreSession(client, lease, auth_path) as session:
                    lease.lost.set()
                    with self.assertRaises(OpenBaoError):
                        session.assert_healthy()
            self.assertEqual(client.writes, [])
            self.assertEqual(client.revoked, ["fixture-openbao-token"])
            self.assertFalse(auth_path.exists())

@final
class ParallelOAuthTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        from test_harbor_oauth_lease import FakeLeaseApi
        self.api = FakeLeaseApi()
        self.row: dict[str, str] = {"id": "test-subscription", "auth_type": "oauth",
                    "access_token": "fixture-a", "refresh_token": "fixture-r"}
        self.raw = json.dumps({"credential_pool": {"openai-codex": [self.row]}}).encode()
        self.client = FakeOAuthClient(self.raw)
        self.rotations = 0

    def lock(self) -> KubernetesLeaseLock:
        return KubernetesLeaseLock(self.api, "ace-harbor-trusted", acquire_timeout_seconds=4,
                                  sleep=lambda _: asyncio.sleep(0.005), heartbeat_seconds=15)

    def request(self, **overrides: object) -> dict[str, object]:
        return {**{k: self.row[k] for k in ("id", "access_token", "refresh_token")},
                "timeout_seconds": 20, **overrides}

    def native(self, request: dict[str, object]) -> dict[str, object]:
        row, observed = object_dict(request["row"]), object_dict(request["observed"])
        if row["refresh_token"] != observed["refresh_token"]:
            return {k: row[k] for k in ("access_token", "refresh_token")}
        self.rotations += 1
        import time
        time.sleep(0.03)
        return {"access_token": "fixture-b", "refresh_token": "fixture-s", "last_refresh": "now"}

    async def test_parallel_sessions_overlap_and_one_refresh_is_committed(self) -> None:
        from infra.scripts.harbor_openbao_oauth import OpenBaoOAuthStoreSession, rotate_shared_codex
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory)
            one = OpenBaoOAuthStoreSession(self.client, self.lock(), p / "one/auth.json")
            two = OpenBaoOAuthStoreSession(self.client, self.lock(), p / "two/auth.json")
            async with one:
                self.assertEqual(await one.enable_parallel(), self.row["id"])
                async with two:
                    self.assertEqual(await two.enable_parallel(), self.row["id"])
                    # Both session contexts remain active without holding the lease.
                    one.assert_healthy()
                    two.assert_healthy()
                    self.assertEqual(self.api.holder, "")
                    results = await asyncio.gather(*(
                        rotate_shared_codex(self.client, self.lock(), self.request(), native_operation=self.native)
                        for _ in range(2)))
                    self.assertEqual(self.rotations, 1)
                    self.assertEqual({r["refresh_token"] for r in results}, {"fixture-s"})
                    self.assertEqual(len(self.client.writes), 2)
                    self.assertEqual(self.api.holder, "")
                one.assert_healthy()
            # Both sessions exited using old local snapshots; neither reverted the chain.
            self.assertEqual(len(self.client.writes), 2)
            row = single_codex_row(self.client.raw)
            assert row is not None
            self.assertEqual(row["refresh_token"], "fixture-s")
            self.assertFalse(one.auth_path.exists())
            self.assertFalse(two.auth_path.exists())

    async def test_stale_identity_rejected_before_provider_operation(self) -> None:
        from infra.scripts.harbor_openbao_oauth import rotate_shared_codex
        with self.assertRaises(OpenBaoError):
            await rotate_shared_codex(self.client, self.lock(), self.request(id="wrong"), native_operation=self.native)
        self.assertEqual(self.rotations, 0)
        self.assertEqual(self.client.writes, [])
        self.assertEqual(self.api.holder, "")

    async def test_cas_failure_never_returns_rotated_pair(self) -> None:
        from infra.scripts.harbor_openbao_oauth import rotate_shared_codex
        self.client.fail_final_cas = True
        with self.assertRaises(OpenBaoError):
            await rotate_shared_codex(self.client, self.lock(), self.request(), native_operation=self.native)
        self.assertEqual(self.rotations, 1)
        self.assertEqual(self.api.holder, "")
        # An uncertain final CAS leaves a durable unusable active record.
        # Neither a waiting refresh nor a new serial session may replay it.
        with self.assertRaises(OpenBaoError):
            await rotate_shared_codex(self.client, self.lock(), self.request(), native_operation=self.native)
        self.assertEqual(self.rotations, 1)

    async def test_provider_rate_limit_restores_original_without_retry(self) -> None:
        from infra.scripts.harbor_openbao_oauth import rotate_shared_codex
        failure: dict[str, object] = {"error": True, "code": "codex_rate_limited", "retry_after": 15}
        calls: list[object] = []
        def native(request: dict[str, object]) -> dict[str, object]:
            calls.append(request["operation"])
            return failure
        result = await rotate_shared_codex(self.client, self.lock(), self.request(), native_operation=native)
        self.assertEqual(result, failure)
        self.assertEqual(calls, ["refresh"])
        self.assertEqual(len(self.client.writes), 2)
        self.assertEqual(self.client.raw, self.raw)

    async def test_malformed_rate_limit_never_reopens_fence(self) -> None:
        from infra.scripts.harbor_openbao_oauth import rotate_shared_codex

        def native(request: dict[str, object]) -> dict[str, object]:
            return {"error": "true", "code": "codex_rate_limited"}

        with self.assertRaises(OpenBaoError):
            await rotate_shared_codex(self.client, self.lock(), self.request(), native_operation=native)
        with self.assertRaises(ValueError):
            validate_auth_store(self.client.raw)
        self.assertEqual(len(self.client.writes), 1)
        self.assertEqual(self.api.holder, "")

    async def test_multi_row_store_preserves_serial_mode(self) -> None:
        from infra.scripts.harbor_openbao_oauth import OpenBaoOAuthStoreSession
        store = {"credential_pool": {"openai-codex": [self.row, {**self.row, "id": "other"}]}}
        self.client.raw = json.dumps(store).encode()
        with tempfile.TemporaryDirectory() as directory:
            lock = self.lock()
            async with OpenBaoOAuthStoreSession(self.client, lock, Path(directory) / "auth.json") as session:
                self.assertIsNone(await session.enable_parallel())
                self.assertEqual(self.api.holder, lock.identity)
            self.assertEqual(self.client.writes, [])


    async def test_cleanup_still_fails_closed_when_auth_path_is_missing_after_lease_loss(self) -> None:
        from infra.scripts.harbor_openbao_oauth import OpenBaoOAuthStoreSession

        @final
        class LostLease:
            def __init__(self) -> None:
                self.released = False
                self.closed = False

            async def acquire(self) -> None:
                return

            async def start_heartbeat(self) -> None:
                return

            def assert_held(self) -> None:
                raise RuntimeError("lost")

            async def release(self) -> None:
                self.released = True

            async def close(self) -> None:
                self.closed = True

        lease = LostLease()
        with tempfile.TemporaryDirectory() as directory:
            auth_path = Path(directory) / "profile" / "auth.json"
            session = OpenBaoOAuthStoreSession(self.client, cast(KubernetesLeaseLock, cast(object, lease)), auth_path)
            _ = await session.__aenter__()
            auth_path.unlink()
            with self.assertRaises(OpenBaoError):
                _ = await session.__aexit__(None, None, None)
            self.assertTrue(lease.released)
            self.assertTrue(lease.closed)

    async def test_rotate_shared_codex_renews_short_ttl_openbao_token_during_refresh(self) -> None:
        from infra.scripts.harbor_openbao_oauth import rotate_shared_codex
        import time

        renew_calls: list[str] = []
        base_client = self.client

        @final
        class RenewTrackingClient:
            def login(self) -> OpenBaoLogin:
                return OpenBaoLogin("fixture-openbao-token", 1, True)

            def read_auth_store(self, token: str) -> tuple[bytes, int]:
                return base_client.read_auth_store(token)

            def write_auth_store(self, token: str, expected_version: int, raw: bytes, /) -> int:
                return base_client.write_auth_store(token, expected_version, raw)

            def write_pending_refresh(self, token: str, expected_version: int, raw: bytes, /) -> int:
                return base_client.write_pending_refresh(token, expected_version, raw)

            def renew(self, token: str) -> OpenBaoLogin:
                renew_calls.append(token)
                return OpenBaoLogin(token, 1, True)

            def revoke(self, token: str) -> None:
                base_client.revoke(token)

        def slow_native(request: dict[str, object]) -> dict[str, object]:
            time.sleep(0.65)
            return {"access_token": "new-a", "refresh_token": "new-r"}

        result = await rotate_shared_codex(RenewTrackingClient(), self.lock(), self.request(), native_operation=slow_native)
        self.assertEqual(result["access_token"], "new-a")
        self.assertGreaterEqual(len(renew_calls), 1)


    async def test_rotate_shared_codex_reauthenticates_instead_of_losing_rotated_token_on_renew_failure(self) -> None:
        from infra.scripts.harbor_openbao_oauth import rotate_shared_codex
        import time

        logins: list[str] = []
        writes: list[tuple[str, int]] = []
        base_client = self.client

        @final
        class FailingRenewClient:
            def login(self) -> OpenBaoLogin:
                tok = f"token-{len(logins) + 1}"
                logins.append(tok)
                return OpenBaoLogin(tok, 1, True)

            def read_auth_store(self, token: str) -> tuple[bytes, int]:
                return base_client.read_auth_store("fixture-openbao-token")

            def write_auth_store(self, token: str, expected_version: int, raw: bytes, /) -> int:
                writes.append((token, expected_version))
                return base_client.write_auth_store("fixture-openbao-token", expected_version, raw)

            def write_pending_refresh(self, token: str, expected_version: int, raw: bytes, /) -> int:
                return base_client.write_pending_refresh("fixture-openbao-token", expected_version, raw)

            def renew(self, token: str) -> OpenBaoLogin:
                raise OpenBaoError("OpenBao request failed with HTTP 403")

            def revoke(self, token: str) -> None:
                base_client.revoke("fixture-openbao-token")

        def slow_native(request: dict[str, object]) -> dict[str, object]:
            time.sleep(0.65)
            return {"access_token": "rotated-access", "refresh_token": "rotated-refresh"}

        result = await rotate_shared_codex(FailingRenewClient(), self.lock(), self.request(), native_operation=slow_native)
        self.assertEqual(result["refresh_token"], "rotated-refresh")
        self.assertEqual(logins, ["token-1", "token-2"])
        self.assertEqual([tok for tok, _ in writes], ["token-2"])

if __name__ == "__main__":
    unittest.main()
