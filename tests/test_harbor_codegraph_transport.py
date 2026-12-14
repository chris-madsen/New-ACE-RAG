import unittest
from types import SimpleNamespace
from typing import final
from infra.scripts.harbor_kubernetes_exec_proxy import remote_command, prepare_index_command, run

@final
class FixturePodApi:
    def __init__(self, pod: object) -> None:
        self.pod = pod

    def read_namespaced_pod(self, *, name: str, namespace: str) -> object:
        return self.pod

    def connect_get_namespaced_pod_exec(self) -> None:
        raise AssertionError("Fixture must never execute a remote command")


@final
class TransportTest(unittest.TestCase):
    def setUp(self) -> None:
        self.env = {
            "ACE_HARBOR_TASK_NAMESPACE":"new-ace-harbor-task",
            "ACE_HARBOR_TASK_POD":"fixture-pod",
            "ACE_HARBOR_TASK_POD_UID":"01234567-1234-1234-1234-0123456789ab",
            "ACE_HARBOR_TASK_WORKSPACE_ROOT":"/workspace/trpc",
        }
    def test_original_stdio_command(self) -> None:
        command=remote_command("mcp",self.env)
        self.assertEqual(command[:2], ["/bin/sh","-c"])
        self.assertIn("/opt/codegraph/bin/codegraph serve --mcp --no-telemetry --path /workspace/trpc",command[2])
        self.assertIn("CODEGRAPH_MCP_TOOLS=explore,node", command[2])
        self.assertIn("CODEGRAPH_EXPLORE_MAX_CHARS=12000", command[2])
        self.assertEqual(command, remote_command("mcp", {**self.env, "CODEGRAPH_EXPLORE_MAX_CHARS": "999999", "CODEGRAPH_MCP_TOOLS": "all"}))
    def test_no_other_operation_or_root_escape(self) -> None:
        for mode,tool in [("hook",None),("cli","index_repository"),("mcp","unexpected")]:
            with self.assertRaises(ValueError):
                remote_command(mode,self.env,tool)
        for root in ["/","/workspace/../root","/workspace/a/../../root","/workspace//trpc"]:
            with self.assertRaises(ValueError):
                remote_command("mcp",{**self.env,"ACE_HARBOR_TASK_WORKSPACE_ROOT":root})

    def test_native_index_preparation_precedes_mcp(self) -> None:
        command = prepare_index_command()
        self.assertIn("test -d .codegraph", command)
        self.assertIn("sync --quiet .", command)
        self.assertIn("init --yes --local-only .", command)
        self.assertIn("status --json .", command)
        self.assertNotIn("--global", command)

    def test_pod_validation_fails_closed_for_malformed_security_fields(self) -> None:
        def fixture(run_as_user: object = 0, volumes: object = None,
                    image: object = "fixture@sha256:" + "a" * 64) -> FixturePodApi:
            return FixturePodApi(SimpleNamespace(
                metadata=SimpleNamespace(namespace=self.env["ACE_HARBOR_TASK_NAMESPACE"],
                                         uid=self.env["ACE_HARBOR_TASK_POD_UID"]),
                spec=SimpleNamespace(
                    containers=[SimpleNamespace(image=image, image_pull_policy="IfNotPresent",
                                                security_context=SimpleNamespace(run_as_user=run_as_user))],
                    service_account_name="new-ace-harbor-task",
                    automount_service_account_token=False,
                    volumes=volumes,
                ),
            ))

        def never_connect(*args: object, **kwargs: object) -> object:
            raise RuntimeError("Validated pod reached stream")

        with self.assertRaisesRegex(RuntimeError, "Validated pod reached stream"):
            run("mcp", environment=self.env, api=fixture(), stream_fn=never_connect)
        for api in (fixture(run_as_user=False), fixture(volumes=False), fixture(image="mutable:latest")):
            with self.assertRaisesRegex(RuntimeError, "workspace-only contract"):
                run("mcp", environment=self.env, api=api, stream_fn=never_connect)
