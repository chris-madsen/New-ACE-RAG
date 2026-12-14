import json
from pathlib import Path
import unittest
from typing import cast

ROOT = Path(__file__).resolve().parents[1]

def mapping(value: object) -> dict[object, object]:
    assert isinstance(value, dict)
    return cast(dict[object, object], value)


class GraphProfileTest(unittest.TestCase):
    def test_native_profile(self) -> None:
        path = ROOT / 'profiles/native-codegraph.yaml'
        self.assertTrue(path.is_file(), 'native MCP profile missing')
        config = mapping(cast(object, json.loads(path.read_text())))  # JSON is a YAML subset
        self.assertEqual(set(config), {'mcp_servers'})
        server = mapping(mapping(config['mcp_servers'])['codegraph'])
        self.assertEqual(server['command'], '@CODEGRAPH@')
        self.assertEqual(server['args'], ['serve', '--mcp', '--path', '@WORKSPACE@', '--no-telemetry'])
        self.assertEqual(server['cwd'], '@WORKSPACE@')
        self.assertEqual(mapping(server['env'])['CODEGRAPH_TELEMETRY'], '0')
