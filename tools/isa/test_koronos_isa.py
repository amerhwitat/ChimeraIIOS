import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CLI = ROOT / "tools/isa/koronos-isa.py"

class KoronosIsaCliTests(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run([sys.executable, str(CLI), *args], cwd=ROOT, text=True, capture_output=True)

    def test_catalog_reports_catalog_only_scope(self):
        result = self.run_cli("catalog")
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual(data["record_count"], 1613)
        self.assertFalse(data["native_execution_claim"])

    def test_search_returns_sourced_add_forms(self):
        result = self.run_cli("search", "ADD", "--limit", "5")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('"mnemonic": "ADD"', result.stdout)

    def test_rv32i_add_encoding(self):
        result = self.run_cli("encode", "ADD x1, x2, x3")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "0x003100B3")

if __name__ == "__main__":
    unittest.main()
