"""Shared credential coordinates, not credential content."""
import inspect
import json
from pathlib import Path
import unittest
from infra.scripts.harbor_oauth_lease import KubernetesLeaseLock
from infra.scripts.harbor_openbao_oauth import OpenBaoClient

ROOT = Path(__file__).resolve().parents[1]

class SharedOAuthTest(unittest.TestCase):
    def test_existing_record_and_lock_are_not_cloned(self) -> None:
        binding = json.loads((ROOT / "infra/hermes/shared-oauth.json").read_text())
        env = binding["env"]
        self.assertEqual(env["ACE_HARBOR_OPENBAO_KV_PATH"], inspect.signature(OpenBaoClient).parameters["kv_path"].default)
        self.assertEqual(binding["lease"]["name"], inspect.signature(KubernetesLeaseLock).parameters["name"].default)
        self.assertEqual(binding["lease"]["namespace"], env["ACE_HARBOR_TRUSTED_NAMESPACE"])
        self.assertEqual(binding["serviceAccount"], {"namespace": "ace-harbor-trusted", "name": "ace-harbor-controller"})
        self.assertEqual(binding["runtime"]["authFile"], "/run/ace/hermes/auth.json")
        self.assertNotIn("access_token", json.dumps(binding))
        self.assertNotIn("refresh_token", json.dumps(binding))
        task_policy = (ROOT / "infra/k8s/harbor/task-policy.yaml").read_text()
        self.assertIn("name: ace-harbor-controller\n    namespace: ace-harbor-trusted", task_policy)
        self.assertIn("automountServiceAccountToken: false", task_policy)

    def test_runner_candidate_consumes_same_binding(self) -> None:
        binding = json.loads((ROOT / "infra/hermes/shared-oauth.json").read_text())
        values = (ROOT / "infra/helm/runner-values.yaml").read_text()
        for name, value in binding["env"].items():
            self.assertIn(f"          {name}: {value}\n", values)
        self.assertIn("name: " + binding["serviceAccount"]["name"], values)
        self.assertIn("path: /run/ace", values)
        self.assertIn("medium: Memory", values)
        self.assertIn("digest: sha256:" + "0" * 64, values)
