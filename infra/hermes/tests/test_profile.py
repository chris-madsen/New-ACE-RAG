"""Check the inherited settings using the native ToolSearchConfig, not a local clone."""
import json
from pathlib import Path
import unittest
from tools.tool_search import ToolSearchConfig

ROOT = Path(__file__).resolve().parents[3]

class NativeProfileTest(unittest.TestCase):
    def test_matched_profile_keeps_native_tools_direct(self):
        profile = json.loads((ROOT / "infra/hermes/harbor-profile.json").read_text())
        self.assertEqual(ToolSearchConfig.from_raw(profile["tools"]["tool_search"]).enabled, "off")
        self.assertEqual(profile["tool_budget"]["mcp_result_size_chars"], 100000)
        self.assertFalse(profile["auth"]["adopt_external_logins"])
        self.assertFalse(profile["auxiliary"]["title_generation"]["model_upgrade_enabled"])
        self.assertFalse(profile["compression"]["codex_responses_native"])
        self.assertEqual(profile["compression"]["codex_app_server_auto"], "off")
        self.assertFalse(profile["delegation"]["worktree_isolation"])
        self.assertFalse(profile["skills"]["inline_shell"])
        self.assertNotIn("model", profile)
