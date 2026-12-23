"""Behavioral regression: coding agents may edit and commit task files.

This checks the shell probe produced for native Harbor Dispatch without a
provider, cluster, Hermes installation or credentials.
"""
from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from typing import final

from integrations.hermes.harbor_task_terminal import read_task_binding, workspace_probe_command


@final
class HarborTaskSourceProbeTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "repo with 'quote' and spaces"
        self.root.mkdir()
        self.git("init", "-q")
        self.git("config", "user.name", "Fixture")
        self.git("config", "user.email", "fixture@example.invalid")
        (self.root / "source.py").write_text("value = 1\n")
        self.git("add", "source.py")
        self.git("commit", "-qm", "task base")
        self.binding = {
            "remoteRoot": str(self.root),
            "sourceCommit": self.git("rev-parse", "HEAD").stdout.strip(),
            "sourceTree": self.git("rev-parse", "HEAD^{tree}").stdout.strip(),
        }

    def git(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["git", "-C", str(self.root), *args],
            text=True, capture_output=True, check=True,
        )

    def probe(self, **overrides: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["bash", "-c", workspace_probe_command({**self.binding, **overrides})],
            cwd=self.root, text=True, capture_output=True, check=False,
        )

    def test_allows_normal_modified_and_untracked_source(self) -> None:
        self.assertEqual((self.probe().returncode, self.probe().stdout),
                         (0, "ACE_TASK_SOURCE_BOUND"))
        (self.root / "source.py").write_text("value = 2\n")
        (self.root / "new_source.py").write_text("value = 3\n")
        result = self.probe()
        self.assertEqual((result.returncode, result.stdout),
                         (0, "ACE_TASK_SOURCE_BOUND"), result.stderr)

    def test_allows_descendant_commit_after_agent_edits(self) -> None:
        (self.root / "source.py").write_text("value = 2\n")
        self.git("add", "source.py")
        self.git("commit", "-qm", "agent code edit")
        self.assertNotEqual(self.git("rev-parse", "HEAD").stdout.strip(),
                            self.binding["sourceCommit"])
        result = self.probe()
        self.assertEqual((result.returncode, result.stdout),
                         (0, "ACE_TASK_SOURCE_BOUND"), result.stderr)

    def test_rejects_replaced_checkout_history(self) -> None:
        self.git("checkout", "--orphan", "foreign")
        self.git("rm", "-q", "--cached", "source.py")
        (self.root / "foreign.py").write_text("other = True\n")
        self.git("add", "foreign.py")
        self.git("commit", "-qm", "unrelated history")
        result = self.probe()
        self.assertEqual((result.returncode, result.stdout),
                         (42, "ACE_TASK_SOURCE_MISMATCH"), result.stderr)

    def test_rejects_wrong_base_tree(self) -> None:
        result = self.probe(sourceTree="0" * 40)
        self.assertEqual((result.returncode, result.stdout),
                         (42, "ACE_TASK_SOURCE_MISMATCH"), result.stderr)

    def test_rejects_different_checkout_root(self) -> None:
        nested = self.root / "subdir"
        nested.mkdir()
        result = self.probe(remoteRoot=str(nested))
        self.assertEqual((result.returncode, result.stdout),
                         (42, "ACE_TASK_SOURCE_MISMATCH"), result.stderr)

    def test_rejects_replaced_git_repo_missing_base_commit(self) -> None:
        replaced = Path(self.temp.name) / "replaced repo"
        replaced.mkdir()
        subprocess.run(["git", "-C", str(replaced), "init", "-q"], check=True)
        subprocess.run(["git", "-C", str(replaced), "config", "user.name", "Fixture"], check=True)
        subprocess.run(["git", "-C", str(replaced), "config", "user.email", "fixture@example.invalid"], check=True)
        (replaced / "other.py").write_text("x = 1\n")
        subprocess.run(["git", "-C", str(replaced), "add", "other.py"], check=True)
        subprocess.run(["git", "-C", str(replaced), "commit", "-qm", "other"], check=True)
        result = self.probe(remoteRoot=str(replaced))
        self.assertEqual((result.returncode, result.stdout),
                         (42, "ACE_TASK_SOURCE_MISMATCH"), result.stderr)


class HarborTaskBindingTest(unittest.TestCase):
    def test_private_binding_rejects_non_string_values_and_invalid_commit(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "task-binding.json"
            uid = "12345678-1234-1234-1234-123456789abc"
            binding: dict[str, object] = {
                "hostRoot": "/workspace", "remoteRoot": "/workspace/trpc",
                "sourceCommit": "a" * 40, "sourceTree": "b" * 40, "taskPodUid": uid,
            }
            path.write_text(json.dumps(binding))
            path.chmod(0o600)
            self.assertEqual(read_task_binding(path, "/workspace/trpc", uid), binding)
            path.write_text(json.dumps(binding) + " " * 16384)
            with self.assertRaises(RuntimeError):
                read_task_binding(path, "/workspace/trpc", uid)
            for change in ({"sourceCommit": 10**39}, {"sourceTree": 10**39},
                           {"sourceCommit": "a" * 41}, {"taskPodUid": None},
                           {"remoteRoot": "/other"}):
                path.write_text(json.dumps({**binding, **change}))
                with self.subTest(change=change), self.assertRaises(RuntimeError):
                    read_task_binding(path, "/workspace/trpc", uid)

    def test_binding_file_refuses_symlink_and_insecure_mode(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "binding.json"
            target = Path(directory) / "target.json"
            uid = "12345678-1234-1234-1234-123456789abc"
            target.write_text(json.dumps({
                "hostRoot": "/workspace", "remoteRoot": "/workspace/trpc",
                "sourceCommit": "a" * 40, "sourceTree": "b" * 40, "taskPodUid": uid,
            }))
            target.chmod(0o600)
            path.symlink_to(target)
            with self.assertRaises(RuntimeError):
                read_task_binding(path, "/workspace/trpc", uid)
            path.unlink()
            target.chmod(0o644)
            with self.assertRaises(RuntimeError):
                read_task_binding(target, "/workspace/trpc", uid)


if __name__ == "__main__":
    unittest.main()
