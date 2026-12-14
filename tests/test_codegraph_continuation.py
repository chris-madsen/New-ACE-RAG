"""Preserve native CodeGraph evidence while steering missing source to exact reads."""
from __future__ import annotations

import json
import unittest
from typing import cast

from integrations.hermes.harbor_task_terminal import prefer_targeted_codegraph_followup

TOOL = "mcp__codegraph__codegraph_explore"
FOOTER = (
    "\n\n> Some file sections were trimmed for size. Elided symbols are named inside gap markers "
    "as `name (file:line)` and preferred in the file header — run another `codegraph_explore` "
    "with those exact names for their source."
)


class CodeGraphContinuationTests(unittest.TestCase):
    def test_only_the_upstream_footer_changes(self) -> None:
        source = "**Flow**\nA → B\n```go\n42\tfunc A() { B() }\n```\n… omitted B (b.go:19)"
        original = json.dumps({"result": source + FOOTER}, ensure_ascii=False)
        changed = prefer_targeted_codegraph_followup(tool_name=TOOL, result=original, status="ok")
        self.assertIsNotNone(changed)
        assert changed is not None
        payload = cast(dict[str, str], json.loads(changed))
        self.assertTrue(payload["result"].startswith(source + "\n\n> "))
        self.assertIn("read_file", payload["result"])
        self.assertIn("codegraph_explore", payload["result"])
        self.assertNotIn("run another", payload["result"])
        self.assertEqual(set(payload), {"result"})

    def test_other_tools_errors_and_unknown_shapes_remain_untouched(self) -> None:
        raw = json.dumps({"result": FOOTER})
        for tool, status, value in (
            ("read_file", "ok", raw),
            (TOOL, "error", raw),
            (TOOL, "ok", "invalid JSON"),
            (TOOL, "ok", json.dumps({"result": FOOTER, "error": "failed"})),
            (TOOL, "ok", json.dumps({"result": [FOOTER]})),
            (TOOL, "ok", json.dumps({"result": FOOTER + "\nmore source"})),
            (TOOL, "ok", json.dumps({"result": "complete source"})),
        ):
            with self.subTest(tool=tool, status=status, value=value):
                self.assertIsNone(prefer_targeted_codegraph_followup(
                    tool_name=tool, result=value, status=status))


if __name__ == "__main__":
    unittest.main()
