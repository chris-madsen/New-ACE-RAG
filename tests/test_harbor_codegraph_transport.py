import unittest
from infra.scripts.harbor_kubernetes_exec_proxy import remote_command, prepare_index_command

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
