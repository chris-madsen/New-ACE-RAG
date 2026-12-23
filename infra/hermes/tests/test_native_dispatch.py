"""Exercise the vendored provider on the pinned, unmodified native Hermes."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from collections.abc import Callable
from typing import cast, final
import math
import os

from agent.terminal_env_provider import TerminalEnvironmentProvider
from tools.environments.base import BaseEnvironment, EnvironmentConnectionError
from tools.environments.base_output import ProcessHandle

from integrations.hermes.harbor_task_terminal.upstream_dispatch import register
from integrations.hermes.harbor_task_terminal.upstream_dispatch.provider import DispatchProvider, parse_program
from integrations.hermes.harbor_task_terminal.upstream_dispatch.dispatch_env import DispatchEnvironment

_FIXTURE = """
import os, sys
from pathlib import Path
root = Path(sys.argv[1])
operation, sandbox = sys.argv[2:4]
with (root / "events").open("a") as log:
    log.write(operation + " " + sandbox + "\\n")
if operation == "spawn" and os.environ.get("FIXTURE_FAIL_SPAWN") == "1":
    sys.exit(7)
if operation == "exec":
    os.environ["HOME"] = str(root)
    os.execvp(sys.argv[4], sys.argv[4:])
"""


def native_method(owner: object, name: str) -> Callable[..., object]:
    value = cast(object, getattr(owner, name, None))
    assert callable(value), name
    return value


@final
class NativeDispatchTests(unittest.TestCase):
    def test_native_lifecycle_and_file_transport(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            fixture = root / "dispatch.py"
            fixture.write_text(_FIXTURE)
            settings: dict[str, object] = {
                "program": [sys.executable, str(fixture), str(root)],
                "sync_files": False,
                "disposable": False,
            }
            @final
            class Context:
                def get_config(self, key: str, default: object = None) -> object:
                    return settings.get(key, default)

                def register_terminal_environment_provider(self, provider: DispatchProvider) -> None:
                    providers.append(provider)

            providers: list[DispatchProvider] = []
            register(Context())
            provider = providers[0]
            self.assertIsInstance(provider, TerminalEnvironmentProvider)
            self.assertTrue(provider.is_available())
            self.assertFalse(provider.skip_container_guards)
            self.assertIsNone(provider.cache_path_base)
            self.assertEqual(parse_program('echo "two words"'), ["echo", "two words"])

            with patch.dict(os.environ, {"HOME": str(root), "HERMES_HOME": str(root / "profile")}):
                env = provider.create_environment(cwd=str(root), timeout=10, task_id="fixture")
                self.assertIsInstance(env, BaseEnvironment)
                self.assertIsInstance(env, DispatchEnvironment)
                try:
                    self.assertIsNotNone(env.exec_prefix())
                    handle = cast(ProcessHandle, native_method(env, "_run_bash")("cat", stdin_data="fixture stdin\n"))
                    assert handle.stdout is not None
                    with handle.stdout:
                        self.assertEqual(handle.stdout.read(), "fixture stdin\n")
                    self.assertEqual(handle.wait(timeout=10), 0)
                    handle = cast(ProcessHandle, native_method(env, "_run_bash")("exit 7"))
                    self.assertEqual(handle.wait(timeout=10), 7)
                    assert handle.stdout is not None
                    handle.stdout.close()

                    home = root / ".hermes"
                    home.mkdir()
                    source = root / "source.txt"
                    source.write_bytes(b"fixture\x00data")
                    target = home / "nested" / "file.txt"
                    native_method(env, "_upload_one")(str(source), str(target))
                    self.assertEqual(target.read_bytes(), source.read_bytes())
                    native_method(env, "_delete_paths")([str(target)])
                    self.assertFalse(target.exists())
                    native_method(env, "_bulk_upload")([(str(source), str(target))])
                    self.assertEqual(target.read_bytes(), source.read_bytes())
                    archive = root / "archive.tar"
                    native_method(env, "_bulk_download")(archive)
                    self.assertGreater(archive.stat().st_size, 0)
                    with self.assertRaises(RuntimeError):
                        native_method(env, "_bulk_upload")([(str(source), str(root / "outside"))])
                finally:
                    env.cleanup()
                self.assertIsNone(env.exec_prefix())
                resumed = provider.create_environment(cwd=str(root), timeout=10, task_id="fixture")
                self.assertEqual(env.sandbox_id, resumed.sandbox_id)
                resumed.cleanup(force_remove=True)
                disposable = provider.create_environment(cwd=str(root), timeout=10,
                    task_id="fixture", container_config={"container_persistent": False})
                self.assertNotEqual(env.sandbox_id, disposable.sandbox_id)
                disposable.cleanup()
                events = (root / "events").read_text().splitlines()
                self.assertIn(f"pause {env.sandbox_id}", events)
                self.assertIn(f"delete {env.sandbox_id}", events)
                self.assertIn(f"delete {disposable.sandbox_id}", events)

                with patch.dict(os.environ, {"FIXTURE_FAIL_SPAWN": "1"}):
                    with self.assertRaisesRegex(EnvironmentConnectionError, "exited 7"):
                        provider.create_environment(cwd=str(root), timeout=10)


    def test_dispatch_run_bash_forwards_positive_float_timeout_and_rejects_bool(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            fixture = root / "dispatch.py"
            fixture.write_text(
                "import os, sys\n"
                "if sys.argv[2] == 'exec':\n"
                "    print(os.environ.get('HERMES_SANDBOX_TIMEOUT', ''))\n"
            )
            env = DispatchEnvironment(
                image="", cwd=str(root), timeout=10,
                program=[sys.executable, str(fixture), str(root)],
                sync_files=False, persistent=False,
            )
            seen: list[str] = []
            for value in (cast(int, cast(object, 30.2)), cast(int, cast(object, True)), cast(int, cast(object, math.inf))):
                handle = cast(ProcessHandle, native_method(env, "_run_bash")("true", timeout=value))
                assert handle.stdout is not None
                with handle.stdout:
                    seen.append(handle.stdout.read().strip())
                self.assertEqual(handle.wait(timeout=10), 0)
            self.assertEqual(seen, ["31", "120", "120"])
