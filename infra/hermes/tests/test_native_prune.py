"""Offline regression against the real pinned Hermes compressor; no provider calls."""
import json
import unittest
from unittest.mock import patch
from importlib import import_module
from typing import Protocol, cast, final, runtime_checkable

Message = dict[str, object]

@runtime_checkable
class NativeCompressor(Protocol):
    proactive_prune_tokens: int
    proactive_prune_min_reclaim_tokens: int

    def _prune_old_tool_results(self, messages: list[Message], protect_tail_count: int,
                                *, min_prune_chars: int) -> object: ...

    def prune_tool_results_only(self, messages: list[Message], *, current_tokens: int) -> object: ...

@runtime_checkable
class CompressorFactory(Protocol):
    def ContextCompressor(self, *, model: str, quiet_mode: bool,
                          protect_first_n: int, protect_last_n: int,
                          config_context_length: int) -> object: ...


def checked_result(value: object) -> tuple[list[Message], int]:
    if not isinstance(value, tuple):
        raise AssertionError("Native compressor must return messages and count")
    result = cast(tuple[object, ...], value)
    if len(result) != 2:
        raise AssertionError("Native compressor returned unexpected result")
    messages, count = result
    assert isinstance(messages, list)
    assert type(count) is int and count >= 0
    for message in cast(list[object], messages):
        assert isinstance(message, dict)
        assert all(isinstance(key, str) for key in cast(dict[object, object], message))
    return cast(list[Message], messages), count


def content(message: Message) -> str:
    value = message.get("content", "")
    assert isinstance(value, str)
    return value

def message(role: str, body: str) -> Message:
    return {"role": role, "content": body}

def pair(i: str, name: str, args: dict[str, str], body: str) -> list[Message]:
    return [{"role":"assistant","content":"","tool_calls":[{"id":i,"type":"function",
            "function":{"name":name,"arguments":json.dumps(args)}}]},
            {"role":"tool","tool_call_id":i,"content":body}]

BODY = "unique evidence: " + "line 17 is the binding; " * 500
DUP = "[Duplicate tool output"

@final
class NativePruneTests(unittest.TestCase):
    def setUp(self) -> None:
        with patch("agent.context_compressor.get_model_context_length", return_value=100000):
            factory = import_module("agent.context_compressor")
            assert isinstance(factory, CompressorFactory)
            compressor = factory.ContextCompressor(model="test/model",quiet_mode=True,
                                       protect_first_n=1,protect_last_n=2,
                                       config_context_length=100000)
            assert isinstance(compressor, NativeCompressor)
            self.c = compressor
    def prune(self, m: list[Message]) -> tuple[list[Message], int]:
        snapshot = json.dumps(m)
        method_name = "_prune_old_tool_results"
        native_prune = cast(object, getattr(self.c, method_name))
        assert callable(native_prune)
        r, n = checked_result(native_prune(m, 2, min_prune_chars=8000))
        self.assertEqual(json.dumps(m),snapshot)
        self.assertEqual(len(r),len(m))
        self.assertEqual([x.get("tool_calls") for x in r],[x.get("tool_calls") for x in m])
        return r,n
    def test_protected_skill_not_replaced_by_later_demoted_copy(self) -> None:
        m: list[Message] =[message("user", "start")]+pair("skill","skill_view",{"name":"codebase-memory"},BODY)+pair("copy","read_file",{"path":"skill.md"},BODY)+[message("assistant", "continue")]*12+[message("user", "Follow codebase-memory instructions")]
        r,n=self.prune(m)
        self.assertEqual(r[2]["content"],BODY)
        self.assertTrue(content(r[4]).startswith("[read_file]"))
        self.assertEqual(n,1)
    def test_pending_same_body_delivered_for_both_calls(self) -> None:
        m: list[Message] =[message("user", "run"),{"role":"assistant","content":"","tool_calls":[{"id":i,"type":"function","function":{"name":"read_file","arguments":json.dumps({"path":i})}} for i in ("a","b")]}]
        m.extend({"role":"tool","tool_call_id":i,"content":BODY} for i in ("a","b"))
        r,n=self.prune(m)
        self.assertEqual([r[i]["content"] for i in (2,3)],[BODY,BODY])
        self.assertEqual(n,0)
    def test_old_copies_summarized_with_call_specific_metadata(self) -> None:
        m: list[Message] =[message("user", "start")]+pair("a","read_file",{"path":"a.py"},BODY)+pair("b","read_file",{"path":"b.py"},BODY)+[message("assistant", "done")]*4
        r,n=self.prune(m)
        self.assertIn("a.py", content(r[2]))
        self.assertIn("b.py", content(r[4]))
        self.assertFalse(any(content(x).startswith(DUP) for x in r))
        self.assertEqual(n,2)
    def test_duplicate_small_body_still_removed(self) -> None:
        body="exact small evidence " * 100
        m: list[Message] =[message("user", "start")]+pair("a","read_file",{"path":"a.py"},body)+pair("b","read_file",{"path":"b.py"},body)+[message("assistant", "done")]*3
        r,n=self.prune(m)
        self.assertTrue(content(r[2]).startswith(DUP))
        self.assertEqual(r[4]["content"],body)
        self.assertEqual(n,1)
    def test_proactive_public_entry_preserves_protected_body(self) -> None:
        self.c.proactive_prune_tokens = 1
        self.c.proactive_prune_min_reclaim_tokens = 1
        m: list[Message] = ([message("user", "start")]
             + pair("skill", "skill_view", {"name": "codebase-memory"}, BODY)
             + pair("copy", "read_file", {"path": "skill.md"}, BODY)
             + [message("assistant", "continue")] * 12
             + [message("user", "Follow codebase-memory instructions")])
        r, n = checked_result(self.c.prune_tool_results_only(m, current_tokens=20000))
        self.assertIsNot(r, m)
        self.assertEqual(n, 1)
        self.assertEqual(r[2]["content"], BODY)
        self.assertIn("skill.md", content(r[4]))
        self.assertEqual(m[4]["content"], BODY)

    def test_surrogates_not_false_duplicates(self) -> None:
        a,b="x"*300+"\ud800","x"*300+"\ud801"
        m: list[Message] =[message("user", "start")]+pair("a","read_file",{"path":"a.py"},a)+pair("b","read_file",{"path":"b.py"},b)+[message("assistant", "done")]*3
        r,n=self.prune(m)
        self.assertEqual(r[2]["content"],a)
        self.assertEqual(r[4]["content"],b)
        self.assertEqual(n,0)

if __name__ == "__main__":
    unittest.main()
