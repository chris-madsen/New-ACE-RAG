"""Regression tests for the gate's allowance comparison."""
import unittest

from gate import additions, strict_path, validate_baseline


class RatchetTest(unittest.TestCase):
    def test_exact_diagnostic_multiplicity(self) -> None:
        allowed = {"infra/legacy.py": {"pyright:rule:a": 2}}
        self.assertEqual(additions(allowed, allowed), {})
        self.assertEqual(additions({"infra/legacy.py": {"pyright:rule:a": 3}}, allowed),
                         {"infra/legacy.py": {"pyright:rule:a": 1}})
        self.assertEqual(additions({"infra/legacy.py": {"pyright:rule:b": 1}}, allowed),
                         {"infra/legacy.py": {"pyright:rule:b": 1}})
        self.assertEqual(additions({"infra/new.py": {"pyright:rule:a": 1}}, allowed),
                         {"infra/new.py": {"pyright:rule:a": 1}})

    def test_strict_scope_cannot_receive_allowance(self) -> None:
        for path in ("src/new_ace/domain/usage.py", "infra/ci/type-safety/gate.py",
                     "infra/release/github-app-auth.mjs"):
            self.assertTrue(strict_path(path))
            with self.assertRaises(RuntimeError):
                validate_baseline({path: {"pyright:rule:a": 1}}, None)

    def test_invalid_baseline(self) -> None:
        with self.assertRaises(RuntimeError):
            validate_baseline({"infra/legacy.py": {"pyright:rule:a": -1}}, None)
        with self.assertRaises(ValueError):
            validate_baseline({}, "not-a-sha")
