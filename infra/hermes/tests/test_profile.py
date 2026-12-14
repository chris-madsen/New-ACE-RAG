"""Check the inherited settings using the native ToolSearchConfig, not a local clone."""
import json
from pathlib import Path
import unittest
from importlib import import_module
from typing import Protocol, cast, runtime_checkable

@runtime_checkable
class NativeSearchConfig(Protocol):
    @property
    def enabled(self) -> str: ...

@runtime_checkable
class NativeSearchFactory(Protocol):
    def from_raw(self, raw: object) -> object: ...


def mapping(value: object) -> dict[object, object]:
    assert isinstance(value, dict)
    return cast(dict[object, object], value)

ROOT = Path(__file__).resolve().parents[3]

class NativeProfileTest(unittest.TestCase):
    def test_matched_profile_keeps_native_tools_direct(self) -> None:
        profile = mapping(cast(object, json.loads((ROOT / "infra/hermes/harbor-profile.json").read_text())))
        factory = cast(object, getattr(import_module("tools.tool_search"), "ToolSearchConfig", None))
        assert isinstance(factory, NativeSearchFactory)
        config = factory.from_raw(mapping(profile["tools"])["tool_search"])
        assert isinstance(config, NativeSearchConfig)
        self.assertEqual(config.enabled, "off")
        self.assertEqual(mapping(profile["tool_budget"])["mcp_result_size_chars"], 100000)
        self.assertIs(mapping(profile["auth"])["adopt_external_logins"], False)
        self.assertIs(mapping(mapping(profile["auxiliary"])["title_generation"])["model_upgrade_enabled"], False)
        self.assertIs(mapping(profile["compression"])["codex_responses_native"], False)
        self.assertEqual(mapping(profile["compression"])["codex_app_server_auto"], "native")
        self.assertIs(mapping(profile["delegation"])["worktree_isolation"], False)
        self.assertNotIn("model", profile)
