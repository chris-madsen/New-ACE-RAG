"""Isolated ephemeral Kubernetes pod pool for parallel Hermes subagents.

The primary sandbox binds to Harbor's main task pod; Harbor retains sole
ownership of its lifecycle. Additional sandboxes created by delegated Hermes
subagents each receive an isolated ephemeral pod in the same deny-all task
namespace, cloned from the primary pod's digest-pinned workspace contract and
deleted on sandbox teardown or broker close.
"""
from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass
import re
import time
from typing import Protocol, cast, final, runtime_checkable

from .harbor_kubernetes_exec_proxy import validate_pod_object

_SANDBOX_RE = re.compile(r"hermes-[a-f0-9]{16}\Z")
_DIGEST_IMAGE_RE = re.compile(r".+@sha256:[a-f0-9]{64}\Z")


@runtime_checkable
class SubagentPodApi(Protocol):
    def read_namespaced_pod(self, *, name: str, namespace: str) -> object: ...
    def create_namespaced_pod(self, *, namespace: str, body: object) -> object: ...
    def delete_namespaced_pod(
        self, *, name: str, namespace: str, grace_period_seconds: int = 0
    ) -> object: ...


@dataclass(frozen=True, slots=True)
class BoundPod:
    namespace: str
    pod: str
    uid: str
    is_primary: bool


def _attr(value: object, name: str) -> object:
    return cast(object, getattr(value, name, None))


def _status_code(error: BaseException) -> int | None:
    status = _attr(error, "status")
    return status if type(status) is int else None


def _string_mapping(value: object) -> dict[str, str]:
    if not isinstance(value, dict):
        return {}
    result: dict[str, str] = {}
    for key, item in cast(dict[object, object], value).items():
        if isinstance(key, str) and isinstance(item, str):
            result[key] = item
    return result


def subagent_pod_name(primary_pod_name: str, sandbox_id: str) -> str:
    """Return a deterministic RFC-1123 pod name (<= 63 chars) for a child sandbox."""
    if _SANDBOX_RE.fullmatch(sandbox_id) is None:
        raise ValueError("Invalid subagent sandbox identity")
    sanitized = re.sub(r"[^a-z0-9-]+", "-", primary_pod_name.lower()).strip("-")
    if not sanitized:
        sanitized = "harbor-task"
    max_prefix = 63 - 1 - len(sandbox_id)
    prefix = sanitized[:max_prefix].rstrip("-") or "task"
    return f"{prefix}-{sandbox_id}"


def build_subagent_pod_manifest(
    primary_pod: object,
    namespace: str,
    primary_pod_name: str,
    sandbox_id: str,
    *,
    workspace_root: str = "/workspace",
) -> dict[str, object]:
    """Pure builder: clone the primary task pod's pinned workspace-only contract."""
    pod_name = subagent_pod_name(primary_pod_name, sandbox_id)
    metadata = _attr(primary_pod, "metadata")
    spec = _attr(primary_pod, "spec")
    raw_containers = _attr(spec, "containers")
    containers = (
        cast(list[object], raw_containers) if isinstance(raw_containers, list) else []
    )
    if len(containers) != 1:
        raise ValueError("Primary task pod must define exactly one container")
    container = containers[0]
    image = _attr(container, "image")
    if not isinstance(image, str) or _DIGEST_IMAGE_RE.fullmatch(image) is None:
        raise ValueError("Primary task pod image must be digest-pinned")
    pull_policy = _attr(container, "image_pull_policy")
    if pull_policy not in ("Never", "IfNotPresent"):
        pull_policy = "IfNotPresent"

    resources_spec: dict[str, object] = {}
    raw_resources = _attr(container, "resources")
    requests = _string_mapping(_attr(raw_resources, "requests"))
    limits = _string_mapping(_attr(raw_resources, "limits"))
    if requests:
        resources_spec["requests"] = requests
    if limits:
        resources_spec["limits"] = limits

    raw_pull_secrets = _attr(spec, "image_pull_secrets")
    pull_secrets: list[dict[str, str]] = []
    if isinstance(raw_pull_secrets, list):
        for secret in cast(list[object], raw_pull_secrets):
            secret_name = _attr(secret, "name")
            if isinstance(secret_name, str) and secret_name:
                pull_secrets.append({"name": secret_name})

    labels = _string_mapping(_attr(metadata, "labels"))
    labels.update({
        "ace-harbor-role": "subagent",
        "ace-harbor-sandbox": sandbox_id,
    })

    container_spec: dict[str, object] = {
        "name": "main",
        "image": image,
        "imagePullPolicy": pull_policy,
        "command": ["sleep", "infinity"],
        "workingDir": workspace_root,
        "securityContext": {
            "runAsUser": 0,
            "runAsGroup": 0,
        },
    }
    if resources_spec:
        container_spec["resources"] = resources_spec

    pod_spec: dict[str, object] = {
        "serviceAccountName": "new-ace-harbor-task",
        "automountServiceAccountToken": False,
        "restartPolicy": "Never",
        "hostNetwork": False,
        "hostPID": False,
        "hostIPC": False,
        "containers": [container_spec],
    }
    if pull_secrets:
        pod_spec["imagePullSecrets"] = pull_secrets

    node_selector = _string_mapping(_attr(spec, "node_selector"))
    if node_selector:
        pod_spec["nodeSelector"] = node_selector

    return {
        "apiVersion": "v1",
        "kind": "Pod",
        "metadata": {
            "name": pod_name,
            "namespace": namespace,
            "labels": labels,
        },
        "spec": pod_spec,
    }


@final
class KubernetesSubagentPodPool:
    """Route primary sandbox to Harbor's pod and child sandboxes to isolated k3s pods."""

    def __init__(
        self,
        api: object,
        primary_identity: Mapping[str, object],
        execute_in_pod: Callable[
            [Mapping[str, object], str, str, float, bytes | None],
            Awaitable[object],
        ],
        *,
        workspace_root: str = "/workspace",
        max_subagent_pods: int = 4,
        poll_interval_seconds: float = 0.25,
        on_child_ready: Callable[[Mapping[str, object]], Awaitable[None]] | None = None,
    ) -> None:
        if not isinstance(api, SubagentPodApi):
            raise TypeError("Kubernetes subagent pod API is unavailable")
        namespace = primary_identity.get("namespace")
        pod_name = primary_identity.get("pod")
        pod_uid = primary_identity.get("uid")
        if (
            not isinstance(namespace, str)
            or not namespace
            or not isinstance(pod_name, str)
            or not pod_name
            or not isinstance(pod_uid, str)
            or not pod_uid
        ):
            raise ValueError("Primary Harbor task identity is malformed")
        if type(max_subagent_pods) is not int or max_subagent_pods < 1 or max_subagent_pods > 16:
            raise ValueError("Subagent pod limit must be between 1 and 16")
        self._api: SubagentPodApi = api
        self._primary_identity: dict[str, object] = dict(primary_identity)
        self._primary = BoundPod(
            namespace=namespace, pod=pod_name, uid=pod_uid, is_primary=True
        )
        self._execute_in_pod = execute_in_pod
        self._workspace_root = workspace_root
        self._max_subagent_pods = max_subagent_pods
        self._poll_interval_seconds = poll_interval_seconds
        self._on_child_ready = on_child_ready
        self._primary_sandbox: str | None = None
        self._sandboxes: dict[str, BoundPod] = {}
        self._locks: dict[str, asyncio.Lock] = {}
        self._guard = asyncio.Lock()
        self._closed = False

    def _sandbox_lock(self, sandbox: str) -> asyncio.Lock:
        lock = self._locks.get(sandbox)
        if lock is None:
            lock = asyncio.Lock()
            self._locks[sandbox] = lock
        return lock

    async def spawn(self, sandbox: str, timeout: float) -> dict[str, object]:
        if _SANDBOX_RE.fullmatch(sandbox) is None:
            raise ValueError("Invalid subagent sandbox identity")
        async with self._guard:
            if self._closed:
                raise RuntimeError("Subagent pod pool is closed")
            if sandbox in self._sandboxes:
                return {"stdout": "", "stderr": "", "return_code": 0}
            if self._primary_sandbox is None:
                self._primary_sandbox = sandbox
                self._sandboxes[sandbox] = self._primary
                return {"stdout": "", "stderr": "", "return_code": 0}
            child_count = sum(1 for item in self._sandboxes.values() if not item.is_primary)
            if child_count >= self._max_subagent_pods:
                return {
                    "stdout": "",
                    "stderr": "subagent pod limit reached",
                    "return_code": 1,
                }
            lock = self._sandbox_lock(sandbox)

        async with lock:
            if sandbox in self._sandboxes:
                return {"stdout": "", "stderr": "", "return_code": 0}
            bound = await self._create_child_pod(sandbox, timeout)
            async with self._guard:
                if self._closed:
                    await self._delete_pod_best_effort(bound)
                    raise RuntimeError("Subagent pod pool closed during spawn")
                self._sandboxes[sandbox] = bound
            return {"stdout": "", "stderr": "", "return_code": 0}

    async def _create_child_pod(self, sandbox: str, timeout: float) -> BoundPod:
        primary_pod = await asyncio.to_thread(
            self._api.read_namespaced_pod,
            name=self._primary.pod,
            namespace=self._primary.namespace,
        )
        validate_pod_object(primary_pod, self._primary.namespace, self._primary.uid)
        manifest = build_subagent_pod_manifest(
            primary_pod,
            self._primary.namespace,
            self._primary.pod,
            sandbox,
            workspace_root=self._workspace_root,
        )
        meta = cast(dict[str, object], manifest["metadata"])
        child_name = cast(str, meta["name"])
        created = await asyncio.to_thread(
            self._api.create_namespaced_pod,
            namespace=self._primary.namespace,
            body=manifest,
        )
        child_uid = _attr(_attr(created, "metadata"), "uid")
        if not isinstance(child_uid, str) or not child_uid:
            raise RuntimeError("Subagent pod UID is unavailable")
        bound = BoundPod(
            namespace=self._primary.namespace,
            pod=child_name,
            uid=child_uid,
            is_primary=False,
        )
        deadline = time.monotonic() + max(5.0, timeout)
        try:
            while True:
                pod = await asyncio.to_thread(
                    self._api.read_namespaced_pod,
                    name=child_name,
                    namespace=self._primary.namespace,
                )
                validate_pod_object(pod, self._primary.namespace, child_uid)
                phase = _attr(_attr(pod, "status"), "phase")
                if phase == "Running":
                    if self._on_child_ready is not None:
                        child_identity: dict[str, object] = {
                            **self._primary_identity,
                            "namespace": bound.namespace,
                            "pod": bound.pod,
                            "uid": bound.uid,
                        }
                        await self._on_child_ready(child_identity)
                    return bound
                if phase in ("Failed", "Succeeded"):
                    raise RuntimeError(f"Subagent pod terminated during startup ({phase})")
                if time.monotonic() >= deadline:
                    raise TimeoutError("Timed out waiting for isolated subagent pod")
                await asyncio.sleep(self._poll_interval_seconds)
        except BaseException:
            await self._delete_pod_best_effort(bound)
            raise

    async def execute(
        self,
        sandbox: str,
        command: str,
        cwd: str,
        timeout: float,
        stdin_data: bytes | None,
    ) -> object:
        bound = self._sandboxes.get(sandbox)
        if bound is None:
            spawn_result = await self.spawn(sandbox, min(timeout, 120.0))
            if spawn_result["return_code"] != 0:
                return spawn_result
            bound = self._sandboxes[sandbox]
        identity: dict[str, object] = {
            **self._primary_identity,
            "namespace": bound.namespace,
            "pod": bound.pod,
            "uid": bound.uid,
        }
        return await self._execute_in_pod(identity, command, cwd, timeout, stdin_data)

    async def delete(self, sandbox: str, timeout: float) -> dict[str, object]:
        del timeout
        async with self._guard:
            bound = self._sandboxes.get(sandbox)
            if bound is None or bound.is_primary:
                # Harbor owns the primary task pod lifecycle.
                return {"stdout": "", "stderr": "", "return_code": 0}
            self._sandboxes.pop(sandbox, None)
            self._locks.pop(sandbox, None)
        await self._delete_pod_best_effort(bound)
        return {"stdout": "", "stderr": "", "return_code": 0}

    async def _delete_pod_best_effort(self, bound: BoundPod) -> None:
        if bound.is_primary:
            return
        try:
            await asyncio.to_thread(
                self._api.delete_namespaced_pod,
                name=bound.pod,
                namespace=bound.namespace,
                grace_period_seconds=0,
            )
        except Exception as error:
            if _status_code(error) != 404:
                return

    async def close(self) -> None:
        async with self._guard:
            self._closed = True
            children = [
                bound for bound in self._sandboxes.values() if not bound.is_primary
            ]
            self._sandboxes = {
                key: bound
                for key, bound in self._sandboxes.items()
                if bound.is_primary
            }
            self._locks.clear()
        if children:
            await asyncio.gather(
                *(self._delete_pod_best_effort(bound) for bound in children),
                return_exceptions=True,
            )
