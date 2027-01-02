"""Actual Harbor adapter import and matched profile test, inside the built image."""
import asyncio
from collections.abc import Awaitable, Mapping
from importlib import import_module
import hashlib
import os
import json
from pathlib import Path
import stat
import tempfile
from typing import cast
from types import SimpleNamespace
from unittest.mock import patch


def mapping(value: object) -> dict[str, object]:
    assert isinstance(value, dict)
    result = cast(dict[object, object], value)
    assert all(isinstance(key, str) for key in result)
    return cast(dict[str, object], result)


def native_call(owner: object, name: str, *args: object, **kwargs: object) -> object:
    # Private Runner seams are intentional in this exact-image smoke test.
    method = cast(object, getattr(owner, name, None))
    assert callable(method)
    return method(*args, **kwargs)


runner_module = import_module("scripts.harbor_hermes_codex_oauth")
runner_class = cast(object, getattr(runner_module, "HermesCodexOAuth", None))
assert isinstance(runner_class, type)
runner_type = cast(type[object], runner_class)
endpoint = "https://chatgpt.com/backend-api/codex"
root = "/workspace/trpc"


def profile(codegraph_enabled: bool) -> dict[str, object]:
    raw = native_call(runner_type, "_provider_config", "model: fixture", "medium", root, codegraph_enabled=codegraph_enabled)
    assert isinstance(raw, str)
    return mapping(native_call(import_module("yaml"), "safe_load", raw))


native, graph = profile(False), profile(True)
assert native.pop("mcp_servers") == {}
servers = mapping(graph.pop("mcp_servers"))
assert set(servers) == {"codegraph"}
native_agent = mapping(native["agent"])
graph_agent = mapping(graph["agent"])
native_hint = native_agent.pop("environment_hint")
graph_hint = graph_agent.pop("environment_hint")
assert isinstance(native_hint, str) and isinstance(graph_hint, str)
assert graph_hint == native_hint
assert graph == native
assert mapping(native["model"])["base_url"] == endpoint
enabled_plugins = mapping(native["plugins"])["enabled"]
disabled_plugins = mapping(native["plugins"])["disabled"]
assert isinstance(enabled_plugins, list) and isinstance(disabled_plugins, list)
assert "ace-workspace-routing" not in enabled_plugins
assert "ace-workspace-routing" in disabled_plugins
with patch.dict(os.environ, {"ACE_AGENT_GATEWAY_BASE_URL": "http://legacy.invalid",
                             "HERMES_CODEX_BASE_URL": "http://wrong.invalid"}, clear=True):
    env = mapping(native_call(object.__new__(runner_type), "_runtime_environment"))
    assert env["HERMES_CODEX_BASE_URL"] == endpoint
    assert "ACE_AGENT_GATEWAY_BASE_URL" not in env
assert mapping(mapping(native["tools"])["tool_search"])["enabled"] == "off"
assert native_call(runner_type, "_retrieval_tool_args", False) == ["--toolsets", "terminal,file"]
assert native_call(runner_type, "_retrieval_tool_args", True) == ["--toolsets", "terminal,file,codegraph"]
assert "KUBERNETES_SERVICE_HOST" in mapping(mapping(servers["codegraph"])["env"])
server = mapping(servers["codegraph"])
assert server["timeout"] == 120
assert server["connect_timeout"] == 60
assert server["enabled"] is True
print("PASS: real Harbor adapter matched profiles; original CodeGraph stdio only in treatment")


async def check_index_setup() -> None:
    runner = object.__new__(runner_type)
    calls: list[tuple[Mapping[str, object], str, str, float, bytes | None]] = []
    task: dict[str, object] = {"uid": "fixture-pod"}
    status: dict[str, object] = {
        "initialized": True, "projectPath": root, "version": "1.6.7", "fileCount": 110,
        "nodeCount": 2669, "edgeCount": 8074, "index": {"state": "complete"},
    }

    async def execute(environment: object, observed_task: Mapping[str, object], command: str,
                      cwd: str, timeout: float, stdin_data: bytes | None) -> dict[str, object]:
        calls.append((observed_task, command, cwd, timeout, stdin_data))
        return {"return_code": 0, "stdout": json.dumps(status), "stderr": ""}

    async def prepare() -> None:
        pending = native_call(runner, "_prepare_codegraph_index", None, task, root)
        assert isinstance(pending, Awaitable)
        await cast(Awaitable[object], pending)

    with tempfile.TemporaryDirectory() as directory:
        logs = Path(directory)
        with patch.object(runner, "_execute_task_command", execute), patch.object(runner, "logs_dir", logs, create=True):
            await prepare()
            command = native_call(import_module("scripts.harbor_kubernetes_exec_proxy"), "prepare_index_command")
            assert isinstance(command, str)
            assert calls == [(task, command, root, 120, None)]
            receipt_path = logs / "codegraph-index.json"
            receipt = mapping(cast(object, json.loads(receipt_path.read_text())))
            assert receipt["taskPodUid"] == task["uid"]
            assert receipt["fileCount"] == 110
            assert receipt["workspaceRoot"] == root
            assert stat.S_IMODE(receipt_path.stat().st_mode) == 0o600
            receipt_path.unlink()
            status["projectPath"] = "/wrong-workspace"
            try:
                await prepare()
            except RuntimeError as error:
                assert str(error) == "CodeGraph task index is not bound to the task workspace"
            else:
                raise AssertionError("Wrong-workspace index was accepted")
            assert not receipt_path.exists()
            status["projectPath"] = root
            status["fileCount"] = True
            try:
                await prepare()
            except RuntimeError as error:
                assert str(error) == "CodeGraph task index contains invalid counters"
            else:
                raise AssertionError("Boolean index count was accepted")
            assert not receipt_path.exists()
            del status["fileCount"]
            for index in ({"state": "incomplete"}, {"state": "building"}, {}):
                status["index"] = index
                try:
                    await prepare()
                except RuntimeError as error:
                    assert str(error) == "CodeGraph task index is not complete"
                else:
                    raise AssertionError("Unfinished index was accepted")
                assert not receipt_path.exists()
            status["index"] = {"state": "complete"}
            await prepare()
            assert mapping(cast(object, json.loads(receipt_path.read_text())))["fileCount"] is None


asyncio.run(check_index_setup())

def check_runtime_integrity() -> None:
    revision = "9527545eb284651cfa73297a1893a90a905c0d7c"
    tree = "7ed95bd203e9610e4d58ae1654364fb09ff0196e"
    with tempfile.TemporaryDirectory() as directory:
        base = Path(directory).resolve()
        ace = base / "ace"
        hermes = base / "source"
        (ace / "hermes").mkdir(parents=True)
        hermes.mkdir()
        source = hermes / "native.py"
        source.write_bytes(b"fixture")
        pin_path = ace / "hermes/native-runtime.json"
        manifest_path = ace / "runtime-manifest.json"
        payload = ace / "adapter.py"
        payload.write_bytes(b"trusted adapter")
        pin: dict[str, object] = {
            "hermesRevision": revision,
            "hermesTree": tree,
            "sourceSha256": {"native.py": hashlib.sha256(source.read_bytes()).hexdigest()},
        }

        def manifest(**overrides: object) -> None:
            pin_path.write_text(json.dumps(pin))
            files = {str(path.relative_to(ace)): hashlib.sha256(path.read_bytes()).hexdigest()
                     for path in ace.rglob("*") if path.is_file() and path != manifest_path}
            manifest_path.write_text(json.dumps({"schemaVersion": 3, "hermesRevision": revision,
                                                 "files": files, **overrides}))

        def verify() -> None:
            native_call(runner_module, "_verify_runtime_payload", ace, hermes)

        def rejected() -> None:
            try:
                verify()
            except RuntimeError as error:
                assert str(error) == "Harbor Runner runtime manifest does not match its pinned payload"
            else:
                raise AssertionError("Invalid runtime receipt was accepted")

        manifest()
        verify()
        payload.write_bytes(b"tampered adapter")
        rejected()
        payload.write_bytes(b"trusted adapter")
        manifest(schemaVersion=3.0)
        rejected()
        manifest(files={"adapter.py": True})
        rejected()
        manifest()
        extra = ace / "unlisted.py"
        extra.write_text("extra")
        rejected()
        extra.unlink()
        original_hashes = pin["sourceSha256"]
        pin["sourceSha256"] = {}
        manifest()
        rejected()
        pin["sourceSha256"] = {"../outside.py": "0" * 64}
        manifest()
        rejected()
        pin["sourceSha256"] = original_hashes
        source.unlink()
        outside = base / "outside.py"
        outside.write_bytes(b"fixture")
        source.symlink_to(outside)
        manifest()
        rejected()
        source.unlink()
        source.write_bytes(b"fixture")
        verify()
        manifest_path.unlink()
        outside.write_text("{}")
        manifest_path.symlink_to(outside)
        rejected()

    info: dict[str, object] = {"dirty": False, "commit": revision, "base_version": "1.2.3", "distance": 0}
    assert native_call(runner_module, "_runtime_version_matches", info, "1.2.3") is True
    assert native_call(runner_module, "_runtime_version_matches", info, "v0.22.4") is True
    assert native_call(runner_module, "_runtime_version_matches", info, revision) is True
    info["distance"] = False
    assert native_call(runner_module, "_runtime_version_matches", info, "1.2.3") is False
    info["dirty"] = 0
    assert native_call(runner_module, "_runtime_version_matches", info, revision) is False
    print("PASS: real Runner integrity and version receipt boundaries")


check_runtime_integrity()

async def native_async(owner: object, name: str, *args: object) -> object:
    pending = native_call(owner, name, *args)
    assert isinstance(pending, Awaitable)
    return await cast(Awaitable[object], pending)


async def check_native_task_execution() -> None:
    env_class = cast(object, getattr(import_module("harbor.environments.kubernetes"), "KubernetesEnvironment", None))
    assert isinstance(env_class, type)
    environment_type = cast(type[object], env_class)
    environment = object.__new__(environment_type)
    runner = object.__new__(runner_type)
    sdk = import_module("kubernetes.client")
    configuration = native_call(sdk, "Configuration")
    task_client = native_call(sdk, "ApiClient", configuration=configuration)
    command_client = native_call(sdk, "ApiClient", configuration=configuration)
    task_api = native_call(sdk, "CoreV1Api", api_client=task_client)
    command_api = native_call(sdk, "CoreV1Api", api_client=command_client)
    metadata = SimpleNamespace(uid="fixture-uid", namespace="fixture-ns")
    pod = SimpleNamespace(metadata=metadata, spec=SimpleNamespace(
        service_account_name="new-ace-harbor-task", automount_service_account_token=False,
        containers=[SimpleNamespace(image="fixture@sha256:" + "a" * 64, image_pull_policy="Never",
                                    security_context=SimpleNamespace(run_as_user=0))], volumes=None))
    acquired: list[object] = []
    released: list[object] = []
    calls: list[str] = []
    uploaded: list[bytes] = []
    result = native_call(import_module("harbor.environments.base"), "ExecResult",
                         stdout="ok", return_code=0)

    def read_pod(*, name: str, namespace: str) -> object:
        assert name == "fixture-pod" and namespace == "fixture-ns"
        return pod

    async def acquire(owner: object) -> object:
        assert owner is environment
        acquired.append(owner)
        return command_api

    async def release(owner: object) -> None:
        assert owner is not environment and cast(object, getattr(owner, "_core_api", None)) is command_api
        released.append(owner)

    async def execute(owner: object, *, command: str, cwd: str, timeout_sec: int) -> object:
        assert owner is not environment and cast(object, getattr(owner, "_core_api", None)) is command_api
        expected_cwd = "/tmp" if command.startswith("rm -f -- ") else root
        assert cwd == expected_cwd and timeout_sec == 2
        calls.append(command)
        return result

    async def upload(owner: object, source_path: Path, target_path: str) -> None:
        assert owner is not environment and cast(object, getattr(owner, "_core_api", None)) is command_api
        assert target_path.endswith("/input") and stat.S_IMODE(source_path.stat().st_mode) == 0o600
        uploaded.append(source_path.read_bytes())

    try:
        with (patch.object(environment, "_compose_mode", False, create=True),
              patch.object(environment, "_core_api", task_api, create=True),
              patch.object(environment, "namespace", "fixture-ns", create=True),
              patch.object(environment, "pod_name", "fixture-pod", create=True),
              patch.object(environment_type, "_acquire_client", acquire),
              patch.object(environment_type, "_release_client", release),
              patch.object(environment_type, "exec", execute),
              patch.object(environment_type, "upload_file", upload),
              patch.object(task_api, "read_namespaced_pod", read_pod),
              patch.object(command_api, "read_namespaced_pod", read_pod)):
            identity = mapping(await native_async(runner, "_task_identity", environment))
            assert identity["api"] is task_api and identity["uid"] == "fixture-uid"
            observed = await native_async(runner, "_execute_task_command", environment, identity,
                                          "cat", root, 1.2, b"tiny")
            assert observed == {"return_code": 0, "stdout": "ok", "stderr": ""}
            assert len(acquired) == len(released) == 1
            assert len(calls) == 1 and "base64 -d" in calls[0]
            large = b"x" * 32769
            await native_async(runner, "_execute_task_command", environment, identity,
                               "cat", root, 1.2, large)
            assert uploaded == [large]
            assert len(calls) == 4 and calls[1].startswith("mkdir -m 700") and calls[-1].startswith("rm -f --")
            assert len(acquired) == len(released) == 2
            metadata.uid = "replaced"
            try:
                await native_async(runner, "_execute_task_command", environment, identity, "cat", root, 1.2, None)
            except RuntimeError as error:
                assert str(error) == "Harbor task pod was replaced during trusted execution"
            else:
                raise AssertionError("Replacement pod accepted")
            assert len(calls) == 4 and len(acquired) == len(released) == 3
            assert cast(object, getattr(environment, "_core_api", None)) is task_api
            with patch.dict(os.environ, {"ACE_HARBOR_OPENBAO_ADDR": "http://127.0.0.1:8200",
                                         "ACE_HARBOR_OPENBAO_ROLE": "fixture",
                                         "ACE_HARBOR_TRUSTED_NAMESPACE": "fixture-ns"}, clear=True):
                session = native_call(runner, "_openbao_session", "fixture-uid", task_api)
                lease = cast(object, getattr(session, "lease", None))
                lease_api = cast(object, getattr(lease, "api", None))
                lease_client = cast(object, getattr(lease_api, "api_client", None))
                assert lease_client is not None and lease_client is not task_client
                native_call(lease_client, "close")
    finally:
        native_call(task_client, "close")
        native_call(command_client, "close")
    try:
        native_call(runner_module, "_task_exec_result", SimpleNamespace(return_code=True, stdout="ok"))
    except RuntimeError:
        pass
    else:
        raise AssertionError("Boolean execution status accepted")
    print("PASS: real Harbor Kubernetes lifecycle, isolated clients, bounded stdin and UID fence")


def check_workspace_binding() -> None:
    runner = object.__new__(runner_type)
    commit, tree = "a" * 40, "b" * 40
    with tempfile.TemporaryDirectory() as directory:
        base = Path(directory)
        inputs = base / "input"
        (inputs / "..data").mkdir(parents=True)
        actual = inputs / "..data/run-manifest.json"
        manifest = inputs / "run-manifest.json"
        manifest.symlink_to("..data/run-manifest.json")
        profile_home = base / "profile"
        task: dict[str, object] = {"uid": "fixture-uid"}

        def stage() -> None:
            native_call(runner, "_stage_task_binding", task, root,
                        profile_home=profile_home, run_manifest_path=manifest)

        actual.write_text(json.dumps({"egressScope": "public-reference", "taskSourceRevision": "a" * 41, "taskSourceTree": tree}))
        try:
            stage()
        except RuntimeError as error:
            assert str(error) == "Pinned Harbor task source identity is malformed"
        else:
            raise AssertionError("Invalid source revision accepted")
        assert not profile_home.exists()
        actual.write_text(json.dumps({"taskSourceRevision": commit, "taskSourceTree": tree}))
        try:
            stage()
        except RuntimeError as error:
            assert "approved public-reference manifest" in str(error)
        else:
            raise AssertionError("Undeclared egress scope accepted")
        assert not profile_home.exists()
        actual.write_text(json.dumps({"egressScope": "public-reference", "taskSourceRevision": commit, "taskSourceTree": tree}))
        stage()
        binding = mapping(cast(object, json.loads((profile_home / "plugins/ace_harbor_task/task-binding.json").read_text())))
        assert binding["sourceCommit"] == commit and binding["sourceTree"] == tree
        assert binding["taskPodUid"] == task["uid"] and binding["remoteRoot"] == root
        assert not (profile_home / "gateway-workspace-key").exists()
    print("PASS: standalone projected manifest and exact task binding")


asyncio.run(check_native_task_execution())
check_workspace_binding()

def check_native_usage_context() -> None:
    with tempfile.TemporaryDirectory() as directory:
        logs = Path(directory)
        runner = native_call(runner_module, "HermesCodexOAuth", logs_dir=logs, model_name="openai-codex/fixture",
                             version="0.22.4", skip_install=True, skip_model_parsing=True)
        options = native_call(runner, "_runner_options")
        assert mapping(native_call(options, "model_dump"))["reasoning_effort"] == "high"
        for effort in ("low", "medium", "high", "xhigh"):
            validated = native_call(runner_module, "HermesCodexOAuthOptions", reasoning_effort=effort)
            assert mapping(native_call(validated, "model_dump"))["reasoning_effort"] == effort
        for invalid in (None, "unsupported", 42):
            try:
                native_call(runner_module, "HermesCodexOAuthOptions", reasoning_effort=invalid)
            except ValueError:
                pass
            else:
                raise AssertionError("Invalid reasoning effort accepted")
        context_module = import_module("harbor.models.agent.context")
        session_path = logs / "hermes-session.jsonl"
        trajectory_path = logs / "trajectory.json"
        root_hash = hashlib.sha256(b"root").hexdigest()
        fields = ("input_tokens", "output_tokens", "cache_read_tokens",
                  "cache_write_tokens", "reasoning_tokens", "api_call_count")

        def fixture(input_tokens: int, output_tokens: int, cached: int, written: int,
                    *, sid: str = "root", ended: bool = True) -> dict[str, object]:
            counts = dict(zip(fields, (input_tokens, output_tokens, cached, written, 0, 1), strict=True))
            raw = (json.dumps({"id": sid, "ended_at": 1.0 if ended else None, **counts, "messages": [
                {"role": "user", "content": "fixture"},
                {"role": "assistant", "content": "answer", "usage": {"prompt_tokens": 999, "completion_tokens": 888}},
            ]}) + "\n").encode()
            session_path.write_bytes(raw)
            tip_hash = hashlib.sha256(sid.encode()).hexdigest()
            rows = [{"idSha256": tip_hash, "kind": "primary", **counts}]
            return {"schemaVersion": 1, "scope": "native-persisted-session-tree",
                    "sessionSha256": hashlib.sha256(raw).hexdigest(),
                    "rootSessionIdSha256": tip_hash, "tipSessionIdSha256": tip_hash,
                    "segments": rows, "auxiliaryByTask": {}}

        def set_state(name: str, value: object) -> None:
            setattr(runner, name, value)

        def populate(expected: tuple[int | None, int | None, int | None]) -> None:
            context = native_call(context_module, "AgentContext")
            native_call(runner, "populate_context_post_run", context)
            result = mapping(native_call(context, "model_dump"))
            assert (result["n_input_tokens"], result["n_output_tokens"], result["n_cache_tokens"]) == expected, result

        def trajectory_totals() -> tuple[object, object, object]:
            receipt = mapping(cast(object, json.loads(trajectory_path.read_text())))
            metrics = mapping(receipt["final_metrics"])
            return (metrics.get("total_prompt_tokens"), metrics.get("total_completion_tokens"),
                    metrics.get("total_cached_tokens"))

        initial = fixture(10, 4, 3, 2)
        set_state("_native_usage_scope", initial)
        populate((15, 4, 3))
        assert trajectory_totals() == (15, 4, 3)
        assert stat.S_IMODE(trajectory_path.stat().st_mode) == 0o600
        previous = native_call(runner, "_read_native_totals")
        assert previous is not None
        set_state("_native_usage_before_run", previous)
        set_state("_last_run_was_resume", True)
        resumed = fixture(18, 7, 5, 3)
        set_state("_native_usage_scope", resumed)
        populate((11, 3, 2))
        populate((11, 3, 2))  # Idempotent for a repeated Harbor context population.
        assert trajectory_totals() == (26, 7, 5)
        set_state("_native_usage_scope", None)
        populate((None, None, None))
        assert trajectory_totals() == (None, None, None)
        set_state("_native_usage_scope", {**resumed, "sessionSha256": "0" * 64})
        populate((None, None, None))
        set_state("_native_usage_scope", resumed)
        set_state("_native_usage_before_run", None)
        populate((None, None, None))
        set_state("_native_usage_before_run", previous)
        set_state("_native_usage_scope", fixture(2, 1, 0, 0))
        populate((None, None, None))
        unrelated = fixture(18, 7, 5, 3, sid="different")
        assert unrelated["rootSessionIdSha256"] != root_hash
        set_state("_native_usage_scope", unrelated)
        populate((None, None, None))
        set_state("_last_run_was_resume", False)
        set_state("_native_usage_scope", fixture(0, 0, 0, 0))
        populate((0, 0, 0))
        assert trajectory_totals() == (0, 0, 0)
        set_state("_native_usage_scope", fixture(10, 4, 3, 2, ended=False))
        populate((None, None, None))
        assert trajectory_totals() == (None, None, None)
        session_path.unlink()
        populate((None, None, None))
    print("PASS: verified usage totals, resume deltas, unknown versus actual zero on real Harbor")


def check_host_mode_and_delegation() -> None:
    assert native_call(runner_type, "_retrieval_tool_args", False, delegation_enabled=True) == [
        "--toolsets", "terminal,file,delegation",
    ]
    assert native_call(runner_type, "_retrieval_tool_args", True, delegation_enabled=True) == [
        "--toolsets", "terminal,file,codegraph,delegation",
    ]
    raw_host = native_call(
        runner_type, "_provider_config", "model: fixture", "medium", root,
        codegraph_enabled=True, harbor_python="/custom/harbor/python",
        exec_proxy_path="/custom/repo/infra/scripts/harbor_kubernetes_exec_proxy.py",
        host_mode=True,
    )
    assert isinstance(raw_host, str)
    host_cfg = mapping(native_call(import_module("yaml"), "safe_load", raw_host))
    cg = mapping(mapping(host_cfg["mcp_servers"])["codegraph"])
    assert cg["command"] == "/custom/harbor/python"
    assert cg["args"] == ["/custom/repo/infra/scripts/harbor_kubernetes_exec_proxy.py", "mcp"]
    cg_env = mapping(cg["env"])
    assert "KUBECONFIG" in cg_env and "HOME" in cg_env and "KUBERNETES_SERVICE_HOST" not in cg_env
    layout = native_call(
        runner_module, "_resolve_runner_layout",
        {
            "ACE_HARBOR_HOST_MODE": "1",
            "ACE_HERMES_PYTHON": "/tmp/hermes/bin/python",
            "ACE_HARBOR_PYTHON": "/tmp/harbor/bin/python",
            "ACE_HERMES_SOURCE_ROOT": "/tmp/hermes-src",
            "ACE_HARBOR_RUNTIME_DIR": "/dev/shm/ace-fixture",
            "ACE_HARBOR_RUN_MANIFEST": "/tmp/manifest.json",
            "PATH": "/usr/bin:/bin",
        },
    )
    def attr(owner: object, name: str) -> object:
        return cast(object, getattr(owner, name))

    assert attr(layout, "is_host_mode") is True
    assert attr(layout, "hermes_home") == Path("/dev/shm/ace-fixture/hermes")
    assert attr(layout, "task_socket") == Path("/dev/shm/ace-fixture/task.sock")
    assert attr(layout, "hermes_bin") == Path("/tmp/hermes/bin/hermes")
    opts = native_call(
        runner_module, "HermesCodexOAuthOptions",
        delegation_enabled=True, subagent_pod_isolation=True, max_subagent_pods=3,
    )
    dumped = mapping(native_call(opts, "model_dump"))
    assert dumped["delegation_enabled"] is True
    assert dumped["subagent_pod_isolation"] is True
    assert dumped["max_subagent_pods"] == 3
    print("PASS: host execution layout, KUBECONFIG MCP env, and delegation pod options")


check_native_usage_context()
check_host_mode_and_delegation()
