"""Tests for isolated ephemeral Kubernetes subagent pods."""
from __future__ import annotations

import asyncio
from collections.abc import Mapping
from types import SimpleNamespace
import unittest
from typing import cast, final

from infra.scripts.harbor_subagent_pods import (
    KubernetesSubagentPodPool,
    build_subagent_pod_manifest,
    subagent_pod_name,
)

DIGEST_IMAGE = "ghcr.io/chris-madsen/new-ace-gin-task@sha256:" + "a" * 64
PRIMARY_UID = "01234567-1234-1234-1234-0123456789ab"


def _make_pod(
    *,
    namespace: str = "ace-harbor-test",
    name: str = "task-main-pod",
    uid: str = PRIMARY_UID,
    image: str = DIGEST_IMAGE,
    phase: str = "Running",
    pull_policy: str = "IfNotPresent",
    service_account_name: str = "new-ace-harbor-task",
    automount: bool = False,
    run_as_user: int = 0,
    pull_secrets: list[object] | None = None,
    requests: dict[str, str] | None = None,
    limits: dict[str, str] | None = None,
) -> object:
    return SimpleNamespace(
        metadata=SimpleNamespace(
            namespace=namespace,
            name=name,
            uid=uid,
            labels={"ace-harbor-run": "fixture"},
        ),
        spec=SimpleNamespace(
            service_account_name=service_account_name,
            automount_service_account_token=automount,
            host_network=False,
            host_pid=False,
            host_ipc=False,
            volumes=None,
            init_containers=None,
            ephemeral_containers=None,
            image_pull_secrets=pull_secrets,
            node_selector={"kubernetes.io/os": "linux"},
            containers=[
                SimpleNamespace(
                    image=image,
                    image_pull_policy=pull_policy,
                    security_context=SimpleNamespace(run_as_user=run_as_user),
                    resources=SimpleNamespace(
                        requests=requests or {"cpu": "200m", "memory": "1Gi"},
                        limits=limits or {"ephemeral-storage": "2Gi"},
                    ),
                )
            ],
        ),
        status=SimpleNamespace(phase=phase),
    )


@final
class _PodNotFoundError(RuntimeError):
    status: int = 404


@final
class FakePodApi:
    def __init__(
        self,
        primary_pod: object,
        *,
        namespace: str = "ace-harbor-test",
        name: str = "task-main-pod",
        start_phase: str = "Running",
    ) -> None:
        self.pods: dict[tuple[str, str], object] = {(namespace, name): primary_pod}
        self.created: list[str] = []
        self.deleted: list[str] = []
        self.start_phase = start_phase
        self._counter = 0

    def read_namespaced_pod(self, *, name: str, namespace: str) -> object:
        key = (namespace, name)
        if key not in self.pods:
            raise _PodNotFoundError("not found")
        return self.pods[key]

    def create_namespaced_pod(self, *, namespace: str, body: object) -> object:
        assert isinstance(body, dict)
        manifest = cast(dict[str, object], body)
        metadata = cast(dict[str, object], manifest["metadata"])
        spec = cast(dict[str, object], manifest["spec"])
        containers = cast(list[dict[str, object]], spec["containers"])
        name = str(metadata["name"])
        self._counter += 1
        uid = f"11111111-2222-3333-4444-{self._counter:012d}"
        pod = _make_pod(
            namespace=namespace,
            name=name,
            uid=uid,
            image=str(containers[0]["image"]),
            phase=self.start_phase,
            pull_policy=str(containers[0]["imagePullPolicy"]),
        )
        self.pods[(namespace, name)] = pod
        self.created.append(name)
        return pod

    def delete_namespaced_pod(
        self, *, name: str, namespace: str, grace_period_seconds: int = 0
    ) -> object:
        self.deleted.append(name)
        self.pods.pop((namespace, name), None)
        return SimpleNamespace()


@final
class SubagentPodManifestTests(unittest.TestCase):
    def test_pod_name_is_rfc1123_and_bounded(self) -> None:
        sandbox = "hermes-0123456789abcdef"
        name = subagent_pod_name("A" * 80 + "_task", sandbox)
        self.assertLessEqual(len(name), 63)
        self.assertTrue(name.endswith(sandbox))
        with self.assertRaises(ValueError):
            subagent_pod_name("task", "bad-sandbox")

    def test_manifest_clones_pinned_workspace_contract(self) -> None:
        primary = _make_pod(pull_secrets=[SimpleNamespace(name="ace-harbor-pull")])
        manifest = build_subagent_pod_manifest(
            primary,
            "ace-harbor-test",
            "task-main-pod",
            "hermes-0123456789abcdef",
            workspace_root="/workspace/trpc",
        )
        spec = cast(dict[str, object], manifest["spec"])
        containers = cast(list[dict[str, object]], spec["containers"])
        self.assertEqual(spec["serviceAccountName"], "new-ace-harbor-task")
        self.assertIs(spec["automountServiceAccountToken"], False)
        self.assertIs(spec["hostNetwork"], False)
        self.assertEqual(spec["imagePullSecrets"], [{"name": "ace-harbor-pull"}])
        self.assertEqual(containers[0]["image"], DIGEST_IMAGE)
        self.assertEqual(containers[0]["command"], ["sleep", "infinity"])
        self.assertEqual(containers[0]["workingDir"], "/workspace/trpc")

    def test_manifest_rejects_mutable_image_tag(self) -> None:
        primary = _make_pod(image="ghcr.io/chris-madsen/new-ace-gin-task:latest")
        with self.assertRaises(ValueError):
            build_subagent_pod_manifest(
                primary, "ace-harbor-test", "task-main-pod", "hermes-0123456789abcdef"
            )


@final
class SubagentPodPoolTests(unittest.IsolatedAsyncioTestCase):
    async def test_primary_binds_to_main_pod_and_children_run_in_isolated_pods(self) -> None:
        primary = _make_pod()
        api = FakePodApi(primary)
        executed: list[tuple[str, str, str]] = []

        async def execute_in_pod(
            identity: Mapping[str, object],
            command: str,
            cwd: str,
            _timeout: float,
            _stdin: bytes | None,
        ) -> dict[str, object]:
            pod = str(identity["pod"])
            uid = str(identity["uid"])
            executed.append((pod, uid, command))
            return {"stdout": f"{pod}:{command}\n", "stderr": "", "return_code": 0}

        pool = KubernetesSubagentPodPool(
            api,
            {"namespace": "ace-harbor-test", "pod": "task-main-pod", "uid": PRIMARY_UID},
            execute_in_pod,
            workspace_root="/workspace/trpc",
            max_subagent_pods=2,
            poll_interval_seconds=0.01,
        )

        primary_sb = "hermes-aaaaaaaaaaaaaaaa"
        child_1 = "hermes-bbbbbbbbbbbbbbbb"
        child_2 = "hermes-cccccccccccccccc"
        child_3 = "hermes-dddddddddddddddd"

        self.assertEqual((await pool.spawn(primary_sb, 30))["return_code"], 0)
        self.assertEqual(api.created, [])

        # Spawn two isolated subagent pods concurrently.
        r1, r2 = await asyncio.gather(pool.spawn(child_1, 30), pool.spawn(child_2, 30))
        self.assertEqual((r1["return_code"], r2["return_code"]), (0, 0))
        self.assertEqual(len(api.created), 2)

        # Third child exceeds max_subagent_pods=2.
        r3 = await pool.spawn(child_3, 30)
        self.assertEqual(r3["return_code"], 1)
        self.assertIn("limit", str(r3["stderr"]))

        # Execute in parallel across primary and both children.
        e0, e1, e2 = await asyncio.gather(
            pool.execute(primary_sb, "pwd", "/workspace/trpc", 10, None),
            pool.execute(child_1, "echo c1", "/workspace/trpc", 10, None),
            pool.execute(child_2, "echo c2", "/workspace/trpc", 10, None),
        )
        self.assertIn("task-main-pod:pwd", str(cast(dict[str, object], e0)["stdout"]))
        self.assertIn(child_1, str(cast(dict[str, object], e1)["stdout"]))
        self.assertIn(child_2, str(cast(dict[str, object], e2)["stdout"]))

        # Deleting primary sandbox never deletes Harbor's main pod.
        await pool.delete(primary_sb, 10)
        self.assertNotIn("task-main-pod", api.deleted)

        # Deleting child_1 removes only child_1's pod.
        await pool.delete(child_1, 10)
        self.assertEqual(len(api.deleted), 1)
        self.assertTrue(api.deleted[0].endswith(child_1))

        # Closing pool cleans up remaining child_2 pod and preserves primary pod.
        await pool.close()
        self.assertEqual(len(api.deleted), 2)
        self.assertNotIn("task-main-pod", api.deleted)

    async def test_on_child_ready_callback_runs_for_each_isolated_child_pod(self) -> None:
        primary = _make_pod()
        api = FakePodApi(primary)
        hydrated: list[tuple[str, str]] = []

        async def on_ready(identity: Mapping[str, object]) -> None:
            hydrated.append((str(identity["pod"]), str(identity["uid"])))

        async def noop_exec(
            _identity: Mapping[str, object],
            _command: str,
            _cwd: str,
            _timeout: float,
            _stdin: bytes | None,
        ) -> dict[str, object]:
            return {"stdout": "", "stderr": "", "return_code": 0}

        pool = KubernetesSubagentPodPool(
            api,
            {"namespace": "ace-harbor-test", "pod": "task-main-pod", "uid": PRIMARY_UID},
            noop_exec,
            poll_interval_seconds=0.01,
            on_child_ready=on_ready,
        )
        await pool.spawn("hermes-aaaaaaaaaaaaaaaa", 30)
        self.assertEqual(hydrated, [])
        await pool.spawn("hermes-bbbbbbbbbbbbbbbb", 30)
        self.assertEqual(len(hydrated), 1)
        self.assertTrue(hydrated[0][0].endswith("hermes-bbbbbbbbbbbbbbbb"))
        await pool.close()

    async def test_failed_child_startup_cleans_up_pod(self) -> None:
        primary = _make_pod()
        api = FakePodApi(primary, start_phase="Failed")

        async def never_exec(
            _identity: Mapping[str, object],
            _command: str,
            _cwd: str,
            _timeout: float,
            _stdin: bytes | None,
        ) -> dict[str, object]:
            raise AssertionError("should not execute")

        pool = KubernetesSubagentPodPool(
            api,
            {"namespace": "ace-harbor-test", "pod": "task-main-pod", "uid": PRIMARY_UID},
            never_exec,
            poll_interval_seconds=0.01,
        )
        await pool.spawn("hermes-aaaaaaaaaaaaaaaa", 30)
        with self.assertRaisesRegex(RuntimeError, "terminated during startup"):
            await pool.spawn("hermes-bbbbbbbbbbbbbbbb", 30)
        self.assertEqual(len(api.created), 1)
        self.assertEqual(api.deleted, api.created)


if __name__ == "__main__":
    unittest.main()
