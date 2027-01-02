"""OpenBao KVv2 access for the trusted Harbor Hermes Runner only."""
from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import dataclass, field
from http.client import HTTPResponse
from importlib import import_module
import json
import re
import stat
from pathlib import Path
from types import TracebackType
from typing import Protocol, cast, runtime_checkable
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener
from urllib.parse import urlsplit


class _RejectRedirects(HTTPRedirectHandler):
    def redirect_request(self, req: object, fp: object, code: int, msg: str,
                         headers: object, newurl: str) -> None:
        return None


class OpenBaoError(RuntimeError):
    """A fixed, secret-free OpenBao operation failure."""


@dataclass(frozen=True)
class OpenBaoLogin:
    token: str = field(repr=False)
    lease_duration: int = 0
    renewable: bool = False

    def __repr__(self) -> str:
        return f"OpenBaoLogin(lease_duration={self.lease_duration}, renewable={self.renewable})"


def _object(value: object) -> dict[str, object] | None:
    if not isinstance(value, dict):
        return None
    mapping = cast(dict[object, object], value)
    if not all(isinstance(key, str) for key in mapping):
        return None
    return cast(dict[str, object], mapping)


def _child(value: object, key: str) -> object:
    mapping = _object(value)
    return mapping.get(key) if mapping is not None else None


def _require_object(value: object) -> dict[str, object]:
    result = _object(value)
    if result is None:
        raise ValueError("Malformed OAuth object")
    return result


def _decode(raw: bytes | str) -> dict[str, object]:
    return _require_object(cast(object, json.loads(raw)))


def _valid_pair(row: object) -> bool:
    for key in ("access_token", "refresh_token"):
        value = _child(row, key)
        if not isinstance(value, str) or not value.strip():
            return False
    return True


def _text(row: dict[str, object], key: str) -> str:
    value = row.get(key)
    if not isinstance(value, str) or not value.strip():
        raise OpenBaoError("Invalid OAuth credential field")
    return value


def validate_auth_store(raw: bytes | str) -> None:
    """Accept only the two pinned Hermes openai-codex OAuth store layouts."""
    try:
        value = _decode(raw)
        legacy = _child(value.get("providers"), "openai-codex")
        rows = _child(value.get("credential_pool"), "openai-codex")
        entries = cast(list[object], rows) if isinstance(rows, list) else []
        current = entries[0] if entries else None
        legacy_valid = _child(legacy, "auth_mode") == "chatgpt" and _valid_pair(_child(legacy, "tokens"))
        current_valid = _child(current, "auth_type") == "oauth" and _valid_pair(current)
        if not (legacy_valid or current_valid):
            raise ValueError
    except (ValueError, TypeError, UnicodeError):
        raise ValueError("Hermes OAuth store is malformed") from None


class OpenBaoClient:
    """Minimal KVv2 client; never includes request/response secrets in exceptions."""

    def __init__(self, address: str, role: str, service_account_jwt_path: str | Path, *, timeout_seconds: float = 10.0, kv_path: str = "ace/local/harbor-hermes-oauth") -> None:
        normalized = address.rstrip("/")
        origin = urlsplit(normalized)
        if (origin.hostname not in {"127.0.0.1", "localhost"}
                or origin.username is not None or origin.password is not None):
            raise ValueError("OpenBao address must use the trusted host loopback without URL credentials")
        if not re.fullmatch(r"https?://[^/?#\s]+", normalized):
            raise ValueError("OpenBao address must be an explicit HTTP(S) origin")
        if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,62}", role):
            raise ValueError("OpenBao Kubernetes role name is invalid")
        if not re.fullmatch(r"[a-z0-9][a-z0-9/-]{0,199}", kv_path):
            raise ValueError("OpenBao KV path is invalid")
        if timeout_seconds <= 0 or timeout_seconds > 60:
            raise ValueError("OpenBao timeout is outside the allowed bound")
        self.address: str = normalized
        self.role: str = role
        self.service_account_jwt_path: Path = Path(service_account_jwt_path)
        self.timeout_seconds: float = timeout_seconds
        self.kv_path: str = kv_path

    def _request(self, method: str, path: str, *, payload: dict[str, object] | None = None, token: str | None = None) -> dict[str, object]:
        body = json.dumps(payload, separators=(",", ":")).encode("utf-8") if payload is not None else None
        headers = {"Accept": "application/json"}
        if body is not None:
            headers["Content-Type"] = "application/json"
        if token is not None:
            headers["X-Vault-Token"] = token
        request = Request(self.address + "/v1/" + path.lstrip("/"), data=body, headers=headers, method=method)
        try:
            opened = cast(object, build_opener(ProxyHandler({}), _RejectRedirects()).open(request, timeout=self.timeout_seconds))
            if not isinstance(opened, HTTPResponse):
                raise OpenBaoError("OpenBao returned an invalid HTTP response")
            with opened as response:
                # The documented revoke-self success may have no body (HTTP 204).
                if path == "auth/token/revoke-self" and response.status == 204:
                    return {}
                decoded = _object(cast(object, json.loads(response.read())))
        except HTTPError as exc:
            code = exc.code
            exc.close()
            raise OpenBaoError(f"OpenBao request failed with HTTP {code}") from None
        except (URLError, TimeoutError, OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise OpenBaoError(f"OpenBao request failed ({type(exc).__name__})") from None
        if decoded is None:
            raise OpenBaoError("OpenBao returned a malformed response")
        return decoded

    def login(self) -> OpenBaoLogin:
        path = self.service_account_jwt_path
        try:
            info = path.stat()
            if not stat.S_ISREG(info.st_mode) or info.st_size < 32 or info.st_size > 65536:
                raise ValueError
            jwt = path.read_text(encoding="utf-8").strip()
        except (OSError, ValueError, UnicodeError):
            raise OpenBaoError("Trusted Runner Kubernetes identity is unavailable") from None
        if not re.fullmatch(r"[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+", jwt):
            raise OpenBaoError("Trusted Runner Kubernetes identity is malformed")
        result = self._request("POST", "auth/kubernetes/login", payload={"role": self.role, "jwt": jwt})
        auth = result.get("auth")
        token = _child(auth, "client_token")
        lease = _child(auth, "lease_duration")
        renewable = (_object(auth) or {}).get("renewable", False)
        if not isinstance(token, str) or not token or type(lease) is not int or lease <= 0 or not isinstance(renewable, bool):
            raise OpenBaoError("OpenBao Kubernetes login returned an invalid lease")
        return OpenBaoLogin(token=token, lease_duration=lease, renewable=renewable)

    def read_auth_store(self, token: str) -> tuple[bytes, int]:
        response = self._request("GET", f"kv/data/{self.kv_path}", token=token)
        data = response.get("data")
        data = _child(data, "data")
        metadata = response.get("data")
        metadata = _child(metadata, "metadata")
        raw = _child(data, "auth_json")
        version = _child(metadata, "version")
        if not isinstance(raw, str) or type(version) is not int or version < 1:
            raise OpenBaoError("OpenBao Hermes OAuth record is incomplete")
        try:
            encoded = raw.encode("utf-8")
            validate_auth_store(encoded)
        except (UnicodeError, ValueError):
            raise OpenBaoError("OpenBao Hermes OAuth record is malformed") from None
        return encoded, version

    def _cas_auth_record(self, token: str, expected_version: int, raw: bytes) -> int:
        if type(expected_version) is not int or expected_version < 1:
            raise ValueError("OpenBao CAS version must be positive")
        response = self._request("POST", f"kv/data/{self.kv_path}", token=token,
            payload={"data": {"auth_json": raw.decode("utf-8")}, "options": {"cas": expected_version}})
        data = response.get("data")
        version = _child(data, "version")
        if type(version) is not int or version != expected_version + 1:
            raise OpenBaoError("OpenBao did not confirm the OAuth CAS update")
        return version

    def write_auth_store(self, token: str, expected_version: int, raw: bytes) -> int:
        validate_auth_store(raw)
        return self._cas_auth_record(token, expected_version, raw)

    def write_pending_refresh(self, token: str, expected_version: int, raw: bytes) -> int:
        # Fence an uncertain rotation durably BEFORE the native POST. The
        # previous grant remains encrypted in this same KV record for operator
        # recovery, but is no longer an active native auth store. Even a legacy
        # serial Runner rejects this shape instead of replaying a spent token.
        row = single_codex_row(raw)
        if row is None:
            raise OpenBaoError("Shared OAuth refresh requires one bound credential")
        pending = _encode({"ace_harbor_pending_refresh": {
            "id": row["id"], "previous_version": expected_version,
            "previous_auth_json": raw.decode("utf-8")}})
        return self._cas_auth_record(token, expected_version, pending)

    def renew(self, token: str) -> OpenBaoLogin:
        response = self._request("POST", "auth/token/renew-self", token=token, payload={})
        auth = response.get("auth")
        lease = _child(auth, "lease_duration")
        renewable = (_object(auth) or {}).get("renewable", False)
        if type(lease) is not int or lease <= 0 or not isinstance(renewable, bool):
            raise OpenBaoError("OpenBao token renewal returned an invalid lease")
        return OpenBaoLogin(token=token, lease_duration=lease, renewable=renewable)

    def revoke(self, token: str) -> None:
        self._request("POST", "auth/token/revoke-self", token=token, payload={})

# Only the trusted single-subscription Runner shares a pool row. Multi-account
# stores retain the original serialized path until per-row routing is qualified.
def single_codex_row(raw: bytes) -> dict[str, object] | None:
    validate_auth_store(raw)
    store = _decode(raw)
    rows = _child(store.get("credential_pool"), "openai-codex")
    entries = cast(list[object], rows) if isinstance(rows, list) else []
    if len(entries) != 1:
        return None
    row = _object(entries[0])
    providers = store.get("providers")
    if row is None or (providers is not None and _object(providers) is None):
        return None
    identity = row.get("id")
    if (row.get("auth_type") != "oauth"
            or not isinstance(identity, str)
            or not re.fullmatch(r"[a-zA-Z0-9_-]{1,128}", identity)
            or not _valid_pair(row)
            or _child(providers, "openai-codex")):
        return None
    return row


def _pair(row: dict[str, object]) -> tuple[str, str]:
    return _text(row, "access_token"), _text(row, "refresh_token")


def _encode(store: dict[str, object]) -> bytes:
    return (json.dumps(store, separators=(",", ":"), sort_keys=True) + chr(10)).encode("utf-8")


# Execute the actual pinned Hermes native implementation, not a second OAuth
# client. The private pipe carries credentials; argv, env, and logs do not.
_NATIVE_AUTH_OPERATION = """
import json, sys
from hermes_cli.auth import refresh_codex_oauth_pure, _merge_pool_row_generation
from agent.credential_pool import _codex_principal_identity
from hermes_cli.auth_constants import AuthError
request = json.load(sys.stdin)
try:
    if request["operation"] == "refresh":
        row, observed = request["row"], request["observed"]
        if (row["access_token"], row["refresh_token"]) != (observed["access_token"], observed["refresh_token"]):
            principal = _codex_principal_identity(row["access_token"])
            if principal is None or principal != _codex_principal_identity(observed["access_token"]):
                raise AuthError("Shared credential principal changed", provider="openai-codex", code="harbor_principal_changed", retryable=False)
            result = {k: row[k] for k in ("access_token", "refresh_token", "last_refresh") if k in row}
        else:
            result = refresh_codex_oauth_pure(row["access_token"], row["refresh_token"],
                                             timeout_seconds=observed["timeout_seconds"])
    else:
        row, local = request["row"], request["local"]
        result = _merge_pool_row_generation(local, row, "openai-codex",
                    base_pair=(local["access_token"], local["refresh_token"]))
    print(json.dumps(result, separators=(",", ":")))
except AuthError as error:
    print(json.dumps({"error": True, "code": error.code, "relogin_required": error.relogin_required,
                      "retry_after": error.retry_after, "retryable": error.retryable}))
"""


def native_auth_operation(request: dict[str, object]) -> dict[str, object]:
    import os
    import subprocess
    env = dict(os.environ)
    env.pop("ACE_HARBOR_SHARED_OAUTH_ID", None)
    hermes_python = env.get("ACE_HERMES_PYTHON") or "/opt/hermes/bin/python"
    try:
        process = subprocess.run(
            [hermes_python, "-I", "-c", _NATIVE_AUTH_OPERATION],
            input=json.dumps(request), text=True, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, env=env, timeout=75, check=False)
        result = _object(cast(object, json.loads(process.stdout)))
        if process.returncode or result is None:
            raise ValueError
        return result
    except (OSError, ValueError, subprocess.SubprocessError):
        raise OpenBaoError("Native Hermes OAuth operation failed") from None


class OAuthClientPort(Protocol):
    def login(self) -> OpenBaoLogin: ...
    def read_auth_store(self, token: str) -> tuple[bytes, int]: ...
    def write_auth_store(self, token: str, expected_version: int, raw: bytes, /) -> int: ...
    def renew(self, token: str) -> OpenBaoLogin: ...
    def revoke(self, token: str) -> None: ...


class RefreshClient(OAuthClientPort, Protocol):
    def write_pending_refresh(self, token: str, expected_version: int, raw: bytes, /) -> int: ...


@runtime_checkable
class RefreshLease(Protocol):
    @property
    def lost(self) -> asyncio.Event: ...
    async def acquire(self) -> None: ...
    async def start_heartbeat(self) -> None: ...
    def assert_held(self) -> None: ...
    async def release(self) -> None: ...
    async def close(self) -> None: ...
    async def __aenter__(self) -> object: ...
    async def __aexit__(self, exc_type: type[BaseException] | None,
                        exc: BaseException | None, traceback: TracebackType | None, /) -> bool | None: ...


async def rotate_shared_codex(client: RefreshClient, lease: RefreshLease, request: object, *,
                              native_operation: Callable[[dict[str, object]], dict[str, object]] = native_auth_operation) -> dict[str, object]:
    """Short read/refresh/CAS transaction, with stale-observer adoption.

    Refresh is serialized with the existing serial Runner and all other
    refreshers. Never return a rotated pair until the authoritative CAS
    commits. Never retry a token POST after an uncertain rotation.
    """
    observed = _object(request)
    if observed is None or set(observed) != {"id", "access_token", "refresh_token", "timeout_seconds"}:
        raise OpenBaoError("Invalid shared Codex refresh request")
    for key in ("id", "access_token", "refresh_token"):
        value = observed.get(key)
        if not isinstance(value, str) or not value or len(value) > 65536:
            raise OpenBaoError("Invalid shared Codex refresh request")
    timeout = observed.get("timeout_seconds")
    if not isinstance(timeout, (int, float)) or type(timeout) not in (int, float) or not 0 < timeout <= 60:
        raise OpenBaoError("Invalid shared Codex refresh request")
    token = ""
    stop_renew = asyncio.Event()
    renew_task: asyncio.Task[None] | None = None
    renew_error: list[BaseException] = []

    async def renew_loop(initial_duration: int) -> None:
        duration = initial_duration
        while not stop_renew.is_set():
            delay = max(0.05, duration / 2.0)
            try:
                await asyncio.wait_for(stop_renew.wait(), timeout=delay)
                return
            except TimeoutError:
                pass
            try:
                renewed = await asyncio.to_thread(client.renew, token)
                if not renewed.renewable:
                    raise OpenBaoError("OpenBao refresh token renewal was rejected")
                duration = renewed.lease_duration
            except asyncio.CancelledError:
                raise
            except BaseException as exc:
                renew_error.append(exc)
                return

    try:
        async with lease:
            login = await asyncio.to_thread(client.login)
            token = login.token
            if login.renewable:
                renew_task = asyncio.create_task(renew_loop(login.lease_duration))
            try:
                raw, version = await asyncio.to_thread(client.read_auth_store, token)
                row = single_codex_row(raw)
                if row is None or row["id"] != observed["id"]:
                    raise OpenBaoError("Shared Codex credential identity changed")
                lease.assert_held()
                rotating = _pair(row) == _pair(observed)
                if rotating:
                    version = await asyncio.to_thread(client.write_pending_refresh, token, version, raw)
                    lease.assert_held()
                async def commit_store(payload: bytes) -> None:
                    nonlocal token
                    lease.assert_held()
                    if not renew_error:
                        try:
                            await asyncio.to_thread(client.write_auth_store, token, version, payload)
                            return
                        except OpenBaoError as exc:
                            if "HTTP 403" not in str(exc):
                                raise
                    # Background renewal failed or the OpenBao token expired during a slow OAuth POST.
                    # Never discard a rotated single-use refresh token while the Lease is still held.
                    stale_token = token
                    token = ""
                    if stale_token:
                        try:
                            await asyncio.to_thread(client.revoke, stale_token)
                        except Exception:
                            pass
                    fresh = await asyncio.to_thread(client.login)
                    token = fresh.token
                    lease.assert_held()
                    await asyncio.to_thread(client.write_auth_store, token, version, payload)

                result = await asyncio.to_thread(native_operation, {"operation": "refresh", "row": row, "observed": observed})
                error = result.get("error", False)
                if type(error) is not bool:
                    raise OpenBaoError("Native refresh returned invalid error state")
                if error:
                    # The native 429 classification explicitly guarantees no
                    # rotation. Other failures can be ambiguous: retain the
                    # durable fence, never replay the old refresh token.
                    if rotating and result.get("code") == "codex_rate_limited":
                        await commit_store(raw)
                    return result
                if not _valid_pair(result):
                    raise OpenBaoError("Native refresh returned invalid credentials")
                lease.assert_held()
                if rotating:
                    store = _decode(raw)
                    updated = dict(row)
                    updated.update({k: result[k] for k in ("access_token", "refresh_token", "last_refresh") if k in result})
                    for k in ("last_status", "last_status_at", "last_error_code", "last_error_reason",
                              "last_error_message", "last_error_reset_at", "failure_reason", "status_cleared_at"):
                        updated.pop(k, None)
                    _require_object(store.get("credential_pool"))["openai-codex"] = [updated]
                    await commit_store(_encode(store))
                    lease.assert_held()
                elif _pair(result) != _pair(row):
                    raise OpenBaoError("Native refresh unexpectedly rotated a stale observer")
                return result
            finally:
                stop_renew.set()
                if renew_task is not None:
                    renew_task.cancel()
                    try:
                        await renew_task
                    except asyncio.CancelledError:
                        pass
    finally:
        try:
            if token:
                await asyncio.to_thread(client.revoke, token)
        finally:
            await lease.close()


@dataclass
class OpenBaoOAuthStoreSession:
    """Hold one cluster-wide refresh Lease and stage Hermes OAuth in memory only."""

    client: OAuthClientPort
    lease: RefreshLease
    auth_path: Path
    token: str = field(default="", repr=False)
    initial_auth: bytes = field(default=b"", repr=False)
    version: int = 0
    lease_duration: int = 0
    _stop: asyncio.Event | None = field(default=None, repr=False)
    _renewal_task: asyncio.Task[None] | None = field(default=None, repr=False)
    _renewal_error: BaseException | None = field(default=None, repr=False)
    _entered: bool = False
    _authoritative_auth: bytes = field(default=b"", repr=False)
    _parallel_identity: str | None = None

    async def __aenter__(self) -> "OpenBaoOAuthStoreSession":
        import asyncio
        import os
        import uuid

        await self.lease.acquire()
        try:
            await self.lease.start_heartbeat()
            login = await asyncio.to_thread(self.client.login)
            if not login.renewable:
                raise OpenBaoError("OpenBao Runner token is not renewable")
            self.token = login.token
            self.lease_duration = login.lease_duration
            self.initial_auth, self.version = await asyncio.to_thread(self.client.read_auth_store, self.token)
            validate_auth_store(self.initial_auth)
            self._authoritative_auth = self.initial_auth
            parent = self.auth_path.parent
            parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            info = parent.lstat()
            if not stat.S_ISDIR(info.st_mode):
                raise OpenBaoError("Hermes memory profile is not a private directory")
            os.chmod(parent, 0o700)
            temporary = parent / (".auth-" + uuid.uuid4().hex + ".tmp")
            no_follow = cast(object, getattr(os, "O_NOFOLLOW", 0))
            if type(no_follow) is not int:
                raise OpenBaoError("Invalid private profile open flags")
            flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | no_follow
            descriptor = os.open(temporary, flags, 0o600)
            try:
                with os.fdopen(descriptor, "wb") as stream:
                    _ = stream.write(self.initial_auth)
                    stream.flush()
                    os.fsync(stream.fileno())
                os.replace(temporary, self.auth_path)
                os.chmod(self.auth_path, 0o600)
            except BaseException:
                temporary.unlink(missing_ok=True)
                raise
            self._stop = asyncio.Event()
            self._renewal_task = asyncio.create_task(self._renew_token())
            self._entered = True
            return self
        except BaseException:
            await self._cleanup(release=True, writeback=False)
            raise

    async def enable_parallel(self) -> str | None:
        """Commit the native staged pool once, then release the refresh Lease.

        The exact reviewed native refresh seam is enabled by the trusted
        launcher only after this returns. Legacy multi-row sessions stay serial.
        """
        import asyncio
        self.assert_healthy()
        current = self.auth_path.read_bytes()
        row = single_codex_row(current)
        if row is None:
            return None
        if current != self._authoritative_auth:
            self.version = await asyncio.to_thread(
                self.client.write_auth_store, self.token, self.version, current)
        self.initial_auth = current
        await self.lease.release()
        self._parallel_identity = _text(row, "id")
        return self._parallel_identity

    async def _write_parallel_status(self) -> None:
        """Merge native cooldown metadata, never write back a stale grant."""
        import asyncio
        current = self.auth_path.read_bytes()
        local = single_codex_row(current)
        initial = single_codex_row(self.initial_auth)
        if local is None or initial is None or local["id"] != self._parallel_identity:
            raise OpenBaoError("Shared Codex local credential identity changed")
        fields = ("last_status", "last_status_at", "last_error_code", "last_error_reason",
                  "last_error_message", "last_error_reset_at", "status_cleared_at",
                  "failure_reason", "model_cooldowns")
        if all(local.get(k) == initial.get(k) for k in fields):
            return
        async with self.lease:
            raw, version = await asyncio.to_thread(self.client.read_auth_store, self.token)
            disk = single_codex_row(raw)
            if disk is None or disk["id"] != self._parallel_identity:
                raise OpenBaoError("Shared Codex authoritative credential identity changed")
            merged = await asyncio.to_thread(native_auth_operation,
                {"operation": "merge", "row": disk, "local": local})
            if merged.get("error") or _pair(merged) != _pair(disk):
                raise OpenBaoError("Native cooldown merge attempted to change credential generation")
            updated = dict(disk)
            for k in fields:
                if k in merged:
                    updated[k] = merged[k]
                else:
                    updated.pop(k, None)
            if updated != disk:
                store = _decode(raw)
                _require_object(store.get("credential_pool"))["openai-codex"] = [updated]
                self.lease.assert_held()
                await asyncio.to_thread(self.client.write_auth_store, self.token, version, _encode(store))

    async def _renew_token(self) -> None:
        import asyncio
        stop = self._stop
        if stop is None:
            raise OpenBaoError("OAuth renewal stop signal is unavailable")
        while not stop.is_set():
            delay = max(1.0, self.lease_duration / 2)
            try:
                await asyncio.wait_for(stop.wait(), timeout=delay)
                return
            except TimeoutError:
                pass
            try:
                renewed = await asyncio.to_thread(self.client.renew, self.token)
                if not renewed.renewable:
                    raise OpenBaoError("OpenBao Runner token renewal was rejected")
                self.lease_duration = renewed.lease_duration
            except asyncio.CancelledError:
                raise
            except BaseException as error:
                self._renewal_error = error
                self.lease.lost.set()
                return

    def assert_healthy(self) -> None:
        if not self._entered:
            raise OpenBaoError("OpenBao Hermes OAuth transaction is not active")
        if self._renewal_error is not None:
            raise OpenBaoError("OpenBao Runner token renewal failed") from None
        try:
            if self._parallel_identity is None:
                self.lease.assert_held()
            elif self.lease.lost.is_set():
                raise RuntimeError("Parallel session lost its credential transaction")
        except Exception:
            raise OpenBaoError("Harbor OAuth refresh Lease was lost") from None

    async def _cleanup(self, *, release: bool, writeback: bool) -> None:
        import asyncio

        errors: list[BaseException] = []
        if writeback and self.token:
            import os

            try:
                self.assert_healthy()
                no_follow = cast(object, getattr(os, "O_NOFOLLOW", 0))
                if type(no_follow) is not int:
                    raise OpenBaoError("Invalid private profile open flags")
                current: bytes | None = None
                try:
                    descriptor = os.open(self.auth_path, os.O_RDONLY | no_follow)
                except OSError:
                    current = None
                else:
                    with os.fdopen(descriptor, "rb") as stream:
                        if stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                            current = stream.read()
                if current is not None:
                    if self._parallel_identity is not None:
                        await self._write_parallel_status()
                    else:
                        validate_auth_store(current)
                        if current != self.initial_auth:
                            await asyncio.to_thread(self.client.write_auth_store, self.token, self.version, current)
            except BaseException as error:
                errors.append(error)
        if self._stop is not None:
            self._stop.set()
        if self._renewal_task is not None:
            self._renewal_task.cancel()
            try:
                await self._renewal_task
            except asyncio.CancelledError:
                pass
            except BaseException as error:
                errors.append(error)
            self._renewal_task = None
        if self.token:
            try:
                await asyncio.to_thread(self.client.revoke, self.token)
            except BaseException as error:
                errors.append(error)
            self.token = ""
        try:
            info = self.auth_path.lstat()
            if stat.S_ISREG(info.st_mode):
                self.auth_path.unlink()
        except FileNotFoundError:
            pass
        except BaseException as error:
            errors.append(error)
        if release:
            try:
                await self.lease.release()
            except BaseException as error:
                errors.append(error)
        try:
            await self.lease.close()
        except BaseException as error:
            errors.append(error)
        self._entered = False
        if errors:
            raise OpenBaoError("OpenBao Hermes OAuth transaction cleanup failed") from None

    async def __aexit__(self, exc_type: type[BaseException] | None,
                        exc: BaseException | None, traceback: TracebackType | None) -> bool:
        await self._cleanup(release=True, writeback=True)
        return False


def _sdk_method(owner: object, name: str) -> Callable[..., object]:
    method = cast(object, getattr(owner, name, None))
    if not callable(method):
        raise OpenBaoError("Pinned Kubernetes SDK operation unavailable")
    return method


async def _refresh_main(request: dict[str, object]) -> dict[str, object]:
    import os
    import sys
    # -I excludes PYTHONPATH; import only the immutable Runner source.
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    kube_client = import_module("kubernetes.client")
    kube_config = import_module("kubernetes.config")
    lease_module = import_module("scripts.harbor_oauth_lease")
    if request.get("id") != os.environ.get("ACE_HARBOR_SHARED_OAUTH_ID"):
        raise OpenBaoError("Shared refresh is not bound to the active Runner")
    configuration = _sdk_method(kube_client, "Configuration")()
    if os.environ.get("KUBERNETES_SERVICE_HOST") and os.environ.get("KUBERNETES_SERVICE_PORT"):
        _sdk_method(kube_config, "load_incluster_config")(client_configuration=configuration)
    else:
        kubeconfig = os.environ.get("KUBECONFIG")
        if kubeconfig:
            _sdk_method(kube_config, "load_kube_config")(
                config_file=kubeconfig, client_configuration=configuration
            )
        else:
            _sdk_method(kube_config, "load_kube_config")(client_configuration=configuration)
    api_client = _sdk_method(kube_client, "ApiClient")(configuration=configuration)
    api = _sdk_method(kube_client, "CoordinationV1Api")(api_client=api_client)
    lock = _sdk_method(lease_module, "KubernetesLeaseLock")(api, os.environ["ACE_HARBOR_TRUSTED_NAMESPACE"],
                              lease_seconds=120, acquire_timeout_seconds=60)
    if not isinstance(lock, RefreshLease):
        raise OpenBaoError("Pinned Kubernetes refresh Lease interface unavailable")
    client = OpenBaoClient(os.environ["ACE_HARBOR_OPENBAO_ADDR"],
                           os.environ["ACE_HARBOR_OPENBAO_ROLE"],
                           os.environ.get("ACE_HARBOR_SERVICE_ACCOUNT_JWT",
                                          "/var/run/secrets/kubernetes.io/serviceaccount/token"),
                           kv_path=os.environ.get("ACE_HARBOR_OPENBAO_KV_PATH", "ace/local/harbor-hermes-oauth"))
    return await rotate_shared_codex(client, lock, request)


if __name__ == "__main__":
    import asyncio
    import sys
    try:
        if sys.argv[1:] != ["refresh"]:
            raise OpenBaoError("Invalid shared OAuth operation")
        request = _decode(sys.stdin.read(196608))
        result = asyncio.run(_refresh_main(request))
        print(json.dumps(result, separators=(",", ":")))
    except BaseException:
        # Never include exceptions, provider responses or request data.
        print('{"error":true,"code":"harbor_refresh_failed","retryable":false}')
