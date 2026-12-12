#!/usr/bin/env python3
"""Assert the native command allowlist, C dispatch table and candidate inventory agree."""
from __future__ import annotations
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ALLOWLIST = ROOT / "system/commands/native-multicall-commands.txt"
SOURCE = ROOT / "src/chimera-command-compat/chimera-cmd.c"

def read_allowlist() -> set[str]:
    names = set()
    for raw in ALLOWLIST.read_text(encoding="utf-8").splitlines():
        name = raw.split("#", 1)[0].strip().strip("[]{} ,\\\"")
        if name:
            if name.casefold() in names:
                raise AssertionError(f"duplicate native command: {name}")
            names.add(name.casefold())
    return names

class NativeMulticallContractTests(unittest.TestCase):
    def test_every_allowlisted_command_has_a_real_c_dispatch(self):
        source = SOURCE.read_text(encoding="utf-8")
        dispatch = {
            name.casefold(): function
            for name, function in re.findall(
                r'if\s*\(!strcmp\(cmd,\s*"([^"]+)"\)(?:\s*\|\|\s*!strcmp\(cmd,\s*"[^"]+"\))*\)\s*return\s+(cmd_[A-Za-z0-9_]+)\s*\(',
                source,
            )
        }
        dispatch.pop("chimera-cmd", None)  # the multicall executable itself is not a user command alias
        expected = read_allowlist()
        self.assertGreaterEqual(len(expected), 40)
        self.assertEqual(set(dispatch), expected)
        for name, function in dispatch.items():
            self.assertRegex(source, rf"static\s+int\s+{re.escape(function)}\s*\(")

    def test_candidate_catalog_uses_the_same_native_allowlist(self):
        from tools.commands.import_command_candidates import build, NATIVE
        self.assertEqual(NATIVE, read_allowlist())
        data = build({"linux_bash": sorted(NATIVE | {"unimplemented-example"})}, {}, {})
        implemented = {row["normalized_name"] for row in data["commands"]
                       if row["status"] == "native-implemented"}
        self.assertEqual(implemented, read_allowlist())
        self.assertFalse(next(row for row in data["commands"]
                              if row["normalized_name"] == "unimplemented-example")["execution_allowed"])

if __name__ == "__main__":
    unittest.main()
