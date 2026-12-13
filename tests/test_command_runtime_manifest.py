from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class RuntimeManifestTests(unittest.TestCase):
    def test_native_capabilities_match_compiled_multicall_allowlist(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "manifest.json"
            subprocess.run(
                [sys.executable, str(ROOT / "tools/commands/generate_runtime_manifest.py"),
                 "--root", str(ROOT), "--output", str(output)],
                check=True,
            )
            manifest = json.loads(output.read_text(encoding="utf-8"))
        allowlist = {
            line.strip() for line in (ROOT / "system/commands/native-multicall-commands.txt")
            .read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.lstrip().startswith("#") and line.strip() not in {"[", "]"}
        }
        native = {row["name"].casefold() for row in manifest["commands"] if row["mode"] == "native"}
        self.assertEqual(native, {name.casefold() for name in allowlist})
        self.assertEqual(manifest["native_command_count"], len(allowlist))
        self.assertEqual(manifest["mode_counts"]["native"], len(allowlist))

    def test_native_policy_aliases_match_the_multicall_allowlist(self):
        policy = json.loads((ROOT / "system/commands/compatibility-binary-policy.json").read_text(encoding="utf-8"))
        aliases = {name.casefold() for name in policy["native_build"]["multicall_aliases"]}
        allowlist = {
            line.strip().casefold()
            for line in (ROOT / "system/commands/native-multicall-commands.txt").read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.lstrip().startswith("#") and line.strip() not in {"[", "]"}
        }
        self.assertEqual(aliases, allowlist)

    def test_catalogue_entries_are_not_promoted_to_native_by_name_alone(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "manifest.json"
            subprocess.run(
                [sys.executable, str(ROOT / "tools/commands/generate_runtime_manifest.py"),
                 "--root", str(ROOT), "--output", str(output)],
                check=True,
            )
            manifest = json.loads(output.read_text(encoding="utf-8"))
        rows = {row["name"].casefold(): row for row in manifest["commands"]}
        self.assertNotEqual(rows["apt"]["mode"], "native")
        self.assertNotEqual(rows["powershell"]["mode"], "native")


if __name__ == "__main__":
    unittest.main()
