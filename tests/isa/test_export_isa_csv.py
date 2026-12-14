import csv
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EXPORTER = ROOT / "tools/isa/export_isa_csv.py"
CATALOG = ROOT / "ISA.csv"
DB = ROOT / "isa/isa_database.json"

class IsaCsvExportTests(unittest.TestCase):
    def test_committed_csv_matches_canonical_database_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            generated = Path(tmp) / "ISA.csv"
            subprocess.run([sys.executable, str(EXPORTER), "--database", str(DB),
                            "--output", str(generated)], check=True, cwd=ROOT)
            self.assertEqual(CATALOG.read_bytes(), generated.read_bytes())

    def test_csv_contains_binary_hex_and_source_fields(self):
        with CATALOG.open(encoding="utf-8-sig", newline="") as handle:
            rows = list(csv.DictReader(handle))
        self.assertEqual(len(rows), 154)
        self.assertTrue({"architecture", "mnemonic", "operands", "optional_operands",
                         "encoding_value_binary", "encoding_mask_binary",
                         "encoding_value_hex", "encoding_mask_hex", "source_url"} <= set(rows[0]))
        riscv_add = next(r for r in rows if r["architecture"] == "riscv64" and r["mnemonic"] == "ADD")
        self.assertEqual(riscv_add["encoding_value_hex"], "003100B3")
        self.assertEqual(riscv_add["encoding_mask_hex"], "FE00707F")
        self.assertIn("docs.riscv.org", riscv_add["source_url"])
        self.assertEqual(riscv_add["optional_operands"], "")

if __name__ == "__main__":
    unittest.main()
