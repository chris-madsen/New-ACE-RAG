import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]

class GraphProfileTest(unittest.TestCase):
    def test_native_profile(self) -> None:
        path = ROOT / 'profiles/native-codegraph.yaml'
        self.assertTrue(path.is_file(), 'native MCP profile missing')
        config = json.loads(path.read_text())  # JSON is a YAML subset
        self.assertEqual(set(config), {'mcp_servers'})
        server = config['mcp_servers']['codegraph']
        self.assertEqual(server['command'], '@CODEGRAPH@')
        self.assertEqual(server['args'], ['serve', '--mcp', '--path', '@WORKSPACE@', '--no-telemetry'])
        self.assertEqual(server['cwd'], '@WORKSPACE@')
        self.assertEqual(server['env']['CODEGRAPH_TELEMETRY'], '0')
