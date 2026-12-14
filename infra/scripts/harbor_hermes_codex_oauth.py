"""Run pinned Hermes in the trusted Harbor Runner with OpenBao OAuth.

The Harbor task pod receives only its workspace; the Runner reads the Hermes
OAuth chain from OpenBao into a private memory-backed profile and keeps the
native Bifr?st Responses route. Terminal and native CodeGraph operations
cross into the UID-verified task pod through the bounded Kubernetes exec proxy.
This code does not make production acceptance claims; live provider, CodeGraph and
Harbor task behavior must be established by the corresponding exact-head E2E.
"""

from __future__ import annotations

import asyncio
import base64
import copy
from importlib import import_module
import json
import hashlib
import os
import re
import shlex
import subprocess
import shutil
import stat
import tempfile
import time
import textwrap
import uuid
from collections.abc import Awaitable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Protocol, TypedDict, cast, final, override, runtime_checkable

from pydantic import Field, field_validator

from harbor.agents.installed.hermes import Hermes, HermesOptions
from harbor.environments.base import BaseEnvironment, ExecResult
from harbor.models.agent.context import AgentContext
from integrations.hermes.harbor_task_terminal.transport import HarborTaskExecBroker
from scripts.harbor_oauth_lease import KubernetesLeaseLock
from scripts.harbor_native_usage import validate_native_usage
from scripts.harbor_openbao_oauth import OpenBaoClient, OpenBaoOAuthStoreSession, single_codex_row


NATIVE_CODEX_ENDPOINT = "https://chatgpt.com/backend-api/codex"

def _yaml_call(name: str, *args: object, **kwargs: object) -> object:
    method = cast(object, getattr(import_module("yaml"), name, None))
    if not callable(method):
        raise RuntimeError(f"Pinned PyYAML method is unavailable: {name}")
    return method(*args, **kwargs)


def _config_object(value: object, label: str) -> dict[str, object]:
    if not isinstance(value, dict):
        raise ValueError(f"{label} must be a mapping")
    mapping = cast(dict[object, object], value)
    if not all(isinstance(key, str) for key in mapping):
        raise ValueError(f"{label} must have string keys")
    return cast(dict[str, object], mapping)


def _pinned_codegraph_instructions(policy: Mapping[str, object], profile_root: Path) -> str:
    # MCP initialize instructions from the reviewed, digest-pinned upstream release.
    # Never promote mutable task-pod content to trusted system instructions.
    pin = _config_object(policy["codegraph"], "Pinned CodeGraph release")
    raw = (profile_root / "codegraph-instructions.md").read_bytes()
    if hashlib.sha256(raw).hexdigest() != pin.get("instructionsSha256"):
        raise ValueError("Pinned CodeGraph instructions digest mismatch")
    return raw.decode("utf-8")


def _config_section(config: dict[str, object], name: str) -> dict[str, object]:
    return _config_object(config.setdefault(name, {}), f"Hermes {name} configuration")


def _config_names(value: object, label: str) -> list[str]:
    if not isinstance(value, list):
        raise ValueError(f"{label} must be a list of strings")
    result: list[str] = []
    for item in cast(list[object], value):
        if not isinstance(item, str):
            raise ValueError(f"{label} must be a list of strings")
        result.append(item)
    return result


def _read_runtime_object(path: Path) -> dict[str, object]:
    return _config_object(cast(object, json.loads(path.read_text(encoding="utf-8"))),
                          "Runner runtime receipt")


def _runtime_hashes(value: object) -> dict[str, str]:
    result: dict[str, str] = {}
    for name, digest in _config_object(value, "Runner file hashes").items():
        path = Path(name)
        if (not name or name == "." or path.is_absolute() or ".." in path.parts
                or path.as_posix() != name or not isinstance(digest, str)
                or re.fullmatch(r"[a-f0-9]{64}", digest) is None):
            raise ValueError("Invalid Runner file hash")
        result[name] = digest
    if not result:
        raise ValueError("Empty Runner file hash receipt")
    return result


def _matches_runtime_hashes(root: Path, hashes: Mapping[str, str]) -> bool:
    for name, digest in hashes.items():
        path = root / name
        if (not path.is_file() or path.resolve(strict=True) != path
                or hashlib.sha256(path.read_bytes()).hexdigest() != digest):
            return False
    return True


def _verify_runtime_payload(ace_root: Path, hermes_root: Path) -> None:
    manifest_path = ace_root / "runtime-manifest.json"
    try:
        manifest = _read_runtime_object(manifest_path)
        pin = _read_runtime_object(ace_root / "hermes/native-runtime.json")
        valid = (type(manifest["schemaVersion"]) is int and manifest["schemaVersion"] == 3
                 and pin["hermesRevision"] == "9527545eb284651cfa73297a1893a90a905c0d7c"
                 and pin["hermesTree"] == "7ed95bd203e9610e4d58ae1654364fb09ff0196e"
                 and manifest["hermesRevision"] == pin["hermesRevision"]
                 and not manifest_path.is_symlink())
        files = _runtime_hashes(manifest["files"])
        actual = {str(f.relative_to(ace_root)) for f in ace_root.rglob("*")
                  if f.is_file() and f != manifest_path and "__pycache__" not in f.parts}
        valid = (valid and set(files) == actual
                 and _matches_runtime_hashes(ace_root, files)
                 and _matches_runtime_hashes(hermes_root, _runtime_hashes(pin["sourceSha256"])))
    except (OSError, ValueError, TypeError, KeyError, RuntimeError):
        valid = False
    if not valid:
        raise RuntimeError("Harbor Runner runtime manifest does not match its pinned payload")


def _runtime_version_matches(raw: object, version: str) -> bool:
    try:
        info = _config_object(raw, "Hermes version receipt")
    except ValueError:
        return False
    if info.get("dirty") is not False:
        return False
    requested = version.removeprefix("v")
    commit = info.get("commit")
    if not isinstance(commit, str) or not re.fullmatch(r"[a-f0-9]{40}", commit):
        return False
    if re.fullmatch(r"[a-f0-9]{40}", requested):
        return commit == requested
    if requested == "0.22.3":
        return commit == "5b147ab036d6d19131bff8d20701b5001eab844a"
    if requested == "0.22.4":
        return commit == "9527545eb284651cfa73297a1893a90a905c0d7c"
    distance = info.get("distance")
    return info.get("base_version") == requested and type(distance) is int and distance == 0


@runtime_checkable
class NativePodApi(Protocol):
    def read_namespaced_pod(self, *, name: str, namespace: str) -> object: ...


@runtime_checkable
class NativeTaskEnvironment(Protocol):
    # These are the existing pinned Harbor Kubernetes ownership seams.
    _compose_mode: bool
    _core_api: object

    @property
    def _api(self) -> object: ...
    async def _ensure_client(self) -> object: ...
    async def _acquire_client(self) -> object: ...
    async def _release_client(self) -> None: ...
    async def exec(self, *, command: str, cwd: str, timeout_sec: int) -> object: ...
    async def upload_file(self, source_path: Path, target_path: str) -> object: ...


@runtime_checkable
class NativeKubernetesClients(Protocol):
    def ApiClient(self, *, configuration: object) -> object: ...
    def CoordinationV1Api(self, *, api_client: object) -> object: ...


class TaskIdentity(TypedDict):
    api: object
    namespace: str
    pod: str
    uid: str


class TaskExecResult(TypedDict):
    stdout: str
    stderr: str
    return_code: int


def _native_task_environment(environment: object) -> NativeTaskEnvironment:
    if not isinstance(environment, NativeTaskEnvironment):
        raise RuntimeError("Trusted Hermes requires Harbor's Kubernetes task environment")
    return environment


def _native_task_attribute(environment: NativeTaskEnvironment, name: str) -> object:
    # Private pinned Harbor members are an intentional integration boundary.
    return cast(object, getattr(environment, name, None))


async def _native_task_lifecycle(environment: NativeTaskEnvironment, name: str) -> object:
    method = _native_task_attribute(environment, name)
    if not callable(method):
        raise RuntimeError("Pinned Harbor Kubernetes lifecycle operation is unavailable")
    pending = method()
    if not isinstance(pending, Awaitable):
        raise RuntimeError("Pinned Harbor Kubernetes lifecycle operation is not asynchronous")
    return await cast(Awaitable[object], pending)


def _pod_api(value: object) -> NativePodApi:
    if not isinstance(value, NativePodApi):
        raise RuntimeError("Harbor task Kubernetes API is unavailable")
    return value


def _pod_uid(pod: object) -> object:
    metadata = cast(object, getattr(pod, "metadata", None))
    return cast(object, getattr(metadata, "uid", None))


def _task_exec_result(result: object) -> TaskExecResult:
    code = cast(object, getattr(result, "return_code", None))
    stdout = cast(object, getattr(result, "stdout", None))
    stderr = cast(object, getattr(result, "stderr", None))
    if (type(code) is not int or (stdout is not None and not isinstance(stdout, str))
            or (stderr is not None and not isinstance(stderr, str))):
        raise RuntimeError("Harbor task returned an invalid execution result")
    return {"stdout": stdout or "", "stderr": stderr or "", "return_code": code}


@dataclass(frozen=True, slots=True)
class NativeTotals:
    root: str
    prompt: int
    completion: int
    cached: int

    def since(self, previous: "NativeTotals") -> "NativeTotals | None":
        if self.root != previous.root:
            return None
        prompt = self.prompt - previous.prompt
        completion = self.completion - previous.completion
        cached = self.cached - previous.cached
        if prompt < 0 or completion < 0 or cached < 0 or cached > prompt:
            return None
        return NativeTotals(self.root, prompt, completion, cached)


def _verified_native_totals(raw: bytes, report: object) -> NativeTotals | None:
    try:
        counts = validate_native_usage(raw, report)
        root = _config_object(report, "Native usage report")["rootSessionIdSha256"]
        if not isinstance(root, str):
            return None
        return NativeTotals(root, counts["input_tokens"] + counts["cache_read_tokens"] + counts["cache_write_tokens"],
                            counts["output_tokens"], counts["cache_read_tokens"])
    except (ValueError, TypeError, KeyError, RecursionError):
        return None


@runtime_checkable
class NativeFinalMetrics(Protocol):
    total_prompt_tokens: int | None
    total_completion_tokens: int | None
    total_cached_tokens: int | None


@runtime_checkable
class NativeTrajectory(Protocol):
    @property
    def final_metrics(self) -> object: ...
    def to_json_dict(self) -> object: ...


@runtime_checkable
class NativeAgentContext(Protocol):
    n_input_tokens: int | None
    n_output_tokens: int | None
    n_cache_tokens: int | None


class HermesCodexOAuthOptions(HermesOptions):
    reasoning_effort: str | None = Field(
        default="high",
        description="Reasoning effort forwarded to Hermes openai-codex.",
    )
    @field_validator("reasoning_effort")
    @classmethod
    def _validate_reasoning_effort(cls, value: str | None) -> str:
        if value is None or value not in ("low", "medium", "high", "xhigh"):
            raise ValueError("Unsupported Hermes reasoning effort")
        return value

    context_length: int | None = Field(default=None, gt=0)
    compression_threshold_tokens: int | None = Field(default=None, gt=0)
    tool_search_mode: Literal["off"] = "off"
    codegraph_enabled: bool = False
    ace_workspace_root: str = Field(default="/workspace/trpc")


@final
class HermesCodexOAuth(Hermes):
    capabilities = Hermes.capabilities.model_copy(update={"reasoning_effort": True})
    options_model = HermesCodexOAuthOptions
    logs_dir: Path
    _requested_version: str | None
    _version: str | None
    _version_was_pinned: bool
    _native_session_id: str | None
    _native_usage_scope: object
    _native_usage_before_run: NativeTotals | None
    _last_hermes_stderr: str
    _last_run_was_resume: bool

    def __init__(self, logs_dir: Path, prompt_template_path: Path | str | None = None,
                 version: str | None = None, extra_env: dict[str, str] | None = None,
                 **kwargs: object) -> None:
        super().__init__(logs_dir, prompt_template_path, version, extra_env, **kwargs)
        # Harbor setup may replace _version when skip_install is configured.
        # Retain the requested identity independently of detected metadata.
        self._requested_version = version
        self._native_usage_scope = None
        self._native_usage_before_run = None
        self._native_session_id = None
        self._last_hermes_stderr = ""
        if version is not None:
            self._version = version
            self._version_was_pinned = True

    def _runner_options(self) -> HermesCodexOAuthOptions:
        options = self.options
        if not isinstance(options, HermesCodexOAuthOptions):
            raise TypeError("Pinned Harbor options model is unavailable")
        return options

    def get_version_command(self) -> str | None:
        return 'export PATH="$HOME/.local/bin:$PATH"; hermes --version'

    def _runtime_environment(self, extra: Mapping[str, str] | None = None) -> dict[str, str]:
        env = os.environ.copy()
        for name in ("BAO_TOKEN", "VAULT_TOKEN", "ACE_HARBOR_OPENBAO_TOKEN",
                     "HERMES_AUTH_JSON_PATH", "OPENAI_API_KEY", "HERMES_CODEX_BASE_URL",
                     "ACE_HARBOR_SHARED_OAUTH_ID",
                     "ACE_HARBOR_ROUND_PROFILE_PATH", "HERMES_OBSERVE_REQUEST_COMPONENTS"):
            env.pop(name, None)
        env.update({
            "HERMES_HOME": "/run/ace/hermes",
            "PYTHONPATH": "/opt/ace",
            "PATH": "/opt/hermes/bin:/opt/harbor/bin:/usr/local/bin:/usr/bin:/bin",
        })
        if extra:
            env.update(extra)
        # Pin the native profile-scoped override, including credential rotation and
        # auxiliary calls. Never rewrite the shared OAuth row's legacy route.
        for name in tuple(env):
            if name.startswith(("ACE_AGENT_GATEWAY_", "ACE_EVIDENCE_SOURCE_", "ACE_CONTEXT_")):
                env.pop(name)
        env["HERMES_CODEX_BASE_URL"] = NATIVE_CODEX_ENDPOINT
        # The trusted task profile owns agent.environment_hint. The native env
        # override takes precedence, so never inherit an unrelated host hint.
        env.pop("HERMES_ENVIRONMENT_HINT", None)
        return env

    @classmethod
    def verify_runner_image(cls) -> None:
        _verify_runtime_payload(Path(__file__).resolve().parents[1], Path("/src/hermes"))

    async def _requested_runtime_is_installed(self, environment: BaseEnvironment) -> bool:
        if self._requested_version is None:
            return False
        env = self._runtime_environment()
        program = (
            "from hermes_cli.version_info import get_version_info; "
            "import json; info = get_version_info(); "
            "print(json.dumps({'base_version': info.base_version, 'commit': info.commit, "
            "'distance': info.distance, 'dirty': info.dirty}))"
        )
        try:
            result = await asyncio.to_thread(
                subprocess.run,
                ["/opt/hermes/bin/python", "-I", "-c", program],
                capture_output=True, text=True, timeout=30, check=True, env=env,
            )
            info = cast(object, json.loads(result.stdout))
        except (OSError, subprocess.SubprocessError, ValueError):
            return False
        return _runtime_version_matches(info, self._requested_version)

    async def install(self, environment: BaseEnvironment) -> None:
        self.verify_runner_image()
        if not await self._requested_runtime_is_installed(environment):
            raise RuntimeError("Pinned Hermes runtime is missing from the trusted Runner image")

    @classmethod
    @override
    def preflight(cls, kwargs: dict[str, object] | None = None, env: Mapping[str, str] | None = None) -> None:
        super().preflight(kwargs, env)
        configured_env = env or {}
        if any(name in (kwargs or {}) for name in (
            "bifrost_endpoint_sha256", "ace_context_enabled", "ace_allowed_roots",
            "ace_context_bridge_sha256", "context_plugin_sha256",
            "ace_evidence_source_commit", "ace_evidence_source_manifest_sha256",
        )):
            raise ValueError("Legacy gateway job options are not supported by the standalone Runner")
        for name in ("ACE_HARBOR_OPENBAO_ADDR", "ACE_HARBOR_OPENBAO_ROLE",
                     "ACE_HARBOR_TRUSTED_NAMESPACE"):
            if not (configured_env.get(name) or os.environ.get(name)):
                raise ValueError(f"Trusted Harbor Runner requires {name}")

    @staticmethod
    def _native_runtime_program(program: str, args: list[str] | None = None) -> list[str]:
        return ["/opt/hermes/bin/python", "-I", "-c", program, *(args or [])]

    async def _verify_native_profile(self, env: dict[str, str], *, recover_quota: bool = False) -> None:
        """Verify the fixed direct native route; optionally let Hermes recover a cooldown inside the OAuth Lease."""
        program = """
phase = "native-import"
import json, os, re, stat, sys
from pathlib import Path
from agent.auxiliary_client import _codex_base_url_override, _resolve_task_provider_model
from hermes_cli.auth_codex import _codex_pool_route_base_url, _codex_usage_probe_url, resolve_codex_runtime_credentials
from hermes_cli.auth_constants import AuthError, CODEX_RATE_LIMITED_CODE
from hermes_cli.config import load_config_readonly, load_env
from hermes_cli.fallback_config import get_fallback_chain
from hermes_cli.runtime_provider import _pool_entry_mode_and_url
phase = "profile-read"
expected = "https://chatgpt.com/backend-api/codex"
config = load_config_readonly()
plugins = config.get("plugins") or {}
enabled_plugins = plugins.get("enabled", []) if isinstance(plugins, dict) else []
if "ace_harbor_task" not in enabled_plugins or "ace-workspace-routing" in enabled_plugins:
    raise RuntimeError("Hermes standalone terminal plugin binding changed")
phase = "workspace-binding"
home = Path(os.environ["HERMES_HOME"])
task_binding_path = home / "plugins/ace_harbor_task/task-binding.json"
try:
    binding_stat = task_binding_path.lstat()
    task_binding = json.loads(task_binding_path.read_text(encoding="utf-8"))
    if (task_binding_path.is_symlink() or not stat.S_ISREG(binding_stat.st_mode)
            or binding_stat.st_uid != os.getuid() or stat.S_IMODE(binding_stat.st_mode) != 0o600):
        raise ValueError("untrusted task binding")
except (OSError, ValueError, UnicodeError):
    raise RuntimeError("Hermes task workspace source binding changed") from None
if (not isinstance(task_binding, dict)
        or set(task_binding) != {"hostRoot", "remoteRoot", "sourceCommit", "sourceTree", "taskPodUid"}
        or task_binding.get("hostRoot") != "/workspace"
        or task_binding.get("remoteRoot") != os.environ.get("ACE_HARBOR_TASK_WORKSPACE_ROOT")
        or not re.fullmatch(r"[a-f0-9]{40,64}", str(task_binding.get("sourceCommit", "")))
        or not re.fullmatch(r"[a-f0-9]{40}", str(task_binding.get("sourceTree", "")))
        or task_binding.get("taskPodUid") != os.environ.get("ACE_HARBOR_TASK_POD_UID")):
    raise RuntimeError("Hermes task workspace source binding changed")
phase = "model-profile"
model = config.get("model")
compression = config.get("compression", {})
delegation = config.get("delegation", {})
if (not isinstance(model, dict) or model.get("provider") != "openai-codex"
        or model.get("base_url") != expected
        or model.get("openai_runtime") == "codex_app_server"
        or compression.get("codex_responses_native") is not False
        or compression.get("codex_app_server_auto") != "native"
        or delegation.get("worktree_isolation") or get_fallback_chain(config)
        or (config.get("auth") or {}).get("adopt_external_logins") is not False):
    raise RuntimeError("Hermes native profile binding changed")
phase = "profile-env"
profile_env = load_env()
if profile_env.get("HERMES_CODEX_BASE_URL", expected) != expected or os.environ.get("HERMES_CODEX_BASE_URL") != expected:
    raise RuntimeError("Hermes native endpoint override changed")
phase = "auth-store"
auth_store = json.loads((home / "auth.json").read_text(encoding="utf-8"))
provider_state = (auth_store.get("providers") or {}).get("openai-codex", {})
if isinstance(provider_state, dict) and provider_state.get("tokens"):
    raise RuntimeError("Hermes singleton OAuth route is not qualified for shared refresh")
pool = auth_store.get("credential_pool") or {}
entries = pool.get("openai-codex") if isinstance(pool, dict) else None
if (not isinstance(entries, list) or not entries
        or len(entries) != 1 or any(not isinstance(entry, dict) or entry.get("auth_type") != "oauth" for entry in entries)):
    raise RuntimeError("Hermes shared OAuth pool identity is not qualified")
phase = "native-route"
row_base = entries[0].get("base_url", "")
mode, pool_base = _pool_entry_mode_and_url("openai-codex", None, model, "", row_base)
if (mode != "codex_responses" or pool_base != expected
        or _codex_pool_route_base_url(row_base) != expected or _codex_base_url_override() != expected):
    raise RuntimeError("Hermes native routing does not match the pin")
phase = "auxiliary-route"
auxiliary = config.get("auxiliary") or {}
if not isinstance(auxiliary, dict):
    raise RuntimeError("Hermes auxiliary route configuration is invalid")
for task in auxiliary.values():
    if not isinstance(task, dict):
        continue
    if (task.get("provider") not in (None, "", "auto", "openai-codex")
            or task.get("base_url") not in (None, "", expected)
            or task.get("api_key") or task.get("key_env") or task.get("api_key_env")
            or task.get("api_mode") not in (None, "", "auto", "codex_responses", "responses")
            or task.get("fallback_chain")):
        raise RuntimeError("Hermes auxiliary route binding changed")
phase = "vision-route"
vision = auxiliary.get("vision")
if (not isinstance(vision, dict) or vision.get("provider") != "openai-codex"
        or vision.get("base_url") != expected):
    raise RuntimeError("Hermes vision route binding changed")
vision_provider, _, vision_base, vision_key, vision_mode = _resolve_task_provider_model("vision")
if (vision_provider != "openai-codex" or vision_base != expected
        or vision_key or vision_mode != "codex_responses"):
    raise RuntimeError("Hermes native vision route does not match the pin")
phase = "native-oauth"
try:
    runtime = resolve_codex_runtime_credentials(read_only=True)
except AuthError as error:
    # Only the actual Lease-owned run may invoke Hermes' original quota recovery.
    # Never clear cooldown metadata ourselves or rotate to another credential.
    if (sys.argv[1:] != ["recover-quota"] or error.code != CODEX_RATE_LIMITED_CODE
            or len(entries) != 1
            or _codex_usage_probe_url(expected) != expected.removesuffix("/codex") + "/wham/usage"):
        raise
    runtime = resolve_codex_runtime_credentials(read_only=False, refresh_if_expiring=False)
if (runtime.get("provider") != "openai-codex" or runtime.get("base_url") != expected
        or not runtime.get("api_key")):
    raise RuntimeError("Hermes effective native OAuth route does not match the pinned endpoint")
"""
        reasons = {
            "Hermes standalone terminal plugin binding changed": "plugins",
            "Hermes task workspace source binding changed": "task-binding",
            "Hermes native profile binding changed": "model-profile",
            "Hermes native endpoint override changed": "endpoint-override",
            "Hermes singleton OAuth route is not qualified for shared refresh": "singleton-route",
            "Hermes shared OAuth pool identity is not qualified": "pool-binding",
            "Hermes effective native OAuth route does not match the pinned endpoint": "native-oauth",
            "Hermes native routing does not match the pin": "native-route",
            "Hermes auxiliary route configuration is invalid": "auxiliary-config",
            "Hermes auxiliary route binding changed": "auxiliary-route",
            "Hermes vision route binding changed": "vision-config",
            "Hermes native vision route does not match the pin": "vision-route",
        }
        phases = {"native-import", "profile-read", "workspace-binding", "model-profile",
                  "profile-env", "auth-store", "native-oauth", "native-route",
                  "auxiliary-route", "vision-route"}
        allowed = set(reasons.values()) | {f"unexpected-{phase}" for phase in phases} | {
            "oauth-native-cooldown-unverified", "oauth-unavailable",
        }
        # Emit a fixed code in the child, never parse or forward a native traceback.
        # In particular, AuthError may contain private provider information and an
        # persisted native cooldown is not evidence of a current upstream 429.
        program = (
            "import sys\nphase = 'native-import'\ntry:\n"
            + textwrap.indent(program, "    ")
            + f"\nexcept Exception as error:\n    reasons = {reasons!r}\n"
            + "    reason = reasons.get(str(error)) if type(error) is RuntimeError else None\n"
              "    if phase == 'native-oauth' and isinstance(error, AuthError):\n"
              "        reason = 'oauth-native-cooldown-unverified' if error.code == CODEX_RATE_LIMITED_CODE else 'oauth-unavailable'\n"
              "    print('ACE_NATIVE_PROFILE_RESULT=' + (reason or 'unexpected-' + phase))\n"
              "    raise SystemExit(1) from None\n"
              "print('ACE_NATIVE_PROFILE_RESULT=ok')\n"
        )
        try:
            result = await asyncio.to_thread(
                subprocess.run, self._native_runtime_program(program, ["recover-quota"] if recover_quota else []), capture_output=True,
                text=True, timeout=60 if recover_quota else 30, check=False, env=self._runtime_environment(env),
            )
        except subprocess.TimeoutExpired:
            raise RuntimeError("Hermes native direct route verification failed: timeout") from None
        except OSError:
            raise RuntimeError("Hermes native direct route verification failed: subprocess") from None
        prefix = "ACE_NATIVE_PROFILE_RESULT="
        reports = [line.removeprefix(prefix) for line in result.stdout.splitlines() if line.startswith(prefix)]
        if result.returncode == 0 and reports == ["ok"]:
            return
        reason = "diagnostic-unavailable"
        if result.returncode != 0 and len(reports) == 1:
            report = reports[0]
            if report in allowed:
                reason = report
        raise RuntimeError(f"Hermes native direct route verification failed: {reason}")


    @staticmethod
    def _assert_memory_runtime() -> None:
        for line in Path("/proc/self/mountinfo").read_text().splitlines():
            before, sep, after = line.partition(" - ")
            fields, tail = before.split(), after.split()
            if sep and len(fields) > 4 and tail and fields[4] == "/run/ace" and tail[0] == "tmpfs":
                return
        raise RuntimeError("Hermes OAuth profile must reside on the Runner tmpfs")

    def _prepare_trusted_profile(self, config_yaml: str, *, resume: bool) -> Path:
        self._assert_memory_runtime()
        home = Path("/run/ace/hermes")
        home.mkdir(mode=0o700, parents=True, exist_ok=True)
        if home.is_symlink() or not home.is_dir():
            raise RuntimeError("Trusted Hermes profile is not a private directory")
        os.chmod(home, 0o700)
        ace_root = Path(__file__).resolve().parents[1]
        plugin_source = ace_root / "integrations/hermes/harbor_task_terminal"
        plugin_target = home / "plugins/ace_harbor_task"
        plugin_target.mkdir(mode=0o700, parents=True, exist_ok=True)
        for name in ("__init__.py", "plugin.yaml", "transport.py"):
            shutil.copyfile(plugin_source / name, plugin_target / name)
            os.chmod(plugin_target / name, 0o600)
        shutil.copytree(plugin_source / "upstream_dispatch", plugin_target / "upstream_dispatch",
                        dirs_exist_ok=True, symlinks=False)
        config_path = home / "config.yaml"
        if resume:
            if (config_path.is_symlink() or not config_path.is_file()
                    or _yaml_call("safe_load", config_path.read_text()) != _yaml_call("safe_load", config_yaml)):
                raise RuntimeError("Trusted Hermes resume profile is unavailable")
        else:
            temporary = home / (".config-" + uuid.uuid4().hex + ".tmp")
            temporary.write_text(config_yaml, encoding="utf-8")
            temporary.chmod(0o600)
            os.replace(temporary, config_path)
        source = cast(object, getattr(self, "skills_dir", None))
        if isinstance(source, (str, Path)) and source and Path(source).is_dir() and not Path(source).is_symlink():
            target = home / "skills"
            target.mkdir(mode=0o700, exist_ok=True)
            for child in Path(source).iterdir():
                if child.is_symlink():
                    continue
                dest = target / child.name
                if child.is_dir():
                    shutil.copytree(child, dest, dirs_exist_ok=True, symlinks=False)
                elif child.is_file():
                    shutil.copyfile(child, dest)
        return home


    def _stage_task_binding(
        self, task: Mapping[str, object],
        workspace_root: str, *, profile_home: Path = Path("/run/ace/hermes"),
        run_manifest_path: Path = Path("/input/run-manifest.json"),
    ) -> None:
        try:
            manifest_root = run_manifest_path.parent.resolve(strict=True)
            manifest_path = run_manifest_path.resolve(strict=True)
            manifest_path.relative_to(manifest_root)
            manifest_stat = manifest_path.stat(follow_symlinks=False)
            if not stat.S_ISREG(manifest_stat.st_mode):
                raise ValueError("manifest is not a regular file")
            raw_manifest = cast(object, json.loads(manifest_path.read_text(encoding="utf-8")))
        except (OSError, ValueError, UnicodeError):
            raise RuntimeError("Pinned Harbor task source identity is unavailable") from None
        try:
            manifest = _config_object(raw_manifest, "Harbor task source identity")
        except ValueError:
            raise RuntimeError("Pinned Harbor task source identity is malformed") from None
        if manifest.get("egressScope") != "public-reference":
            raise RuntimeError("Standalone direct route requires an approved public-reference manifest")
        source_commit = manifest.get("taskSourceRevision")
        source_tree = manifest.get("taskSourceTree")
        if (not isinstance(source_commit, str) or not re.fullmatch(r"(?:[a-f0-9]{40}|[a-f0-9]{64})", source_commit)
                or not isinstance(source_tree, str) or not re.fullmatch(r"[a-f0-9]{40}", source_tree)):
            raise RuntimeError("Pinned Harbor task source identity is malformed")
        task_uid = task.get("uid")
        if not isinstance(task_uid, str) or not task_uid:
            raise RuntimeError("Pinned Harbor task pod UID is unavailable")
        task_binding_path = profile_home / "plugins/ace_harbor_task/task-binding.json"
        self._write_private_artifact(task_binding_path, json.dumps({
            "hostRoot": "/workspace",
            "remoteRoot": workspace_root,
            "sourceCommit": source_commit,
            "sourceTree": source_tree,
            "taskPodUid": task_uid,
        }, sort_keys=True, separators=(",", ":")).encode("utf-8"))

    async def _task_identity(self, environment: object) -> TaskIdentity:
        native = _native_task_environment(environment)
        namespace = cast(object, getattr(native, "namespace", None))
        pod_name = cast(object, getattr(native, "pod_name", None))
        if not isinstance(namespace, str) or not isinstance(pod_name, str):
            raise RuntimeError("Trusted Hermes requires Harbor's Kubernetes task environment")
        await _native_task_lifecycle(native, "_ensure_client")
        api = _pod_api(_native_task_attribute(native, "_api"))
        pod = await asyncio.to_thread(api.read_namespaced_pod, name=pod_name, namespace=namespace)
        uid = _pod_uid(pod)
        if not isinstance(uid, str) or not uid:
            raise RuntimeError("Harbor task pod UID is unavailable")
        from scripts.harbor_kubernetes_exec_proxy import validate_pod
        validate_pod(api, namespace, pod_name, uid)
        return {"api": api, "namespace": namespace, "pod": pod_name, "uid": uid}

    def _openbao_session(self, task_uid: str, task_api: object) -> OpenBaoOAuthStoreSession:
        kube_client = import_module("kubernetes.client")
        if not isinstance(kube_client, NativeKubernetesClients):
            raise RuntimeError("Pinned Kubernetes Lease client factory is unavailable")
        env = os.environ
        client = OpenBaoClient(
            env.get("ACE_HARBOR_OPENBAO_ADDR", ""),
            env.get("ACE_HARBOR_OPENBAO_ROLE", ""),
            env.get("ACE_HARBOR_SERVICE_ACCOUNT_JWT",
                    "/var/run/secrets/kubernetes.io/serviceaccount/token"),
            kv_path=env.get("ACE_HARBOR_OPENBAO_KV_PATH", "ace/local/harbor-hermes-oauth"),
        )
        task_api_client = cast(object, getattr(task_api, "api_client", None))
        configuration = cast(object, getattr(task_api_client, "configuration", None))
        if configuration is None:
            raise RuntimeError("Harbor task Kubernetes credentials are unavailable for the OAuth Lease")
        # Harbor owns an isolated, authenticated ApiClient for its Kubernetes
        # environment. Copy its Configuration into a second client so Lease
        # heartbeats do not share the websocket exec transport that mutates
        # Harbor's original ApiClient while a terminal command is running.
        lease_api_client = kube_client.ApiClient(configuration=configuration)
        lease_api = kube_client.CoordinationV1Api(api_client=lease_api_client)
        namespace = env.get("ACE_HARBOR_TRUSTED_NAMESPACE", "")
        runner_uid = env.get("POD_UID", "")
        lock = KubernetesLeaseLock(
            lease_api, namespace,
            identity=(runner_uid + ":" + task_uid) if runner_uid else None,
        )
        return OpenBaoOAuthStoreSession(client, lock, Path("/run/ace/hermes/auth.json"))

    async def _execute_task_command(
        self, environment: object, identity: Mapping[str, object],
        command: str, cwd: str, timeout: float, stdin_data: bytes | None,
    ) -> TaskExecResult:
        # Kubernetes stream() temporarily replaces ApiClient.request. Harbor
        # isolates clients per environment, not per concurrent exec. Use a
        # command-local view of the same single-container task, without taking
        # ownership of its pod lifecycle or sharing its mutable API client.
        native = _native_task_environment(environment)
        if _native_task_attribute(native, "_compose_mode") is not False:
            raise RuntimeError("Trusted Hermes requires a single-container Harbor task")
        command_environment = copy.copy(native)
        client_slot = "_core_api"
        client = await _native_task_lifecycle(native, "_acquire_client")
        setattr(command_environment, client_slot, client)
        try:
            return await self._execute_bound_task_command(
                command_environment, identity, command, cwd, timeout, stdin_data,
            )
        finally:
            await _native_task_lifecycle(command_environment, "_release_client")

    async def _execute_bound_task_command(
        self, environment: NativeTaskEnvironment, identity: Mapping[str, object],
        command: str, cwd: str, timeout: float, stdin_data: bytes | None,
    ) -> TaskExecResult:
        from scripts.harbor_kubernetes_exec_proxy import validate_pod
        api = _pod_api(_native_task_attribute(environment, "_api"))
        namespace, pod_name, expected_uid = (
            identity.get("namespace"), identity.get("pod"), identity.get("uid"))
        if (not isinstance(namespace, str) or not namespace
                or not isinstance(pod_name, str) or not pod_name
                or not isinstance(expected_uid, str) or not expected_uid):
            raise RuntimeError("Harbor task Kubernetes identity is malformed")
        pod = await asyncio.to_thread(api.read_namespaced_pod, name=pod_name, namespace=namespace)
        if _pod_uid(pod) != expected_uid:
            raise RuntimeError("Harbor task pod was replaced during trusted execution")
        validate_pod(api, namespace, pod_name, expected_uid)
        timeout_sec = max(1, int(timeout + 0.999))
        if stdin_data is not None and len(stdin_data) > 32768:
            # Harbor exec has no stdin parameter. Its native tar upload avoids
            # Linux's single-argument limit for large Hermes spillover payloads.
            remote_dir = "/tmp/ace-hermes-stdin-" + uuid.uuid4().hex
            remote_file = remote_dir + "/input"
            created = await environment.exec(command="mkdir -m 700 -- " + remote_dir, cwd=cwd, timeout_sec=timeout_sec)
            if _task_exec_result(created)["return_code"] != 0:
                raise RuntimeError("Harbor stdin staging failed")
            try:
                with tempfile.TemporaryDirectory() as directory:
                    local = Path(directory) / "input"
                    local.write_bytes(stdin_data)
                    local.chmod(0o600)
                    await environment.upload_file(local, remote_file)
                result = await environment.exec(
                    command="/bin/sh -c " + shlex.quote(command) + " < " + remote_file,
                    cwd=cwd, timeout_sec=timeout_sec,
                )
            finally:
                await environment.exec(
                    command="rm -f -- " + remote_file + " && rmdir -- " + remote_dir,
                    cwd=cwd, timeout_sec=timeout_sec,
                )
        else:
            if stdin_data is not None:
                encoded = base64.b64encode(stdin_data).decode("ascii")
                command = "printf %s " + shlex.quote(encoded) + " | base64 -d | /bin/sh -c " + shlex.quote(command)
            result = await environment.exec(command=command, cwd=cwd, timeout_sec=timeout_sec)
        return _task_exec_result(result)

    @staticmethod
    async def _drain_bounded(stream: asyncio.StreamReader, limit: int = 8 * 1024 * 1024) -> bytes:
        output = bytearray()
        truncated = False
        while chunk := await stream.read(65536):
            room = limit - len(output)
            if room > 0:
                output.extend(chunk[:room])
            truncated |= len(chunk) > room
        if truncated:
            output.extend(b"\n[Harbor Hermes output truncated at the configured log bound]\n")
        return bytes(output)

    async def _run_hermes(
        self, args: list[str], env: dict[str, str], oauth: OpenBaoOAuthStoreSession,
    ) -> tuple[int, str, str]:
        process = await asyncio.create_subprocess_exec(
            "/opt/hermes/bin/hermes", *args, cwd="/work", env=env,
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
        )
        assert process.stdout is not None and process.stderr is not None
        stdout_task = asyncio.create_task(self._drain_bounded(process.stdout))
        stderr_task = asyncio.create_task(self._drain_bounded(process.stderr))
        wait_task = asyncio.create_task(process.wait())
        lease_task = asyncio.create_task(oauth.lease.lost.wait())
        try:
            done, _ = await asyncio.wait({wait_task, lease_task}, return_when=asyncio.FIRST_COMPLETED)
            if lease_task in done and oauth.lease.lost.is_set():
                process.terminate()
                # A timeout must not cancel process.wait(): after SIGKILL we
                # still need to reap the child and report the lease failure.
                try:
                    await asyncio.wait_for(asyncio.shield(wait_task), timeout=5)
                except TimeoutError:
                    process.kill()
                    await wait_task
                await asyncio.gather(stdout_task, stderr_task, return_exceptions=True)
                oauth.assert_healthy()
            rc = await wait_task
            stdout, stderr = await asyncio.gather(stdout_task, stderr_task)
            return rc, stdout.decode(errors="replace"), stderr.decode(errors="replace")
        except asyncio.CancelledError:
            process.terminate()
            try:
                await asyncio.wait_for(asyncio.shield(wait_task), timeout=5)
            except TimeoutError:
                process.kill()
                await wait_task
            raise
        finally:
            lease_task.cancel()
            try:
                await lease_task
            except asyncio.CancelledError:
                pass

    @staticmethod
    def _gateway_failed_before_send(return_code: int, stdout: str) -> bool:
        message = " ".join(stdout.split())  # Hermes wraps this exact startup diagnostic.
        return (return_code == 1
                and "Gateway could not start: the gateway exited with status 75 before it could serve" in message
                and "Your message was not sent" in message)

    async def _run_hermes_with_gateway_startup_retry(
        self, args: list[str], env: dict[str, str], oauth: OpenBaoOAuthStoreSession,
    ) -> tuple[int, str, str]:
        result = await self._run_hermes(args, env, oauth)
        if self._gateway_failed_before_send(result[0], result[1]):
            # The native gateway never served or sent the prompt: one delayed
            # startup retry is safe. Quota, OAuth, and provider failures are not.
            oauth.assert_healthy()
            self._write_private_artifact(Path(self.logs_dir) / "gateway-startup-retry.json",
                                         b'{"reason":"gateway-exit-75-before-send","retryCount":1}\n')
            await asyncio.sleep(2)
            return await self._run_hermes(args, env, oauth)
        return result

    @staticmethod
    def _write_private_artifact(path: Path, content: bytes) -> None:
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        temp = path.with_name("." + path.name + "." + uuid.uuid4().hex + ".tmp")
        descriptor = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        try:
            with os.fdopen(descriptor, "wb") as stream:
                stream.write(content)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temp, path)
            os.chmod(path, 0o600)
        finally:
            try:
                temp.unlink()
            except FileNotFoundError:
                pass


    @staticmethod
    def _retrieval_tool_args(codegraph_enabled: bool) -> list[str]:
        return ["--toolsets", "terminal,file,codegraph" if codegraph_enabled else "terminal,file"]

    @staticmethod
    def _provider_config(
        base_yaml: str, reasoning_effort: str,
        workspace_root: str = "/workspace", *,
        context_length: int | None = None,
        compression_threshold_tokens: int | None = None,
        tool_search_mode: str = "off",
        codegraph_enabled: bool = False,
    ) -> str:
        config = _config_object(_yaml_call("safe_load", base_yaml), "Hermes generated base config")
        profile_root = Path(__file__).resolve().parents[1] / "hermes"
        policy = _config_object(
            cast(object, json.loads((profile_root / "harbor-profile.json").read_text())),
            "Hermes pinned profile policy",
        )
        config["provider"] = "openai-codex"
        model = config.get("model")
        if isinstance(model, str):
            model_config: dict[str, object] = {"default": model}
        elif isinstance(model, dict):
            model_config = dict(_config_object(cast(object, model), "Hermes model configuration"))
        else:
            model_config = {}
        model_config["provider"] = "openai-codex"
        model_config["base_url"] = NATIVE_CODEX_ENDPOINT
        if context_length is not None:
            model_config["context_length"] = context_length
        config["model"] = model_config
        # Harbor owns one dedicated OAuth transaction; never adopt a host CLI login.
        auth = _config_section(config, "auth")
        config["auth"] = {**auth, **_config_object(policy["auth"], "Pinned auth policy")}
        # The remote terminal is bound to one task pod and worktree. Native
        # child worktrees need a separately qualified remote binding.
        delegation = _config_section(config, "delegation")
        if bool(delegation.get("worktree_isolation", False)):
            raise ValueError("Isolated Hermes child worktrees require a separately qualified remote task binding")
        config["delegation"] = {**delegation, **_config_object(policy["delegation"], "Pinned delegation policy")}
        agent_value = config.get("agent")
        agent = _config_object(cast(object, agent_value), "Hermes agent configuration") if isinstance(agent_value, dict) else {}
        agent["reasoning_effort"] = reasoning_effort
        # Native Hermes deliberately suppresses remote cwd in its default environment
        # prompt. Give both arms the same trusted task root via its supported hint.
        # Do not let the agent guess '/' and recursively scan the task filesystem.
        environment_hint = (
            f"Bound task workspace: {json.dumps(workspace_root)}. "
            "Use this directory or its descendants for repository searches and terminal workdir; "
            "do not start repository searches at filesystem root (/)."
        )
        if codegraph_enabled:
            environment_hint += "\n\n" + _pinned_codegraph_instructions(policy, profile_root)
        agent["environment_hint"] = environment_hint
        config["agent"] = agent
        # Identical direct native tool policy in both arms. Only add the original MCP.
        tools = _config_section(config, "tools")
        search = _config_section(tools, "tool_search")
        search.pop("eager", None)
        search.update(_config_object(_config_object(policy["tools"], "Pinned tools policy")["tool_search"],
                                     "Pinned tool search policy"))
        if tool_search_mode != "off":
            raise ValueError("Unsupported matched benchmark tool search mode")
        servers: dict[str, object] = {}
        config["mcp_servers"] = servers
        if codegraph_enabled:
            servers["codegraph"] = {
                "command": "/opt/harbor/bin/python",
                "args": ["/opt/ace/scripts/harbor_kubernetes_exec_proxy.py", "mcp"],
                "env": {
                    name: "${" + name + "}" for name in (
                        "ACE_HARBOR_TASK_NAMESPACE", "ACE_HARBOR_TASK_POD",
                        "ACE_HARBOR_TASK_POD_UID", "ACE_HARBOR_TASK_WORKSPACE_ROOT",
                        "KUBERNETES_SERVICE_HOST", "KUBERNETES_SERVICE_PORT")
                },
            }
        # Only explicit benchmark overrides; keep native Hermes compression and its recovery.
        compression = dict(_config_object(policy["compression"], "Pinned compression policy"))
        config["compression"] = compression
        if compression_threshold_tokens is not None:
            compression.update(
                # Native Hermes takes the lower of the ratio and the absolute cap.
                # Preserve output reservation and the provider/auxiliary safety ceilings.
                threshold=0.95,
                threshold_tokens=compression_threshold_tokens,
                abort_on_summary_failure=True,
            )
        # Use the native large-window result budget, not the tighter MCP default.
        _config_section(config, "tool_budget").update(_config_object(policy["tool_budget"], "Pinned tool budget policy"))
        # The pinned native vision resolver has an independent discovery
        # chain. An explicit provider AND endpoint prevent its auto rescue.
        # Apply the same native configuration in both Harbor arms.
        auxiliary = _config_section(config, "auxiliary")
        vision = _config_section(auxiliary, "vision")
        auxiliary["vision"] = {
            **vision, "provider": "openai-codex", "base_url": NATIVE_CODEX_ENDPOINT,
            "api_mode": "codex_responses",
        }
        # Keep instant titles but exclude an unrelated model call from both arms.
        title = _config_section(auxiliary, "title_generation")
        auxiliary["title_generation"] = {
            **title,
            **_config_object(_config_object(policy["auxiliary"], "Pinned auxiliary policy")["title_generation"],
                             "Pinned title generation policy"),
        }
        config["auxiliary"] = auxiliary
        terminal = _config_section(config, "terminal")
        terminal.update({"backend": "ace_harbor_task", "cwd": workspace_root})
        config["terminal"] = terminal
        plugins = _config_section(config, "plugins")
        enabled = _config_names(plugins.get("enabled", []), "Hermes enabled plugin list")
        disabled = _config_names(plugins.get("disabled", []), "Hermes disabled plugin list")
        plugins["enabled"] = sorted((set(enabled) - {"ace-workspace-routing"}) | {"ace_harbor_task"})
        plugins["disabled"] = sorted((set(disabled) - {"ace_harbor_task"}) | {"ace-workspace-routing"})
        config["plugins"] = plugins
        encoded = _yaml_call("dump", config, default_flow_style=False)
        if not isinstance(encoded, str):
            raise RuntimeError("Hermes generated an invalid YAML profile")
        return encoded


    def _resolve_remote_workspace_root(
        self, _environment: BaseEnvironment,
    ) -> str:
        # Harbor's task workdir is runner-side; terminal commands execute in a task Pod.
        workspace_root = self._runner_options().ace_workspace_root
        if not workspace_root.startswith("/workspace/") or str(Path(workspace_root)) != workspace_root or ".." in Path(workspace_root).parts:
            raise ValueError("Invalid task workspace root")
        return workspace_root

    async def _prepare_codegraph_index(self, environment: object,
                                       task: Mapping[str, object], workspace_root: str) -> None:
        from scripts.harbor_kubernetes_exec_proxy import prepare_index_command

        started = time.monotonic()
        result = await self._execute_task_command(
            environment, task, prepare_index_command(), workspace_root, 120, None,
        )
        if result["return_code"] != 0:
            raise RuntimeError("CodeGraph task index preparation failed")
        try:
            status = _config_object(cast(object, json.loads(result["stdout"])), "CodeGraph task index status")
        except (ValueError, TypeError):
            raise RuntimeError("CodeGraph task index status unavailable") from None
        if status.get("initialized") is not True or status.get("projectPath") != workspace_root:
            raise RuntimeError("CodeGraph task index is not bound to the task workspace")
        task_uid = task.get("uid")
        if not isinstance(task_uid, str) or not task_uid:
            raise RuntimeError("CodeGraph task pod UID is unavailable")
        counts: dict[str, int | None] = {}
        for name in ("fileCount", "nodeCount", "edgeCount"):
            value = status.get(name)
            if value is not None and (type(value) is not int or value < 0):
                raise RuntimeError("CodeGraph task index contains invalid counters")
            counts[name] = value
        version = status.get("version")
        profile_root = Path(__file__).resolve().parents[1] / "hermes"
        policy = _config_object(
            cast(object, json.loads((profile_root / "harbor-profile.json").read_text())),
            "Hermes pinned profile policy",
        )
        pin = _config_object(policy["codegraph"], "Pinned CodeGraph release")
        if not isinstance(version, str) or version != pin.get("version"):
            raise RuntimeError("CodeGraph task version does not match pinned instructions")
        index = _config_object(status.get("index", {}), "CodeGraph index metadata")
        state = index.get("state")
        if state is not None and not isinstance(state, str):
            raise RuntimeError("CodeGraph task index contains invalid metadata")
        receipt = {
            "schemaVersion": 1, "taskPodUid": task_uid,
            "workspaceRoot": workspace_root, "version": version,
            **counts, "seconds": time.monotonic() - started, "indexState": state,
        }
        self._write_private_artifact(Path(self.logs_dir) / "codegraph-index.json",
                                     json.dumps(receipt).encode("utf-8"))

    @override
    async def run(self, instruction: str, environment: BaseEnvironment, context: AgentContext) -> None:
        instruction = self.render_instruction(instruction)
        options = self._runner_options()
        effort = options.reasoning_effort
        if effort is None or effort not in ("low", "medium", "high", "xhigh"):
            raise ValueError("Unsupported Hermes reasoning effort")
        # Keep the previous native resume ID, but never let a failed new attempt
        # publish the previous attempt's stderr or session/usage artifacts.
        self._last_hermes_stderr = ""
        resume = cast(object, getattr(self, "_resume", None))
        if type(resume) is not bool:
            raise RuntimeError("Pinned Harbor resume state is unavailable")
        self._last_run_was_resume = resume
        self._native_usage_before_run = self._read_native_totals() if self._last_run_was_resume else None
        self._clear_native_session_artifacts()
        self.verify_runner_image()
        if self._requested_version is not None and not await self._requested_runtime_is_installed(environment):
            raise RuntimeError("Pinned Hermes runtime is not installed in the trusted Runner image")
        session_id = self._native_session_id
        if self._resume and session_id is None and self._version_was_pinned:
            raise RuntimeError("Cannot resume pinned Hermes because the previous run exported no native session ID.")
        if not self.model_name or not self.model_name.startswith("openai-codex/"):
            raise ValueError("Hermes feedback runs require model_name=openai-codex/<model>")
        model = self.model_name.split("/", 1)[1]
        if not model:
            raise ValueError("Hermes openai-codex model name is empty")
        workspace_root = self._resolve_remote_workspace_root(environment)
        task = await self._task_identity(environment)
        if options.codegraph_enabled:
            await self._prepare_codegraph_index(environment, task, workspace_root)
        config_yaml = self._provider_config(
            self._build_config_yaml(model, options.max_turns),
            effort, workspace_root,
            context_length=options.context_length,
            compression_threshold_tokens=options.compression_threshold_tokens,
            tool_search_mode=options.tool_search_mode,
            codegraph_enabled=options.codegraph_enabled,
        )
        env = self._runtime_environment({
            "TERMINAL_ENV": "ace_harbor_task",
            "ACE_HARBOR_TASK_SOCKET": "/run/ace/task.sock",
            "ACE_HARBOR_TASK_WORKSPACE_ROOT": workspace_root,
            "ACE_HARBOR_TASK_NAMESPACE": task["namespace"],
            "ACE_HARBOR_TASK_POD": task["pod"],
            "ACE_HARBOR_TASK_POD_UID": task["uid"],
            "HARBOR_INSTRUCTION": instruction,
        })
        if options.codegraph_enabled:
            config = _config_object(_yaml_call("safe_load", config_yaml), "Hermes generated config")
            codegraph = _config_object(_config_section(config, "mcp_servers")["codegraph"], "CodeGraph configuration")
            codegraph["env"] = {name: env[name] for name in _config_section(codegraph, "env")}
            encoded = _yaml_call("safe_dump", config)
            if not isinstance(encoded, str):
                raise RuntimeError("Hermes generated an invalid YAML profile")
            config_yaml = encoded
        self._prepare_trusted_profile(config_yaml, resume=self._resume)
        self._stage_task_binding(task, workspace_root)

        async def execute(command: str, cwd: str, timeout: float, stdin_data: bytes | None) -> TaskExecResult:
            return await self._execute_task_command(environment, task, command, cwd, timeout, stdin_data)

        broker = HarborTaskExecBroker(
            "/run/ace/task.sock", execute, workspace_root=workspace_root,
        )
        await broker.start()
        cli_args = ["--yolo", "chat"]
        if self._resume:
            cli_args.extend(["--resume", session_id or "latest"])
        cli_args.extend(self._retrieval_tool_args(options.codegraph_enabled))
        cli_args.extend(["-Q", "--model", model, "--provider", "openai-codex", "-q", instruction])
        try:
            async with self._openbao_session(task["uid"], task["api"]) as oauth:
                oauth.assert_healthy()
                if single_codex_row(oauth.auth_path.read_bytes()) is None:
                    raise RuntimeError("Shared native Codex OAuth requires one qualified pool row")
                await self._verify_native_profile(env, recover_quota=True)
                oauth.assert_healthy()
                # Release the cluster-wide lock before native model execution.
                # Keep the existing authoritative OAuth row and its route unchanged.
                shared_identity = await oauth.enable_parallel()
                if shared_identity is None:
                    raise RuntimeError("Shared native Codex OAuth identity changed")
                try:
                    profile_env = dict(env)
                    profile_env["ACE_HARBOR_SHARED_OAUTH_ID"] = shared_identity
                    profile_path = Path(self.logs_dir).resolve() / "hermes-round-profile.jsonl"
                    try:
                        # A new invocation owns a new sidecar; never follow an existing file.
                        flags = os.O_WRONLY | os.O_CREAT | os.O_APPEND | os.O_NOFOLLOW | os.O_NONBLOCK
                        fd = os.open(profile_path, flags | (0 if self._resume else os.O_EXCL), 0o600)
                        try:
                            info = os.fstat(fd)
                            if (stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid()
                                    and stat.S_IMODE(info.st_mode) == 0o600 and info.st_nlink == 1):
                                profile_env.update({
                                    "ACE_HARBOR_ROUND_PROFILE_PATH": str(profile_path),
                                    "HERMES_OBSERVE_REQUEST_COMPONENTS": "1",
                                })
                        finally:
                            os.close(fd)
                    except OSError:
                        pass  # Optional observation is not a startup gate.
                    return_code, stdout, stderr = await self._run_hermes_with_gateway_startup_retry(
                        cli_args, profile_env, oauth)
                    self._last_hermes_stderr = stderr
                    self._write_private_artifact(Path(self.logs_dir) / "hermes.txt",
                                                 (stdout + stderr).encode("utf-8"))
                    if return_code != 0:
                        result = ExecResult(return_code=return_code, stdout=stdout, stderr=stderr)
                        raise self._classify_exec_error("hermes --yolo chat", result)
                    oauth.assert_healthy()
                finally:
                    await self._export_session()
        finally:
            await broker.close()

    def _read_native_totals(self) -> NativeTotals | None:
        try:
            raw = (self.logs_dir / "hermes-session.jsonl").read_bytes()
        except OSError:
            return None
        return _verified_native_totals(raw, self._native_usage_scope)

    def populate_context_post_run(self, context: object) -> None:
        # Harbor's default post-run aggregation converts missing totals to zero.
        # Keep its native transcript conversion, but report only verified usage.
        if not isinstance(context, NativeAgentContext):
            raise TypeError("Pinned Harbor AgentContext interface unavailable")
        context.n_input_tokens = context.n_output_tokens = context.n_cache_tokens = None
        try:
            raw = (self.logs_dir / "hermes-session.jsonl").read_bytes()
            trajectory = cast(object, super()._convert_hermes_session_to_atif(raw.decode("utf-8"), str(uuid.uuid4())))
        except Exception:
            # Conversion is diagnostic; do not mask an agent failure.
            return
        if not isinstance(trajectory, NativeTrajectory):
            return
        metrics = trajectory.final_metrics
        totals = _verified_native_totals(raw, self._native_usage_scope)
        observed = totals
        if self._last_run_was_resume:
            previous = self._native_usage_before_run
            observed = totals.since(previous) if totals is not None and previous is not None else None
        if not isinstance(metrics, NativeFinalMetrics):
            return
        # The trajectory describes the cumulative native transcript, while
        # AgentContext describes this particular physical run.
        metrics.total_prompt_tokens = totals.prompt if totals is not None else None
        metrics.total_completion_tokens = totals.completion if totals is not None else None
        metrics.total_cached_tokens = totals.cached if totals is not None else None
        try:
            self._write_private_artifact(self.logs_dir / "trajectory.json",
                                         json.dumps(trajectory.to_json_dict(), indent=2).encode("utf-8"))
        except (OSError, ValueError, TypeError):
            return
        if observed is not None:
            context.n_input_tokens = observed.prompt
            context.n_output_tokens = observed.completion
            context.n_cache_tokens = observed.cached

    def _clear_native_session_artifacts(self) -> None:
        self._native_usage_scope = None
        for name in ("hermes-session.jsonl", "hermes-main-usage.json",
                     "hermes-auxiliary-usage.json", "trajectory.json"):
            (Path(self.logs_dir) / name).unlink(missing_ok=True)

    async def _export_session(self) -> None:
        self._native_session_id = None
        self._clear_native_session_artifacts()
        stderr = self._last_hermes_stderr
        session_ids = sorted(set(re.findall(r"^session_id: ([A-Za-z0-9][A-Za-z0-9_-]{0,255})$",
                                            stderr, re.MULTILINE)))
        if len(session_ids) != 1:
            return
        session_id = cast(object, session_ids[0])
        if not isinstance(session_id, str):
            return
        path = Path(self.logs_dir) / "hermes-session.jsonl"
        # Export into a private staging directory on the same filesystem.
        # A failed or cancelled CLI call must never publish a partial session
        # under the name Harbor reads in populate_context_post_run().
        try:
            with tempfile.TemporaryDirectory(prefix=".hermes-export-", dir=path.parent) as directory:
                staged = Path(directory) / path.name
                result = await asyncio.to_thread(
                    subprocess.run,
                    ["/opt/hermes/bin/hermes", "sessions", "export", str(staged),
                     "--session-id", session_id],
                    capture_output=True, text=True, timeout=30, check=False,
                    env=self._runtime_environment(),
                )
                if result.returncode:
                    return
                rows = [line for line in staged.read_text(encoding="utf-8").splitlines() if line.strip()]
                if len(rows) != 1:
                    return
                exported = _config_object(cast(object, json.loads(rows[0])), "Native session export")
                if exported.get("id") != session_id:
                    return
                staged.chmod(0o600)
                staged.replace(path)
        except (OSError, ValueError, RecursionError, subprocess.SubprocessError):
            # This diagnostic runs in a finally block; preserve the original
            # agent error and leave usage unavailable on export failure.
            return
        self._native_session_id = session_id
        await self._archive_native_usage(path)
        await self._archive_auxiliary_usage(session_id)

    async def _archive_native_usage(self, session_path: Path) -> None:
        target = Path(self.logs_dir) / "hermes-main-usage.json"
        try:
            result = await asyncio.to_thread(
                subprocess.run,
                ["/opt/hermes/bin/python", "-I",
                 str(Path(__file__).with_name("harbor_native_usage.py")),
                 str(session_path), str(target)],
                capture_output=True, text=True, timeout=30, check=False,
                env=self._runtime_environment(),
            )
            if result.returncode:
                raise ValueError("Native usage tree export failed")
            report = cast(object, json.loads(target.read_bytes()))
            validate_native_usage(session_path.read_bytes(), report)
            self._native_usage_scope = report
        except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError):
            target.unlink(missing_ok=True)

    async def _archive_auxiliary_usage(self, session_id: str) -> None:
        program = """
import hashlib, json, os, re, sys
from pathlib import Path
from hermes_state import SessionDB
sid, target = sys.argv[1], Path(sys.argv[2])
db = SessionDB(read_only=True)
try:
    if db.get_session(sid) is None:
        raise RuntimeError("native session unavailable")
    by_task = db.auxiliary_usage_by_task(sid)
finally:
    db.close()
fields = ("api_calls", "input_tokens", "output_tokens", "cache_read_tokens",
          "cache_write_tokens", "reasoning_tokens", "estimated_cost_usd")
rows = [{"task": task, **{key: counters.get(key) for key in fields}}
        for task, counters in sorted(by_task.items())]
if any(not re.fullmatch(r"[a-z][a-z0-9_]{0,63}", row["task"]) for row in rows):
    raise RuntimeError("unexpected auxiliary task identity")
target.write_text(json.dumps({
    "schemaVersion": 1, "scope": "native-compression-lineage-cumulative",
    "sessionIdSha256": hashlib.sha256(sid.encode()).hexdigest(), "byTask": rows,
}, allow_nan=False) + "\\n", encoding="utf-8")
target.chmod(0o600)
"""
        path = Path(self.logs_dir) / "hermes-auxiliary-usage.json"
        try:
            result = await asyncio.to_thread(
                subprocess.run,
                self._native_runtime_program(program, [session_id, str(path)]),
                capture_output=True, text=True, timeout=30, check=False,
                env=self._runtime_environment(),
            )
            if result.returncode:
                path.unlink(missing_ok=True)
        except Exception:
            path.unlink(missing_ok=True)
