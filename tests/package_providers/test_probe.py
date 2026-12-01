#!/usr/bin/env python3
"""Smoke tests for the read-only package-provider probe."""
import json
import subprocess
import sys
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "tools/package-providers/probe-linux-package-providers.py"

def source_text():
    return SCRIPT.read_text(encoding="utf-8")

class ProbeTests(unittest.TestCase):
    def test_probe_emits_schema_and_does_not_require_root(self):
        result = subprocess.run(
            [sys.executable, str(SCRIPT)],
            check=True, capture_output=True, text=True, timeout=10,
        )
        payload = json.loads(result.stdout)
        self.assertEqual(payload["schema_version"], 1)
        self.assertEqual(payload["mode"], "read-only-probe")
        self.assertIn("os", payload)
        self.assertIn("architecture", payload)
        self.assertIn("package_managers", payload)
        self.assertIn("repository_configuration_files", payload)
        self.assertTrue(payload["limitations"])
        # Image-based providers must be distinguishable from mutable RPM frontends.
        self.assertIn("rpm-ostree", source_text())
        self.assertIn("bootc", source_text())
        self.assertIn("aosc-oma", source_text())

    def test_probe_never_invokes_package_mutations(self):
        source = SCRIPT.read_text(encoding="utf-8")
        forbidden = ("apt-get install", "dnf install", "pacman -S", "apk add",
                     "zypper install", "emerge ", "xbps-install ")
        for command in forbidden:
            self.assertNotIn(command, source)

if __name__ == "__main__":
    unittest.main()
