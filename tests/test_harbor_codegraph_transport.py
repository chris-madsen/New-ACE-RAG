import io
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import patch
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
        self.assertIn("status --strict --json .", command)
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
        for api in (fixture(run_as_user=10001), fixture(run_as_user=False), fixture(volumes=False), fixture(image="mutable:latest")):
            with self.assertRaisesRegex(RuntimeError, "workspace-only contract"):
                run("mcp", environment=self.env, api=api, stream_fn=never_connect)

    def _valid_pod_api(self, **spec_overrides: object) -> FixturePodApi:
        spec_fields: dict[str, object] = {
            "containers": [SimpleNamespace(image="fixture@sha256:" + "a" * 64,
                                           image_pull_policy="IfNotPresent",
                                           security_context=SimpleNamespace(run_as_user=0))],
            "service_account_name": "new-ace-harbor-task",
            "automount_service_account_token": False,
            "volumes": None,
        }
        spec_fields.update(spec_overrides)
        return FixturePodApi(SimpleNamespace(
            metadata=SimpleNamespace(namespace=self.env["ACE_HARBOR_TASK_NAMESPACE"],
                                     uid=self.env["ACE_HARBOR_TASK_POD_UID"]),
            spec=SimpleNamespace(**spec_fields),
        ))

    def test_pod_validation_rejects_host_namespaces_and_extra_containers(self) -> None:
        def never_connect(*args: object, **kwargs: object) -> object:
            raise RuntimeError("Validated pod reached stream")

        for overrides in (
            {"host_network": True},
            {"host_pid": True},
            {"host_ipc": True},
            {"init_containers": [SimpleNamespace(image="evil:latest")]},
            {"ephemeral_containers": [SimpleNamespace(image="debug:latest")]},
        ):
            with self.subTest(overrides=overrides), self.assertRaisesRegex(RuntimeError, "workspace-only contract"):
                run("mcp", environment=self.env, api=self._valid_pod_api(**overrides), stream_fn=never_connect)

    def test_mcp_stream_reassembles_continuation_frames_replies_ping_and_exits_zero_on_eof(self) -> None:
        @final
        class FakeSocket:
            def __init__(self) -> None:
                self.frames = [
                    (2, SimpleNamespace(data=b"\x01hello ", fin=0)),
                    (9, SimpleNamespace(data=b"ping-body", fin=1)),
                    (0, SimpleNamespace(data=b"world\n", fin=1)),
                ]
                self.pongs: list[bytes] = []
                self.sock = SimpleNamespace(pending=lambda: len(self.frames))

            def recv_data_frame(self, _control_frame: bool) -> tuple[int, object]:
                return self.frames.pop(0)

            def pong(self, payload: bytes) -> None:
                self.pongs.append(payload)

        @final
        class FakeWs:
            def __init__(self) -> None:
                self.sock = FakeSocket()
                self._connected = True
                self._channels: dict[int, bytes] = {}
                self._all = io.BytesIO()
                self.received: list[bytes] = []

            def is_open(self) -> bool:
                return self._connected

            def update(self, *, timeout: float) -> None:
                return

            def write_stdin(self, data: bytes) -> None:
                self.received.append(data)

            def read_stdout(self, *, timeout: float) -> object:
                return self._channels.pop(1, b"")

            def read_stderr(self, *, timeout: float) -> object:
                return b""

            def close(self) -> None:
                self._connected = False

            @property
            def returncode(self) -> object:
                return None

        fake_sdk = SimpleNamespace(STDOUT_CHANNEL=1, STDERR_CHANNEL=2)
        fake_ws_mod = SimpleNamespace(ABNF=SimpleNamespace(
            OPCODE_CONT=0, OPCODE_TEXT=1, OPCODE_BINARY=2, OPCODE_CLOSE=8, OPCODE_PING=9,
        ))
        ws = FakeWs()

        def fake_import(name: str) -> object:
            if name == "kubernetes.stream.ws_client":
                return fake_sdk
            if name == "websocket":
                return fake_ws_mod
            raise ImportError(name)

        @final
        class BufferStream:
            def __init__(self, data: bytes = b"") -> None:
                self.buffer = io.BytesIO(data)

        stdin_stream = BufferStream(b'{"id":1}\n')
        stdout_stream = BufferStream()
        stderr_stream = BufferStream()

        @final
        class ValidExecApi:
            def __init__(self, pod: object) -> None:
                self.pod = pod

            def read_namespaced_pod(self, *, name: str, namespace: str) -> object:
                return self.pod

            def connect_get_namespaced_pod_exec(self) -> None:
                return None

        api = ValidExecApi(self._valid_pod_api().pod)
        def open_stream(*_args: object, **_kwargs: object) -> object:
            return ws
        with (
            patch("infra.scripts.harbor_kubernetes_exec_proxy.import_module", side_effect=fake_import),
            patch.object(sys, "stdin", stdin_stream),
            patch.object(sys, "stdout", stdout_stream),
            patch.object(sys, "stderr", stderr_stream),
        ):
            code = run("mcp", environment=self.env, api=api, stream_fn=open_stream)
        self.assertEqual(code, 0)
        self.assertEqual(ws.received, [b'{"id":1}\n'])
        self.assertEqual(stdout_stream.buffer.getvalue(), b"hello world\n")
        self.assertEqual(ws.sock.pongs, [b"ping-body"])

    def test_mcp_stream_waits_for_delayed_response_after_stdin_eof(self) -> None:
        @final
        class DelayedWs:
            def __init__(self) -> None:
                self.sock = SimpleNamespace(sock=SimpleNamespace(pending=None))
                self._connected = True
                self._polls = 0
                self._pending_out = b""
                self.received: list[bytes] = []

            def is_open(self) -> bool:
                return self._connected

            def update(self, *, timeout: float) -> None:
                self._polls += 1
                if self._polls == 3:
                    self._pending_out = b'{"jsonrpc":"2.0","id":1,"result":{}}\n'

            def write_stdin(self, data: bytes) -> None:
                self.received.append(data)

            def read_stdout(self, *, timeout: float) -> object:
                data, self._pending_out = self._pending_out, b""
                return data

            def read_stderr(self, *, timeout: float) -> object:
                return b""

            def close(self) -> None:
                self._connected = False

            @property
            def returncode(self) -> object:
                return None

        @final
        class BufferStream:
            def __init__(self, data: bytes = b"") -> None:
                self.buffer = io.BytesIO(data)

        @final
        class ValidExecApi:
            def __init__(self, pod: object) -> None:
                self.pod = pod

            def read_namespaced_pod(self, *, name: str, namespace: str) -> object:
                return self.pod

            def connect_get_namespaced_pod_exec(self) -> None:
                return None

        ws = DelayedWs()
        stdin_stream = BufferStream(b'{"id":1}\n')
        stdout_stream = BufferStream()
        stderr_stream = BufferStream()
        with (
            patch.object(sys, "stdin", stdin_stream),
            patch.object(sys, "stdout", stdout_stream),
            patch.object(sys, "stderr", stderr_stream),
        ):
            code = run("mcp", environment=self.env, api=ValidExecApi(self._valid_pod_api().pod), stream_fn=lambda *_a, **_k: ws)
        self.assertEqual(code, 0)
        self.assertEqual(stdout_stream.buffer.getvalue(), b'{"jsonrpc":"2.0","id":1,"result":{}}\n')

    def test_host_mode_loads_kubeconfig_when_not_in_cluster(self) -> None:
        from infra.scripts.harbor_kubernetes_exec_proxy import load_kubernetes_config

        calls: list[tuple[str, str | None]] = []

        @final
        class FakeKubeConfig:
            def load_incluster_config(self) -> None:
                calls.append(("incluster", None))

            def load_kube_config(self, *, config_file: str | None = None) -> None:
                calls.append(("kubeconfig", config_file))

        with patch(
            "infra.scripts.harbor_kubernetes_exec_proxy.import_module",
            return_value=FakeKubeConfig(),
        ):
            load_kubernetes_config({
                "KUBERNETES_SERVICE_HOST": "10.43.0.1",
                "KUBERNETES_SERVICE_PORT": "443",
            })
            load_kubernetes_config({"KUBECONFIG": "/home/user/.kube/config"})
            load_kubernetes_config({})

        self.assertEqual(
            calls,
            [
                ("incluster", None),
                ("kubeconfig", "/home/user/.kube/config"),
                ("kubeconfig", None),
            ],
        )
