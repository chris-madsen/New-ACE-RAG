from contextlib import closing
import concurrent.futures
import importlib.util
import json
import os
from pathlib import Path
import sqlite3
import shutil
import subprocess
import sys
import tempfile
import unittest
from types import ModuleType, SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("routing", ROOT / "integrations/hermes/ace-workspace-routing/__init__.py")
routing = importlib.util.module_from_spec(spec)
spec.loader.exec_module(routing)


class WorktreeRouting(unittest.TestCase):
    def test_harbor_service_endpoint_is_scoped_to_prederived_binding(self):
        endpoint = "http://bifrost.ace-local.svc.cluster.local:8080/chatgpt_passthrough/backend-api/codex"
        self.assertEqual(routing.validate_endpoint(endpoint, harbor=True), endpoint)
        with self.assertRaisesRegex(RuntimeError, "GATEWAY_ENDPOINT_INVALID"):
            routing.validate_endpoint(endpoint)
        for invalid in (
            endpoint.replace(":8080", ":8081"),
            endpoint.replace("bifrost.ace-local.svc.cluster.local", "other.ace-local.svc.cluster.local"),
            "https://chatgpt.com/backend-api/codex",
        ):
            with self.subTest(endpoint=invalid), self.assertRaisesRegex(RuntimeError, "GATEWAY_ENDPOINT_INVALID"):
                routing.validate_endpoint(invalid, harbor=True)

    def test_prederived_gateway_workspace_key_is_loaded_without_rebinding_to_task_root(self):
        derived = bytes.fromhex("a1" * 32)
        with tempfile.TemporaryDirectory() as temporary:
            keyfile = Path(temporary) / "workspace-routing-key"
            keyfile.write_text(derived.hex())
            os.chmod(keyfile, 0o600)
            self.assertEqual(
                routing.workspace_routing_key_for_binding({"routingKeyFile": str(keyfile)}),
                derived,
            )

    def test_remote_workspace_routing_key_matches_the_canonical_host_identity(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = str(Path(temporary).resolve())
            key = bytes.fromhex("5a" * 32)
            host_key = routing.workspace_routing_key(key, "ace-local-workspace-v2", root)
            remote_key = routing.workspace_routing_key_for_identity(
                key, "ace-local-workspace-v2", root)
            self.assertEqual(remote_key, host_key)
            for invalid in ("relative", "/workspace/../repo", "/workspace//repo", "/workspace/repo/"):
                with self.subTest(root=invalid), self.assertRaisesRegex(
                        RuntimeError, "ACE_HERMES_WORKSPACE_ROOT_INVALID"):
                    routing.workspace_routing_key_for_identity(key, "ace-local-workspace-v2", invalid)

    def test_auxiliary_route_uses_native_config_and_rejects_foreign_endpoint(self):
        endpoint = "http://127.0.0.1:8080/chatgpt_passthrough/backend-api/codex"
        canonical = "https://chatgpt.com/backend-api/codex"
        config = {"provider": "openai-codex", "base_url": endpoint}
        calls = []
        def resolve(base):
            calls.append(base)
            return endpoint
        self.assertEqual(routing.configured_auxiliary_endpoint(
            canonical, endpoint, config, resolve), endpoint)
        self.assertEqual(calls, [canonical])
        self.assertEqual(routing.configured_auxiliary_endpoint(
            endpoint + "/", endpoint, config, resolve), endpoint)
        self.assertEqual(calls, [canonical])
        for foreign in ("https://api.openai.com/v1", "http://127.0.0.1:9999/v1", ""):
            with self.subTest(foreign=foreign):
                with self.assertRaisesRegex(RuntimeError, "AUX_ROUTE_DENIED"):
                    routing.configured_auxiliary_endpoint(foreign, endpoint, config, resolve)
        with self.assertRaisesRegex(RuntimeError, "AUX_ROUTE_DENIED"):
            routing.configured_auxiliary_endpoint(canonical, endpoint, config, lambda _: canonical)
        for wrong in ({}, {"provider": "openai", "base_url": endpoint},
                      {"provider": "openai-codex", "base_url": canonical}):
            with self.subTest(config=wrong):
                with self.assertRaisesRegex(RuntimeError, "AUX_PROFILE_ROUTE_MISMATCH"):
                    routing.configured_auxiliary_endpoint(endpoint, endpoint, wrong, resolve)
