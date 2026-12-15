"""CPU/RAM reservations must not silently become hard benchmark ceilings."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class BenchmarkResourceRequestsTest(unittest.TestCase):
    def test_runner_retains_requests_and_storage_limit_only(self) -> None:
        text = (ROOT / 'infra/helm/runner-values.yaml').read_text()
        requests = text.split('          requests:\n', 1)[1].split('          limits:\n', 1)[0]
        limits = text.split('          limits:\n', 1)[1].split('defaultPodOptions:', 1)[0]
        self.assertIn('cpu:', requests)
        self.assertIn('memory:', requests)
        self.assertNotIn('cpu:', limits)
        self.assertNotIn('memory:', limits)
        self.assertIn('ephemeral-storage: 1Gi', limits)

    def test_task_policy_preserves_isolation_without_cpu_or_ram_ceiling(self) -> None:
        text = (ROOT / 'infra/k8s/harbor/task-policy.yaml').read_text()
        defaults = text.split('      default:\n', 1)[1].split('      defaultRequest:\n', 1)[0]
        requests = text.split('      defaultRequest:\n', 1)[1].split('      max:\n', 1)[0]
        maxima = text.split('      max:\n', 1)[1].split('---', 1)[0]
        for block in (defaults, maxima):
            self.assertNotIn('cpu:', block)
            self.assertNotIn('memory:', block)
            self.assertIn('ephemeral-storage:', block)
        self.assertIn('cpu: 200m', requests)
        self.assertIn('memory: 1Gi', requests)
        self.assertNotIn('limits.cpu:', text)
        self.assertNotIn('limits.memory:', text)
        self.assertIn('requests.cpu:', text)
        self.assertIn('requests.memory:', text)
        self.assertIn('limits.ephemeral-storage:', text)
        self.assertIn('policyTypes: [Ingress, Egress]', text)
        self.assertIn('automountServiceAccountToken: false', text)
        self.assertIn('persistentvolumeclaims: "0"', text)
        self.assertIn('services: "0"', text)
