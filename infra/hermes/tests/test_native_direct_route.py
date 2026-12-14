"""The fixed native endpoint overrides the old shared OAuth row without mutation."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class NativeDirectRouteTest(unittest.TestCase):
    def test_native_pool_auxiliary_and_quota_routes_are_direct(self) -> None:
        endpoint = "https://chatgpt.com/backend-api/codex"
        legacy = "http://legacy.invalid/chatgpt_passthrough/backend-api/codex"
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            profile = home / "profile"
            profile.mkdir()
            auth = profile / "auth.json"
            row = {"id": "fixture", "label": "fixture", "auth_type": "oauth",
                   "source": "manual:device_code", "priority": 0,
                   "access_token": "synthetic-access", "refresh_token": "synthetic-refresh",
                   "base_url": legacy}
            raw = json.dumps({"credential_pool": {"openai-codex": [row]}}).encode()
            auth.write_bytes(raw)
            auth.chmod(0o600)
            (profile / "config.yaml").write_text(
                "model:\n  provider: openai-codex\n  base_url: " + endpoint
                + "\nauth:\n  adopt_external_logins: false\n")
            program = """
from hermes_cli.auth_codex import _codex_pool_route_base_url, _codex_usage_probe_url, resolve_codex_runtime_credentials
from hermes_cli.runtime_provider import _pool_entry_mode_and_url
from agent.auxiliary_client import _codex_base_url_override
from agent.secret_scope import get_secret_str
from hermes_cli.config import load_config_readonly
import os
expected = os.environ["HERMES_CODEX_BASE_URL"]
legacy = "http://legacy.invalid/chatgpt_passthrough/backend-api/codex"
assert get_secret_str("HERMES_CODEX_BASE_URL") == expected
assert _codex_base_url_override() == expected
assert _pool_entry_mode_and_url("openai-codex", None, load_config_readonly()["model"], "", legacy) == ("codex_responses", expected)
assert _codex_pool_route_base_url(legacy) == expected
assert _codex_usage_probe_url(expected) == "https://chatgpt.com/backend-api/wham/usage"
runtime = resolve_codex_runtime_credentials(read_only=True)
assert runtime["base_url"] == expected and runtime["provider"] == "openai-codex"
assert runtime["api_key"] == "synthetic-access"
"""
            env = {"HOME": str(home), "HERMES_HOME": str(profile),
                   "HERMES_CODEX_BASE_URL": endpoint, "PATH": "/usr/bin:/bin",
                   "PYTHONPATH": os.environ.get("PYTHONPATH", "")}
            result = subprocess.run([sys.executable, "-B", "-c", program], env=env,
                                    capture_output=True, text=True, timeout=30, check=False)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(auth.read_bytes(), raw)


if __name__ == "__main__":
    unittest.main()
