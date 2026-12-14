"""Shared credential coordinates, not credential content."""
import inspect
import json
from pathlib import Path
import unittest
from typing import cast
from infra.scripts.harbor_oauth_lease import KubernetesLeaseLock
from infra.scripts.harbor_openbao_oauth import OpenBaoClient

ROOT = Path(__file__).resolve().parents[1]

def mapping(value: object) -> dict[str, object]:
    assert isinstance(value, dict)
    result = cast(dict[object, object], value)
    assert all(isinstance(key, str) for key in result)
    return cast(dict[str, object], result)


class SharedOAuthTest(unittest.TestCase):
    def test_existing_record_and_lock_are_not_cloned(self) -> None:
        binding = mapping(cast(object, json.loads((ROOT / "infra/hermes/shared-oauth.json").read_text())))
        env = mapping(binding["env"])
        kv_path = cast(object, inspect.signature(OpenBaoClient).parameters["kv_path"].default)
        lease_name = cast(object, inspect.signature(KubernetesLeaseLock).parameters["name"].default)
        assert isinstance(kv_path, str) and isinstance(lease_name, str)
        self.assertEqual(env["ACE_HARBOR_OPENBAO_KV_PATH"], kv_path)
        self.assertEqual(mapping(binding["lease"])["name"], lease_name)
        self.assertEqual(mapping(binding["lease"])["namespace"], env["ACE_HARBOR_TRUSTED_NAMESPACE"])
        self.assertEqual(binding["serviceAccount"], {"namespace": "ace-harbor-trusted", "name": "ace-harbor-controller"})
        self.assertEqual(mapping(binding["runtime"])["authFile"], "/run/ace/hermes/auth.json")
        self.assertNotIn("access_token", json.dumps(binding))
        self.assertNotIn("refresh_token", json.dumps(binding))
        task_policy = (ROOT / "infra/k8s/harbor/task-policy.yaml").read_text()
        self.assertIn("name: ace-harbor-controller\n    namespace: ace-harbor-trusted", task_policy)
        self.assertIn("automountServiceAccountToken: false", task_policy)

    def test_runner_candidate_consumes_same_binding(self) -> None:
        binding = mapping(cast(object, json.loads((ROOT / "infra/hermes/shared-oauth.json").read_text())))
        values = (ROOT / "infra/helm/runner-values.yaml").read_text()
        for name, value in mapping(binding["env"]).items():
            self.assertIn(f"          {name}: {value}\n", values)
        name = mapping(binding["serviceAccount"])["name"]
        assert isinstance(name, str)
        self.assertIn("name: " + name, values)
        self.assertIn("path: /run/ace", values)
        self.assertIn("medium: Memory", values)
        self.assertIn("digest: sha256:" + "0" * 64, values)
