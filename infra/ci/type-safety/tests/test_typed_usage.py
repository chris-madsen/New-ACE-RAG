"""Property and boundary tests, including actual committed qualification receipts."""
from pathlib import Path
from typing import cast
import unittest

from hypothesis import given, strategies as st
from new_ace.adapters.harbor_usage import HarborUsageReader
from new_ace.domain.usage import Cache, KnownCache, UnknownCache, Usage, UsageReader
from pydantic import ValidationError


class TypedUsageTest(unittest.TestCase):
    @given(st.integers(min_value=0, max_value=10**12),
           st.integers(min_value=0, max_value=10**12),
           st.integers(min_value=0, max_value=10**12))
    def test_counting(self, uncached: int, cached: int, output: int) -> None:
        usage = Usage(uncached + cached, output, KnownCache(cached))
        self.assertEqual(usage.total, uncached + cached + output)
        self.assertEqual(usage.uncached_input(), uncached)

    def test_unknown_not_zero(self) -> None:
        reader: UsageReader = HarborUsageReader()
        usage = reader.read({"n_input_tokens": 10, "n_output_tokens": 3,
                             "n_cache_tokens": None})
        self.assertIsInstance(usage.cache, UnknownCache)
        self.assertIsNone(usage.uncached_input())
        self.assertEqual(usage.total, 13)

    def test_reject_bad_boundary(self) -> None:
        reader = HarborUsageReader()
        for bad in (True, "1", -1, 1.5, None):
            with self.assertRaises(ValidationError):
                _ = reader.read({"n_input_tokens": bad, "n_output_tokens": 0,
                                 "n_cache_tokens": None})
        with self.assertRaises(ValueError):
            _ = reader.read({"n_input_tokens": 1, "n_output_tokens": 0,
                             "n_cache_tokens": 2})
        with self.assertRaises(ValidationError):
            _ = reader.read({"n_input_tokens": 1, "n_output_tokens": 0})
        with self.assertRaises(ValidationError):
            _ = reader.read({"n_input_tokens": 1, "n_output_tokens": 0,
                             "n_cache_tokens": 0, "extra": 1})

    def test_actual_receipts(self) -> None:
        reader = HarborUsageReader()
        root = Path(__file__).resolve().parents[4]
        receipts = sorted((root / "infra/deployment/releases/local-k3s/e2e-results").glob("*.json"))
        self.assertTrue(receipts)
        for path in receipts:
            self.assertGreater(reader.read_evidence(path.read_text()).total, 0)

    def test_usage_rejects_invalid_cache_variant_at_runtime(self) -> None:
        with self.assertRaises(ValueError):
            _ = Usage(10, 5, cast(Cache, cast(object, None)))
