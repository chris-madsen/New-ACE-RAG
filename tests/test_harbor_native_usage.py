"""Offline regression for malformed usage receipts at the Runner boundary."""
import hashlib
import json
import unittest

from infra.scripts.harbor_native_usage import FIELDS, SCOPE, NativeUsageReport, validate_native_usage


class NativeUsageReceiptTests(unittest.TestCase):
    def test_receipt_requires_valid_identity_and_counters(self) -> None:
        counts = {field: 1 for field in FIELDS}
        sid = "fixture"
        raw = json.dumps({"id": sid, "ended_at": 1.0, **counts}).encode()
        digest = hashlib.sha256(sid.encode()).hexdigest()
        report: NativeUsageReport = {
            "schemaVersion": 1,
            "scope": SCOPE,
            "sessionSha256": hashlib.sha256(raw).hexdigest(),
            "rootSessionIdSha256": digest,
            "tipSessionIdSha256": digest,
            "segments": [{"idSha256": digest, "kind": "primary", **counts}],
            "auxiliaryByTask": {},
        }
        self.assertEqual(validate_native_usage(raw, report), counts)
        active = json.dumps({"id": sid, "ended_at": None, **counts}).encode()
        with self.assertRaisesRegex(ValueError, "still active"):
            validate_native_usage(active, {**report, "sessionSha256": hashlib.sha256(active).hexdigest()})
        invalid: list[object] = []
        bad_reports: tuple[dict[str, object], ...] = (
            {**report, "rootSessionIdSha256": invalid},
            {**report, "segments": [None]},
            {**report, "segments": [{**report["segments"][0], "input_tokens": True}]},
            {**report, "auxiliaryByTask": {"compression": invalid}},
        )
        for bad in bad_reports:
            with self.assertRaises(ValueError):
                validate_native_usage(raw, bad)


if __name__ == "__main__":
    unittest.main()
