"""Offline native SessionDB oracle for parent, child and compression usage."""
import copy
from collections.abc import Callable
from importlib import import_module
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from typing import Protocol, cast, final, runtime_checkable
from infra.scripts.harbor_native_usage import (
    NativeSessionDB, NativeUsageReport, collect_native_usage, validate_native_usage,
)


@runtime_checkable
class FixtureDB(NativeSessionDB, Protocol):
    def create_session(self, session_id: str, source: str, *, model: str,
                       parent_session_id: str | None, model_config: dict[str, str] | None) -> object: ...
    def update_token_counts(self, session_id: str, *, model: str, input_tokens: int,
                            output_tokens: int, cache_read_tokens: int, cache_write_tokens: int,
                            reasoning_tokens: int, api_call_count: int) -> object: ...
    def end_session(self, session_id: str, end_reason: str) -> object: ...
    def record_auxiliary_usage(self, session_id: str, task: str, *, input_tokens: int) -> object: ...
    def export_session(self, session_id: str) -> object: ...


@runtime_checkable
class FixtureFactory(Protocol):
    def SessionDB(self, *, db_path: Path) -> object: ...


@final
class NativeUsageTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        factory = import_module("hermes_state")
        assert isinstance(factory, FixtureFactory)
        db = factory.SessionDB(db_path=Path(self.temp.name) / "state.db")
        assert isinstance(db, FixtureDB)
        self.db = db
        self.addCleanup(self.db.close)
        self.add("p", 10)
        self.add("d", 20, "p", {"_delegate_from": "p"}, "subagent")
        self.db.end_session("d", "compression")
        self.add("d2", 30, "d", {}, "subagent")
        self.add("nested", 40, "d2", {"_delegate_from": "d2"}, "subagent")
        self.db.end_session("nested", "agent_close")
        self.db.end_session("d2", "agent_close")
        self.add("branch", 900, "p", {"_branched_from": "p"})
        self.add("reset", 800, "p", {"_reset_from": "p"})
        self.db.record_auxiliary_usage("p", "compression", input_tokens=5)
        self.db.record_auxiliary_usage("d2", "compression", input_tokens=700)
        self.db.end_session("p", "compression")
        self.add("p2", 50, "p")
        self.db.end_session("p2", "cli_close")
        self.add("other", 600)

    def add(self, sid: str, n: int, parent: str | None = None,
            config: dict[str, str] | None = None, source: str = "cli") -> None:
        self.db.create_session(sid, source, model="fixture",
                               parent_session_id=parent, model_config=config)
        self.db.update_token_counts(sid, model="fixture", input_tokens=n,
                                    output_tokens=n//10, cache_read_tokens=2,
                                    cache_write_tokens=1, reasoning_tokens=1, api_call_count=1)

    def raw(self, sid: str = "p2") -> bytes:
        return (json.dumps(self.db.export_session(sid))+"\n").encode()

    def test_exact_native_scope(self) -> None:
        raw = self.raw()
        report = collect_native_usage(self.db, raw)
        totals = validate_native_usage(raw, report)
        self.assertEqual(len(report["segments"]), 5)
        self.assertEqual(totals, {"input_tokens":150, "output_tokens":15,
                                "cache_read_tokens":10, "cache_write_tokens":5,
                                "reasoning_tokens":5, "api_call_count":5})
        self.assertEqual(sum(r["kind"]=="delegate" for r in report["segments"]),3)
        session = cast(object, json.loads(raw))
        assert isinstance(session, dict)
        self.assertEqual(cast(dict[object, object], session)["input_tokens"], 50)
        self.assertEqual(report["auxiliaryByTask"]["compression"]["input_tokens"],705)
        self.assertEqual(report["auxiliaryByTask"]["compression"]["api_calls"],2)

    def test_still_running_primary_is_unknown(self) -> None:
        with self.assertRaisesRegex(ValueError, "still active"):
            collect_native_usage(self.db, self.raw("other"))

    def test_still_running_delegate_is_unknown(self) -> None:
        self.add("running", 90, "p2", {"_delegate_from":"p2"}, "subagent")
        with self.assertRaisesRegex(ValueError, "still active"):
            collect_native_usage(self.db, self.raw())

    def test_unmarked_delegate_is_unknown(self) -> None:
        self.add("unmarked", 90, "p2", {}, "subagent")
        self.db.end_session("unmarked", "agent_close")
        with self.assertRaisesRegex(ValueError, "ownership unavailable"):
            collect_native_usage(self.db, self.raw())

    def test_unselected_compression_sibling_is_unknown(self) -> None:
        self.add("ambiguous", 90, "p")
        self.db.end_session("ambiguous", "agent_close")
        with self.assertRaisesRegex(ValueError, "Unselected native compression continuation"):
            collect_native_usage(self.db, self.raw())

    def test_integrity(self) -> None:
        raw = self.raw()
        report = collect_native_usage(self.db, raw)
        mutations: tuple[Callable[[NativeUsageReport], None], ...] = (
            lambda x: x.update(sessionSha256="0"*64),
            lambda x: x["segments"].append(copy.deepcopy(x["segments"][0])),
            lambda x: x["segments"][1].update(input_tokens=1),
            lambda x: x["segments"][0].update(output_tokens=True),
        )
        for modify in mutations:
            bad = copy.deepcopy(report)
            modify(bad)
            with self.assertRaises(ValueError):
                validate_native_usage(raw,bad)
        empty: list[object] = []
        bad_reports: tuple[dict[str, object], ...] = (
            {**report, "rootSessionIdSha256": empty},
            {**report, "segments": [None]},
            {**report, "auxiliaryByTask": {"compression": empty}},
        )
        for malformed in bad_reports:
            with self.assertRaises(ValueError):
                validate_native_usage(raw, malformed)


if __name__ == "__main__":
    unittest.main()
