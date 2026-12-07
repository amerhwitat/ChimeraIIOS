#!/usr/bin/env python3
"""Regression tests for the data-preserving mobile upgrade planner.

These tests never touch a real phone. They exercise the fail-closed plan
validation and the locked-bootloader guard.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import tempfile
import unittest
import subprocess
from unittest.mock import patch
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MODULE = ROOT / "tools/mobile/chimera-mobile-upgrade.py"
spec = importlib.util.spec_from_file_location("chimera_mobile_upgrade", MODULE)
upgrade = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(upgrade)


class MobileUpgradePlanTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.image = self.root / "boot.img"
        self.image.write_bytes(b"chimera-boot-image")
        self.sha = hashlib.sha256(self.image.read_bytes()).hexdigest()

    def tearDown(self):
        self.tmp.cleanup()

    def plan(self, **overrides):
        data = {
            "schema": upgrade.SCHEMA,
            "serial": "ABC123",
            "profile": "test-device",
            "expected_fingerprint": "vendor/build",
            "preserve_userdata": True,
            "images": [
                {"partition": "boot", "path": str(self.image), "sha256": self.sha},
            ],
        }
        data.update(overrides)
        path = self.root / "plan.json"
        path.write_text(json.dumps(data), encoding="utf-8")
        return path

    def test_valid_plan_resolves_hash_and_size(self):
        plan = upgrade.load_plan(self.plan())
        self.assertEqual(plan["images"][0]["partition"], "boot")
        self.assertEqual(plan["images"][0]["sha256"], self.sha)
        self.assertEqual(plan["images"][0]["bytes"], len(b"chimera-boot-image"))

    def test_userdata_partition_is_rejected(self):
        plan = self.plan(images=[{"partition": "userdata", "path": str(self.image), "sha256": self.sha}])
        with self.assertRaises(SystemExit) as exc:
            upgrade.load_plan(plan)
        self.assertIn("user data", str(exc.exception))

    def test_metadata_partition_is_rejected(self):
        plan = self.plan(images=[{"partition": "metadata", "path": str(self.image), "sha256": self.sha}])
        with self.assertRaises(SystemExit):
            upgrade.load_plan(plan)

    def test_preserve_userdata_must_be_true(self):
        with self.assertRaises(SystemExit):
            upgrade.load_plan(self.plan(preserve_userdata=False))

    def test_checksum_mismatch_is_rejected(self):
        plan = self.plan(images=[{"partition": "boot", "path": str(self.image), "sha256": "0" * 64}])
        with self.assertRaises(SystemExit) as exc:
            upgrade.load_plan(plan)
        self.assertIn("SHA-256 mismatch", str(exc.exception))

    def test_duplicate_partitions_are_rejected(self):
        plan = self.plan(images=[
            {"partition": "boot", "path": str(self.image), "sha256": self.sha},
            {"partition": "boot", "path": str(self.image), "sha256": self.sha},
        ])
        with self.assertRaises(SystemExit):
            upgrade.load_plan(plan)

    def test_locked_bootloader_is_refused(self):
        plan = upgrade.load_plan(self.plan())
        with self.assertRaises(SystemExit) as exc:
            upgrade.preflight(plan, {"flash_locked": "1", "fingerprint": ""})
        self.assertIn("official owner-authorized OEM unlock", str(exc.exception))

    def test_unlocked_bootloader_passes_preflight(self):
        plan = upgrade.load_plan(self.plan())
        upgrade.preflight(plan, {"flash_locked": "0", "fingerprint": "vendor/build"})

    def test_expected_fingerprint_mismatch_is_refused(self):
        plan = upgrade.load_plan(self.plan(expected_fingerprint="other/build"))
        with self.assertRaises(SystemExit):
            upgrade.preflight(plan, {"flash_locked": "0", "fingerprint": "vendor/build"})

    def test_unknown_bootloader_state_is_refused(self):
        plan = upgrade.load_plan(self.plan())
        with self.assertRaises(SystemExit) as exc:
            upgrade.preflight(plan, {"flash_locked": "", "fingerprint": "vendor/build"})
        self.assertIn("does not explicitly report flash_locked=0", str(exc.exception))

    @patch.object(upgrade, "fastboot_devices", return_value=["ABC123"])
    @patch.object(upgrade, "run")
    def test_authorized_fastboot_transition_reboots_and_checks_unlock(self, run_mock, devices_mock):
        run_mock.side_effect = [
            subprocess.CompletedProcess(["adb"], 0, ""),
            subprocess.CompletedProcess(["fastboot"], 0, "unlocked: yes"),
        ]
        upgrade.enter_authorized_fastboot("ABC123", timeout=1)
        self.assertEqual(run_mock.call_args_list[0].args[0], ["adb", "-s", "ABC123", "reboot", "bootloader"])
        self.assertEqual(run_mock.call_args_list[1].args[0], ["fastboot", "-s", "ABC123", "getvar", "unlocked"])
        devices_mock.assert_called_once()

    @patch.object(upgrade, "require_tool")
    @patch.object(upgrade, "fastboot_devices", return_value=["ABC123"])
    @patch.object(upgrade, "enter_authorized_fastboot")
    @patch.object(upgrade, "backup")
    @patch.object(upgrade, "run")
    def test_backup_occurs_before_fastboot_write(self, run_mock, backup_mock, enter_mock, devices_mock, require_mock):
        events = []
        backup_mock.side_effect = lambda serial, folder: events.append("backup") or {"archive":"backup.ab","archive_bytes":1}
        enter_mock.side_effect = lambda serial: events.append("fastboot")
        run_mock.side_effect = lambda args, timeout=None: events.append("write" if "flash" in args else "reboot") or subprocess.CompletedProcess(args,0,"")
        plan = upgrade.load_plan(self.plan())
        upgrade.apply_plan("ABC123", plan, self.root / "backup")
        self.assertEqual(events, ["backup", "fastboot", "write", "reboot"])

    def test_expected_fingerprint_is_required(self):
        with self.assertRaises(SystemExit) as exc:
            upgrade.load_plan(self.plan(expected_fingerprint=""))
        self.assertIn("expected_fingerprint", str(exc.exception))


if __name__ == "__main__":
    unittest.main()
