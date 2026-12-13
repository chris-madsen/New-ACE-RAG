"""Offline checks for the pinned pnpm configuration boundary."""
from pathlib import Path
import tempfile
import unittest

from infra.pnpm.pnpm_runtime import (
    BEGIN, END, docker_settings, profile_guidance, state_dirs, verify_archive,
)


class PnpmRuntimeTests(unittest.TestCase):
    def test_profile_preserves_user_text_and_is_idempotent(self) -> None:
        before = "User-authored guidance"
        result = profile_guidance(before)
        self.assertTrue(result.startswith(before))
        self.assertEqual(profile_guidance(result), result)
        with self.assertRaises(RuntimeError):
            profile_guidance(END + BEGIN)

    def test_mount_settings_preserve_unrelated_values(self) -> None:
        result = docker_settings(
            {"other": True, "docker_volumes": ["/src:/src:ro"],
             "docker_env": {"EXTRA": "value", "PNPM_CONFIG_STORE_DIR": "/old"}},
            "/store", "/cache", "/distribution", "/launcher",
        )
        self.assertEqual(result["other"], True)
        self.assertEqual(result["docker_volumes"], [
            "/src:/src:ro", "/store:/store", "/cache:/cache",
            "/distribution:/distribution:ro", "/launcher:/usr/local/bin/pnpm:ro",
        ])
        self.assertEqual(result["docker_env"], {
            "EXTRA": "value", "PNPM_CONFIG_STORE_DIR": "/store",
            "PNPM_CONFIG_CACHE_DIR": "/cache",
        })

    def test_invalid_mounts_and_environment_fail_closed(self) -> None:
        for terminal in (
            {"docker_volumes": "/src:/src:ro"},
            {"docker_volumes": ["/other:/store"]},
            {"docker_env": [["EXTRA", "value"]]},
        ):
            with self.assertRaises(RuntimeError):
                docker_settings(terminal, "/store", "/cache", "/distribution", "/launcher")

    def test_archive_mismatch_and_state_inside_worktree_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = root / "bad.tgz"
            archive.write_bytes(b"not the pinned distribution")
            with self.assertRaisesRegex(RuntimeError, "checksum"):
                verify_archive(archive)
            with self.assertRaisesRegex(RuntimeError, "outside"):
                state_dirs(root / "state", root)
