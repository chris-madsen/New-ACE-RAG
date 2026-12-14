from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from importlib import import_module
from typing import Literal, Protocol, cast, final, runtime_checkable

@runtime_checkable
class LineageDB(Protocol):
    def create_session(self, session_id: str, source: str, *, model: str,
                       parent_session_id: str | None = None,
                       model_config: dict[str, str] | None = None) -> object: ...
    def record_auxiliary_usage(self, session_id: str, task: str, *, input_tokens: int) -> object: ...
    def end_session(self, session_id: str, end_reason: str) -> object: ...
    def auxiliary_usage_by_task(self, session_id: str) -> object: ...
    def close(self) -> None: ...

@runtime_checkable
class SessionFactory(Protocol):
    def SessionDB(self, *, db_path: Path) -> object: ...


def compression_input(db: LineageDB, session: str) -> int:
    result = db.auxiliary_usage_by_task(session)
    assert isinstance(result, dict)
    row = cast(dict[object, object], result)["compression"]
    assert isinstance(row, dict)
    value = cast(dict[object, object], row)["input_tokens"]
    assert type(value) is int and value >= 0
    return value

@final
class AuxiliaryLineageTest(unittest.TestCase):
    def check_lineage(self, kind: Literal["compression", "reset", "legacy_reset", "delegate", "branch"], expected: int) -> None:
        with TemporaryDirectory() as root:
            factory = import_module("hermes_state")
            assert isinstance(factory, SessionFactory)
            db = factory.SessionDB(db_path=Path(root)/"state.db")
            assert isinstance(db, LineageDB)
            try:
                db.create_session("parent", "cli", model="fixture")
                db.record_auxiliary_usage("parent", "compression", input_tokens=300)
                cases: dict[str, tuple[str, dict[str, str]]] = {
                    "compression": ("compression", {}),
                    "reset": ("compression", {"_reset_from":"parent"}),
                    "legacy_reset": ("reset", {}),
                    "delegate": ("compression", {"_delegate_from":"parent"}),
                    "branch": ("compression", {"_branched_from":"parent"}),
                }
                reason, config = cases[kind]
                db.end_session("parent",reason)
                db.create_session("child","subagent" if kind=="delegate" else "cli",
                                  model="fixture",parent_session_id="parent",model_config=config)
                db.record_auxiliary_usage("child", "compression", input_tokens=5)
                self.assertEqual(compression_input(db, "child"),expected)
                self.assertEqual(compression_input(db, "parent"),300)
            finally:
                db.close()
    def test_compression(self) -> None: self.check_lineage("compression",305)
    def test_reset(self) -> None: self.check_lineage("reset",5)
    def test_legacy_reset(self) -> None: self.check_lineage("legacy_reset",5)
    def test_delegate(self) -> None: self.check_lineage("delegate",5)
    def test_branch(self) -> None: self.check_lineage("branch",5)

if __name__=="__main__":
    unittest.main()
