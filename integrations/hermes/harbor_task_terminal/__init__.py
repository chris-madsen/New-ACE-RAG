"""Hermes terminal provider that delegates commands to Harbor's bound task pod."""
from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Mapping
import hashlib
from importlib import import_module
import json
import os
import re
import shlex
import stat
import threading
from pathlib import Path
from typing import TYPE_CHECKING, Protocol, cast, final, runtime_checkable

from .transport import SUBAGENT_POD_ISOLATION_ENV, request_once

if TYPE_CHECKING:
    from .upstream_dispatch.dispatch_env import DispatchEnvironment

SOCKET_ENV = "ACE_HARBOR_TASK_SOCKET"
WORKSPACE_ENV = "ACE_HARBOR_TASK_WORKSPACE_ROOT"


# Trusted Runner only. No raw messages, arguments, credentials, or error text
# are written. Component sizes are compact JSON UTF-8 bytes, not wire tokens.
ROUND_PROFILE_ENV = "ACE_HARBOR_ROUND_PROFILE_PATH"
_PROFILE_LIMIT = 4 * 1024 * 1024
_USAGE_KEYS = ("input_tokens", "output_tokens", "cache_read_tokens",
               "cache_write_tokens", "reasoning_tokens", "prompt_tokens",
               "total_tokens", "request_count")


def _compact(value: object) -> bytes:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"),
                      allow_nan=False).encode("utf-8")


def _digest(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _id(value: object) -> str | None:
    return _digest(value.encode("utf-8")) if isinstance(value, str) and value else None


def _count(value: object) -> int | None:
    return value if type(value) is int and value >= 0 else None


def _number(value: object) -> int | float | None:
    if (type(value) is int or type(value) is float) and 0 <= value < float("inf"):
        return value
    return None


def _append_profile(path: Path, record: Mapping[str, object]) -> None:
    data = _compact(record) + b"\n"
    if len(data) > 8192:
        return
    descriptor = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        info = os.fstat(descriptor)
        if (stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid()
                and stat.S_IMODE(info.st_mode) == 0o600 and info.st_nlink == 1
                and info.st_size + len(data) <= _PROFILE_LIMIT):
            os.write(descriptor, data)
    finally:
        os.close(descriptor)


def _request_controls(value: object) -> dict[str, object] | None:
    # Native request previews can be truncated. Report unknown, never guess controls.
    if not isinstance(value, dict):
        return None
    body = cast(dict[object, object], value).get("body")
    if not isinstance(body, dict):
        return None
    fields = cast(dict[object, object], body)
    result: dict[str, object] = {"modelSha256": _id(fields.get("model"))}
    reasoning = fields.get("reasoning")
    effort = cast(dict[object, object], reasoning).get("effort") if isinstance(reasoning, dict) else None
    result["reasoningEffort"] = effort if isinstance(effort, str) and effort in (
        "none", "minimal", "low", "medium", "high", "xhigh", "max", "ultra") else None
    for name in ("store", "parallel_tool_calls"):
        if type(fields.get(name)) is bool:
            result[name] = fields[name]
    for name in ("temperature", "top_p"):
        number = _number(fields.get(name))
        if number is not None:
            result[name] = number
    if type(fields.get("seed")) is int:
        result["seed"] = fields["seed"]
    return result


def _input_kind(item: object) -> str:
    if not isinstance(item, dict):
        return "other"
    message = cast(dict[object, object], item)
    kind, role = message.get("type"), message.get("role")
    if kind in ("function_call_output", "custom_tool_call_output") or role == "tool":
        return "tool_output"
    if kind in ("function_call", "custom_tool_call"):
        return "tool_call"
    if kind == "reasoning":
        return "reasoning"
    return role if isinstance(role, str) and role in ("system", "developer", "user", "assistant") else "other"


@runtime_checkable
class HookContext(Protocol):
    def register_hook(self, name: str, callback: Callable[..., None]) -> object: ...


def register_round_profile(ctx: object) -> None:
    raw_path = os.environ.get(ROUND_PROFILE_ENV)
    if not raw_path:
        return
    path = Path(raw_path)
    if not path.is_absolute() or not isinstance(ctx, HookContext):
        return
    lock = threading.Lock()
    prior: dict[str, Counter[tuple[str, str]]] = {}

    def record(event: str, values: Mapping[str, object]) -> None:
        try:
            sid = _id(values.get("session_id"))
            request = _id(values.get("api_request_id"))
            row: dict[str, object] = {
                "schemaVersion": 1, "event": event, "sessionSha256": sid,
                "requestSha256": request, "turnSha256": _id(values.get("turn_id")),
                "round": _count(values.get("api_call_count")),
                "retry": _count(values.get("retry_count")),
                "startedAt": _number(values.get("started_at")),
                "endedAt": _number(values.get("ended_at")),
                "durationSec": _number(values.get("api_duration")),
            }
            with lock:
                if event == "pre":
                    # Raw native hook input is independent of its truncated request preview.
                    raw_items = values.get("request_messages")
                    items = cast(list[object], raw_items) if isinstance(raw_items, list) else None
                    components: Counter[str] = Counter()
                    repeated: Counter[str] = Counter()
                    fingerprints: Counter[tuple[str, str]] = Counter()
                    previous: Counter[tuple[str, str]] = prior.get(sid, Counter()).copy() if sid is not None else Counter()
                    if items is not None:
                        for item in items:
                            encoded = _compact(item)
                            kind = _input_kind(item)
                            key = (kind, _digest(encoded))
                            components[kind] += len(encoded)
                            fingerprints[key] += 1
                            if previous[key] > 0:
                                repeated[kind] += len(encoded)
                                previous[key] -= 1
                        if sid and (sid in prior or len(prior) < 128):
                            prior[sid] = fingerprints
                    schemas = values.get("request_tool_profile")
                    schema_profile: dict[str, object] | None = None
                    if isinstance(schemas, dict):
                        schema = cast(dict[object, object], schemas)
                        sha = schema.get("sha256")
                        if (_count(schema.get("bytes")) is not None
                                and _count(schema.get("count")) is not None
                                and isinstance(sha, str) and re.fullmatch(r"[a-f0-9]{64}", sha)):
                            schema_profile = {k: schema[k] for k in ("bytes", "count", "sha256")}
                    system = values.get("system_prompt")
                    input_encoded = _compact(items) if items is not None else None

                    def marker(text: str) -> bool:
                        # A marker is evidence of native injection syntax, not a proof
                        # that every byte of the installed skill reached the provider.
                        return ((isinstance(system, str) and text in system)
                                or (input_encoded is not None and _compact(text)[1:-1] in input_encoded))

                    row.update({
                        "inputItems": len(items) if items is not None else None,
                        "inputBytes": len(input_encoded) if input_encoded is not None else None,
                        "inputSha256": _digest(input_encoded) if input_encoded is not None else None,
                        "requestControls": _request_controls(values.get("request")),
                        "inputItemBytesByKind": dict(components) if items is not None else None,
                        "repeatedItemBytesByKind": dict(repeated) if items is not None else None,
                        "instructionsBytes": len(_compact(system)) if system is not None else None,
                        "instructionsSha256": _digest(_compact(system)) if system is not None else None,
                        "cbmSkillPreloadMarker": marker('with the "codebase-memory" skill preloaded'),
                        "cbmSkillAutoLoadMarker": marker('The "codebase-memory" skill is auto-loaded via config'),
                        "toolSchema": schema_profile,
                        "approxInputTokens": _count(values.get("approx_input_tokens")),
                    })
                elif event in ("post", "auxiliary"):
                    usage = values.get("usage")
                    row["usage"] = ({k: _count(cast(dict[object, object], usage).get(k)) for k in _USAGE_KEYS}
                                    if isinstance(usage, dict) else None)
                    row["assistantToolCalls"] = _count(values.get("assistant_tool_call_count"))
                elif event == "error":
                    row["statusCode"] = _count(values.get("status_code"))
                    row["retryable"] = values.get("retryable") if type(values.get("retryable")) is bool else None
                elif event == "tool":
                    result = values.get("result")
                    row["toolCallSha256"] = _id(values.get("tool_call_id"))
                    row["resultBytes"] = (len(result.encode("utf-8")) if isinstance(result, str)
                                          else len(_compact(result)) if result is not None else None)
                    row["durationMs"] = _number(values.get("duration_ms"))
                    # No free-form names, args or result content in the sidecar.
                _append_profile(path, row)
        except (OSError, ValueError, TypeError, UnicodeError, RecursionError):
            # Diagnostics must not change provider admission, execution or results.
            return

    def observer(event: str) -> Callable[..., None]:
        def observe(**values: object) -> None:
            record(event, values)
        return observe

    for hook, event in (("pre_api_request", "pre"), ("post_api_request", "post"),
                        ("api_request_error", "error"), ("post_auxiliary_call", "auxiliary"),
                        ("post_tool_call", "tool")):
        ctx.register_hook(hook, observer(event))


def workspace_probe_command(binding: Mapping[str, str]) -> str:
    root = binding["remoteRoot"]
    git = "git --no-optional-locks -C " + shlex.quote(root)
    # Bind the actual checkout to the immutable task base, NOT to a clean
    # working tree. Normal coding tasks must edit, add and commit files without
    # losing terminal/model access on their next turn. Git ancestry pins the
    # starting source while allowing task-owned descendant commits.
    failed = "{ printf ACE_TASK_SOURCE_PROBE_FAILED; exit 75; }"
    mismatch = "{ printf ACE_TASK_SOURCE_MISMATCH; exit 42; }"
    base = shlex.quote(binding["sourceCommit"])
    return (
        f'actual_root=$({git} rev-parse --show-toplevel) || {failed}; '
        f'test "$actual_root" = {shlex.quote(root)} || {mismatch}; '
        f'{git} cat-file -e {base}^{{commit}} 2>/dev/null || {mismatch}; '
        f'base_tree=$({git} rev-parse {base}^{{tree}}) || {failed}; '
        f'test "$base_tree" = {shlex.quote(binding["sourceTree"])} || {mismatch}; '
        f'{git} merge-base --is-ancestor {base} HEAD; status=$?; '
        f'if [ "$status" -eq 1 ]; then {mismatch}; elif [ "$status" -ne 0 ]; then {failed}; fi; '
        'printf ACE_TASK_SOURCE_BOUND'
    )


def read_task_binding(path: Path, workspace_root: str, task_uid: str | None) -> dict[str, str]:
    """Read only the private, regular binding file and validate its exact string fields."""
    error = "ACE_HARBOR_TASK_BINDING_INVALID"
    try:
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(descriptor, "rb") as stream:
            info = os.fstat(stream.fileno())
            if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
                    or stat.S_IMODE(info.st_mode) != 0o600 or info.st_nlink != 1):
                raise RuntimeError(error)
            raw = stream.read(16385)
            if len(raw) > 16384:
                raise RuntimeError(error)
            value = cast(object, json.loads(raw))
    except (OSError, ValueError, UnicodeError):
        raise RuntimeError(error) from None
    if not isinstance(value, dict):
        raise RuntimeError(error)
    mapping = cast(dict[object, object], value)
    expected = {"hostRoot", "remoteRoot", "sourceCommit", "sourceTree", "taskPodUid"}
    if set(mapping) != expected:
        raise RuntimeError(error)
    binding: dict[str, str] = {}
    for key in expected:
        item = mapping[key]
        if not isinstance(item, str):
            raise RuntimeError(error)
        binding[key] = item
    if (binding["hostRoot"] != "/workspace" or binding["remoteRoot"] != workspace_root
            or not re.fullmatch(r"[a-f0-9-]{36}", binding["taskPodUid"])
            or binding["taskPodUid"] != task_uid
            or not re.fullmatch(r"[a-f0-9]{40}(?:[a-f0-9]{24})?", binding["sourceCommit"])
            or not re.fullmatch(r"[a-f0-9]{40}(?:[a-f0-9]{24})?", binding["sourceTree"])):
        raise RuntimeError(error)
    return binding


@runtime_checkable
class TerminalContext(HookContext, Protocol):
    def register_terminal_environment_provider(self, provider: object) -> object: ...


def register(ctx: object) -> None:
    if not isinstance(ctx, TerminalContext):
        raise RuntimeError("Harbor terminal registration context is unavailable")
    from .upstream_dispatch.provider import DispatchProvider
    import sys

    @final
    class HarborTaskTerminalProvider(DispatchProvider):
        # Original Dispatch implementation with the existing task-binding identity.
        @property
        def name(self) -> str:
            return "ace_harbor_task"

        @property
        def display_name(self) -> str:
            return "Harbor task (upstream Dispatch)"

        supports_streams: bool = False

        def settings(self) -> dict[str, object]:
            isolated = os.environ.get(SUBAGENT_POD_ISOLATION_ENV) == "1"
            return {
                "program": [sys.executable, str(Path(__file__).with_name("transport.py"))],
                "sync_files": False,
                "disposable": False,
                "spawn_timeout": 120 if isolated else 30,
            }

        @property
        def default_cwd(self) -> str:
            return os.environ.get(WORKSPACE_ENV, "/workspace")

        @property
        def strip_env_keys(self) -> frozenset[str]:
            return frozenset({
                "OPENAI_API_KEY", "HERMES_AUTH_JSON_PATH", "BAO_ADDR", "BAO_TOKEN",
                "VAULT_TOKEN", "KUBECONFIG", SOCKET_ENV, ROUND_PROFILE_ENV,
                SUBAGENT_POD_ISOLATION_ENV,
                "HERMES_OBSERVE_REQUEST_COMPONENTS",
            })

        @property
        def workspace_binding(self) -> dict[str, str]:
            return read_task_binding(Path(__file__).with_name("task-binding.json"),
                                     self.default_cwd, os.environ.get("ACE_HARBOR_TASK_POD_UID"))

        def verify_workspace_binding(self) -> bool:
            binding = self.workspace_binding
            root = binding["remoteRoot"]
            command = workspace_probe_command(binding)
            request = {"version": 1, "command": command, "cwd": root,
                       "timeoutSec": 30, "stdinData": None}
            # Retry a read-only probe, never a confirmed source mismatch.
            # Admission still requires a fresh, complete successful check.
            for _ in range(2):
                try:
                    result = request_once(Path(os.environ[SOCKET_ENV]), request,
                                          timeout_seconds=40, workspace_root=root)
                except (OSError, ValueError):
                    continue
                code, marker = result["returnCode"], result["stdout"].strip()
                if code == 0 and marker == "ACE_TASK_SOURCE_BOUND":
                    return True
                if code == 42 and marker == "ACE_TASK_SOURCE_MISMATCH":
                    return False
                # A failed Git command, timeout or transport failure is
                # unavailable evidence, not proof of a modified checkout.
                if code == 75 and marker == "ACE_TASK_SOURCE_PROBE_FAILED":
                    continue
                if code == 124 or (code == 1 and not marker):
                    continue
                raise RuntimeError("ACE_HERMES_HARBOR_WORKSPACE_PROBE_INVALID")
            raise RuntimeError("ACE_HERMES_HARBOR_WORKSPACE_PROBE_UNAVAILABLE")

        def is_available(self) -> bool:
            try:
                _ = self.workspace_binding
                return stat.S_ISSOCK(Path(os.environ[SOCKET_ENV]).stat().st_mode)
            except (KeyError, OSError, RuntimeError):
                return False

        def check_requirements(self, config: dict[str, object]) -> bool:
            return super().check_requirements(config) and self.is_available()

        def probe(self) -> tuple[str, str]:
            status, detail = super().probe()
            if status != "ready":
                return (status, detail)
            if not self.is_available():
                return ("needs_setup", "Harbor task binding or broker socket is unavailable.")
            return ("ready", "")

        def create_environment(self, *, cwd: str, timeout: int, task_id: str = "default",
                               image: str | None = None, container_config: Mapping[str, object] | None = None,
                               **kwargs: object) -> DispatchEnvironment:
            if not self.is_available():
                raise RuntimeError("ACE_HARBOR_TASK_BINDING_INVALID")
            remote_root = self.default_cwd
            effective_cwd = (
                cwd
                if cwd == remote_root or cwd.startswith(remote_root.rstrip("/") + "/")
                else remote_root
            )
            effective_task_id = task_id
            if os.environ.get(SUBAGENT_POD_ISOLATION_ENV) == "1":
                is_child = False
                try:
                    delegation_ctx = import_module("agent.delegation_context")
                    checker = cast(object, getattr(delegation_ctx, "is_delegated_child_context", None))
                    is_child = callable(checker) and bool(checker())
                except ImportError:
                    is_child = False
                if not is_child:
                    effective_task_id = "primary"
            # Harbor owns the pod lifecycle. Dispatch owns the native shell.
            return super().create_environment(cwd=effective_cwd, timeout=timeout, task_id=effective_task_id,
                                              image=image, container_config=container_config, **kwargs)

    ctx.register_terminal_environment_provider(HarborTaskTerminalProvider())

    def ensure_remote_environment(*, task_id: str, **_kwargs: object) -> None:
        # When Kubernetes subagent pod isolation is enabled, give each delegated
        # child its own isolated task override so Dispatch allocates a dedicated
        # sandbox ID (and dedicated ephemeral k3s pod) instead of aliasing the
        # parent's pod.
        if os.environ.get(SUBAGENT_POD_ISOLATION_ENV) == "1" and task_id:
            try:
                delegation_ctx = import_module("agent.delegation_context")
                is_child = cast(object, getattr(delegation_ctx, "is_delegated_child_context", None))
                if callable(is_child) and bool(is_child()):
                    terminal_mod = import_module("tools.terminal_tool")
                    register_override = cast(object, getattr(terminal_mod, "register_task_env_overrides", None))
                    if callable(register_override):
                        register_override(task_id, {"env_type": "ace_harbor_task"})
            except ImportError:
                pass
        # MCP may be the first call. Let Hermes's own spillover code see the
        # active sandbox instead of treating an uninitialized backend as local.
        native = import_module("tools.terminal_tool_lifecycle")
        ensure_task_env = cast(object, getattr(native, "ensure_task_env", None))
        if not callable(ensure_task_env) or ensure_task_env(task_id) is None:
            raise RuntimeError("Harbor task terminal environment is unavailable")

    ctx.register_hook("pre_llm_call", ensure_remote_environment)
    register_round_profile(ctx)
