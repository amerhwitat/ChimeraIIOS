#!/usr/bin/env python3
"""Keep the native multicall manifest, C dispatch table and generated catalogs aligned."""
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "system/commands/native-multicall-commands.txt"
SOURCE = ROOT / "src/chimera-command-compat/chimera-cmd.c"
CANDIDATES = ROOT / "system/commands/native-command-candidates.json"
RUNTIME = ROOT / "system/commands/command-runtime-capabilities.json"

class NativeCommandManifestTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.commands = [line.split("#", 1)[0].strip() for line in MANIFEST.read_text(encoding="utf-8").splitlines() if line.split("#", 1)[0].strip()]
        cls.source = SOURCE.read_text(encoding="utf-8")

    def test_manifest_names_have_dispatch_entries(self):
        for name in self.commands:
            if name == "[":
                self.assertIn('!strcmp(cmd, "test") || !strcmp(cmd, "[")', self.source)
            else:
                self.assertIn('!strcmp(cmd, "' + name + '")', self.source, name)

    def test_candidate_inventory_matches_manifest(self):
        data = json.loads(CANDIDATES.read_text(encoding="utf-8"))
        self.assertEqual(data["counts"]["native_implemented"], len(self.commands))
        names = {row["normalized_name"] for row in data["commands"] if row["status"] == "native-implemented"}
        self.assertEqual(names, {name.casefold() for name in self.commands})

    def test_runtime_manifest_matches_manifest(self):
        data = json.loads(RUNTIME.read_text(encoding="utf-8"))
        names = {row["name"].casefold() for row in data["commands"] if row["mode"] == "native"}
        self.assertEqual(names, {name.casefold() for name in self.commands})

if __name__ == "__main__":
    unittest.main()
