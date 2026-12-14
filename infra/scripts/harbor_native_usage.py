"""Read and reconcile persisted Hermes main-loop usage, not physical sends."""
from __future__ import annotations

from collections.abc import Mapping
import hashlib
from importlib import import_module
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
from typing import Literal, Protocol, TypedDict, cast, runtime_checkable

FIELDS = ("input_tokens", "output_tokens", "cache_read_tokens",
          "cache_write_tokens", "reasoning_tokens", "api_call_count")
AUX_FIELDS = ("api_calls", *FIELDS[:-1])
SCOPE = "native-persisted-session-tree"


@runtime_checkable
class NativeSessionDB(Protocol):
    """Narrow port for the exact Hermes source checked by the Runner build."""

    def get_session(self, session_id: str) -> object: ...
    def get_compression_chain(self, session_id: str) -> object: ...
    def auxiliary_usage_by_task(self, session_id: str) -> object: ...
    def close(self) -> None: ...


@runtime_checkable
class SessionDBFactory(Protocol):
    def SessionDB(self, *, read_only: bool) -> object: ...


class NativeUsageReport(TypedDict):
    schemaVersion: int
    scope: str
    sessionSha256: str
    rootSessionIdSha256: str
    tipSessionIdSha256: str
    segments: list[dict[str, object]]
    auxiliaryByTask: dict[str, dict[str, int]]


def _object(value: object) -> dict[str, object]:
    if not isinstance(value, dict):
        raise ValueError("Invalid native usage object")
    result: dict[str, object] = {}
    for key, item in cast(dict[object, object], value).items():
        if not isinstance(key, str):
            raise ValueError("Invalid native usage object key")
        result[key] = item
    return result


def _session(raw: bytes) -> dict[str, object]:
    session = _object(cast(object, json.loads(raw)))
    if not isinstance(session.get("id"), str) or not session["id"]:
        raise ValueError("Invalid native session")
    return session


def _identifier(value: object) -> str:
    if not isinstance(value, str) or not value:
        raise ValueError("Invalid native session identifier")
    return value


def _native_call(owner: object, name: str, *args: object, **kwargs: object) -> object:
    # Private methods are intentional, pinned Hermes integration seams.
    method = cast(object, getattr(owner, name, None))
    if not callable(method):
        raise RuntimeError(f"Pinned Hermes method unavailable: {name}")
    return method(*args, **kwargs)


def _lineage(value: object) -> list[str]:
    if not isinstance(value, list):
        raise ValueError("Invalid native session lineage")
    return [_identifier(item) for item in cast(list[object], value)]


def _predicate(value: object) -> bool:
    if type(value) is not bool:
        raise ValueError("Invalid native lineage predicate")
    return value


def _children(value: object) -> list[sqlite3.Row]:
    if not isinstance(value, list):
        raise ValueError("Invalid native child rows")
    result: list[sqlite3.Row] = []
    for row in cast(list[object], value):
        if not isinstance(row, sqlite3.Row):
            raise ValueError("Invalid native child row")
        result.append(row)
    return result


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _require_ended(row: Mapping[str, object]) -> None:
    # A finite CLI viewer may detach while its native gateway is still running
    # a completion notification. Persisted counters are not final in that case.
    ended = row.get("ended_at")
    if (type(ended) is not int and type(ended) is not float) or not 0 < ended < float("inf"):
        raise ValueError("Native usage session still active or has invalid end time")


def _counts(row: Mapping[str, object], fields: tuple[str, ...] = FIELDS) -> dict[str, int]:
    counts: dict[str, int] = {}
    for key in fields:
        value = row.get(key)
        if type(value) is not int or value < 0:
            raise ValueError("Invalid native usage counters")
        counts[key] = value
    return counts


def collect_native_usage(db: NativeSessionDB, session_raw: bytes) -> NativeUsageReport:
    """Reuse native compression lineage and explicit delegate ownership.

    Never count an arbitrary parent_session_id child as a delegate; resets
    and branches own their usage. Each physical session is counted once.
    """
    parser = import_module("hermes_state_sessions")

    session = _session(session_raw)
    _require_ended(session)
    sid = _identifier(session["id"])
    primary = _lineage(_native_call(db, "_resume_lineage_ids", sid))
    if not primary or primary[-1] != sid:
        raise ValueError("Native session lineage unavailable")
    root = db.get_session(primary[0])
    if not root or _predicate(_native_call(db, "_is_compression_child_row", _object(root))):
        raise ValueError("Native session lineage truncated")
    pending: list[tuple[str, Literal["primary", "delegate"]]] = [(key, "primary") for key in primary]
    seen = set(primary)
    records: list[dict[str, object]] = []
    logical_tips = [sid]
    for key, kind in pending:
        raw_row = db.get_session(key)
        if not raw_row:
            raise ValueError("Native session missing")
        row = _object(raw_row)
        _require_ended(row)
        records.append({"idSha256": _sha(key.encode()), "kind": kind, **_counts(row)})
        for child_row in _children(_native_call(db, "_read_all",
            "SELECT id, source, parent_session_id, model_config FROM sessions WHERE parent_session_id = ?",
            (key,),
        )):
            child = {column: cast(object, child_row[column]) for column in child_row.keys()}
            child_id = _identifier(child["id"])
            config = _object(_native_call(parser, "_parse_model_config", child["model_config"]))
            if child_id in seen:
                continue
            if config.get("_delegate_from") != key:
                if _predicate(_native_call(db, "_is_compression_child_row", child)):
                    raise ValueError("Unselected native compression continuation")
                if (child["source"] == "subagent"
                        and not _predicate(_native_call(db, "_is_explicit_fork_child_row", child, include_reset=True))):
                    raise ValueError("Native delegate ownership unavailable")
                continue
            if key in (config.get("_branched_from"), config.get("_reset_from")):
                raise ValueError("Conflicting native delegate ownership")
            chain = _lineage(db.get_compression_chain(child_id))
            if not chain or _lineage(_native_call(db, "_resume_lineage_ids", chain[-1])) != chain:
                raise ValueError("Native delegate lineage unavailable")
            if seen.intersection(chain):
                raise ValueError("Duplicate native usage lineage")
            seen.update(chain)
            pending.extend((segment, "delegate") for segment in chain)
            logical_tips.append(chain[-1])
    # The upstream lineage fix (#129197) makes these logical scopes disjoint.
    # Do not add task-coded auxiliary counters to main-loop counters.
    auxiliary: dict[str, dict[str, int]] = {}
    for tip in logical_tips:
        for task, usage in _object(db.auxiliary_usage_by_task(tip)).items():
            counts = _counts(_object(usage), AUX_FIELDS)
            totals = auxiliary.setdefault(task, dict.fromkeys(AUX_FIELDS, 0))
            for field, value in counts.items():
                totals[field] += value
    report: NativeUsageReport = {
        "schemaVersion": 1, "scope": SCOPE,
        "sessionSha256": _sha(session_raw),
        "rootSessionIdSha256": _sha(primary[0].encode()),
        "tipSessionIdSha256": _sha(sid.encode()), "segments": records,
        "auxiliaryByTask": auxiliary,
    }
    validate_native_usage(session_raw, report)
    return report


def validate_native_usage(session_raw: bytes, report: object) -> dict[str, int]:
    """Bind the counter evidence to the unchanged native transcript."""
    session = _session(session_raw)
    _require_ended(session)
    receipt = _object(report)
    if (type(receipt.get("schemaVersion")) is not int
            or receipt["schemaVersion"] != 1
            or receipt.get("scope") != SCOPE or receipt.get("sessionSha256") != _sha(session_raw)
            or receipt.get("tipSessionIdSha256") != _sha(_identifier(session["id"]).encode())):
        raise ValueError("Native usage evidence mismatch")
    rows = receipt.get("segments")
    if not isinstance(rows, list) or not rows:
        raise ValueError("Native usage segments unavailable")
    by_id: dict[str, dict[str, object]] = {}
    totals: dict[str, int] = {field: 0 for field in FIELDS}
    for raw_row in cast(list[object], rows):
        row = _object(raw_row)
        identity = row.get("idSha256")
        if (not isinstance(identity, str) or not re.fullmatch(r"[a-f0-9]{64}", identity)
                or identity in by_id or row.get("kind") not in ("primary", "delegate")):
            raise ValueError("Invalid native usage segment")
        by_id[identity] = row
        for key, value in _counts(row).items():
            totals[key] += value
    root = by_id.get(_identifier(receipt.get("rootSessionIdSha256")))
    tip = by_id.get(_identifier(receipt.get("tipSessionIdSha256")))
    if (not root or not tip or root["kind"] != "primary" or tip["kind"] != "primary"
            or _counts(tip) != _counts(session)):
        raise ValueError("Native tip counters do not match exported session")
    auxiliary = _object(receipt.get("auxiliaryByTask"))
    for task, raw_counts in auxiliary.items():
        counts = _object(raw_counts)
        if not re.fullmatch(r"[a-z][a-z0-9_]{0,63}", task) or set(counts) != set(AUX_FIELDS):
            raise ValueError("Invalid native auxiliary usage")
        _counts(counts, AUX_FIELDS)
    return totals


if __name__ == "__main__":
    factory = import_module("hermes_state")
    if not isinstance(factory, SessionDBFactory):
        raise RuntimeError("Pinned Hermes SessionDB unavailable")

    raw, target = map(Path, sys.argv[1:])
    db = factory.SessionDB(read_only=True)
    if not isinstance(db, NativeSessionDB):
        raise RuntimeError("Pinned Hermes SessionDB interface unavailable")
    try:
        report = collect_native_usage(db, raw.read_bytes())
    finally:
        db.close()
    with os.fdopen(os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600),
                   "w", encoding="utf-8") as stream:
        json.dump(report, stream, allow_nan=False)
        stream.write("\n")
