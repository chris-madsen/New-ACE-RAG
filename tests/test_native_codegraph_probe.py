"""Malformed diagnostic results cannot become verified source evidence."""
import unittest

from scripts.native_codegraph_probe import explore_payload, names


class NativeCodeGraphProbeTest(unittest.TestCase):
    def test_exact_native_result(self) -> None:
        raw = '{"result":"source text","other":1}'
        self.assertEqual(explore_payload(raw), ({"result": "source text", "other": 1}, "source text"))
        self.assertEqual(names(["mcp_codegraph_explore"]), ["mcp_codegraph_explore"])

    def test_error_or_non_text_result_is_not_evidence(self) -> None:
        malformed: tuple[object, ...] = ({"result": True}, {"error": "failed", "result": "source"}, [], "invalid JSON")
        for raw in malformed:
            with self.subTest(raw=raw), self.assertRaises((RuntimeError, ValueError)):
                explore_payload(raw)
        with self.assertRaises(ValueError):
            names(["mcp_codegraph_explore", 1])
