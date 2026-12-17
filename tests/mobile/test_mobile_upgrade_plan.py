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
from pathlib import Path
from unittest import mock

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
        self.assertIn("Unlocking", str(exc.exception))

    def test_unlocked_bootloader_passes_preflight(self):
        plan = upgrade.load_plan(self.plan())
        upgrade.preflight(plan, {"flash_locked": "0", "fingerprint": "vendor/build"})

    def test_unknown_bootloader_state_fails_closed(self):
        plan = upgrade.load_plan(self.plan())
        with self.assertRaises(upgrade.UpgradeError) as exc:
            upgrade.preflight(plan, {"flash_locked": "", "fingerprint": "vendor/build"})
        self.assertIn("not verified", str(exc.exception))

    def test_apply_rechecks_fastboot_unlock_and_product_before_flash(self):
        plan = upgrade.load_plan(self.plan(expected_product="test-device"))
        facts = {"flash_locked": "0", "device": "test-device", "fingerprint": "vendor/build"}
        calls = []
        def fake_run(args, timeout=None):
            calls.append(args)
            if args == ["fastboot", "devices"]:
                return subprocess.CompletedProcess(args, 0, "ABC123 fastboot\n")
            if args[-2:] == ["getvar", "unlocked"]:
                return subprocess.CompletedProcess(args, 0, "unlocked: yes\n")
            if args[-2:] == ["getvar", "product"]:
                return subprocess.CompletedProcess(args, 0, "product: test-device\n")
            return subprocess.CompletedProcess(args, 0, "")
        with mock.patch.object(upgrade, "run", fake_run), \
                mock.patch.object(upgrade, "require_tool", lambda _name: None), \
                mock.patch.object(upgrade.time, "sleep", lambda _seconds: None):
            upgrade.apply_plan("ABC123", plan, None, facts)
        flash_index = next(i for i, command in enumerate(calls) if "flash" in command)
        self.assertLess(next(i for i, command in enumerate(calls) if command[-2:] == ["getvar", "unlocked"]), flash_index)
        self.assertLess(next(i for i, command in enumerate(calls) if command[-2:] == ["getvar", "product"]), flash_index)

    def test_apply_rehashes_image_before_partition_write(self):
        plan_path = self.plan(expected_product="test-device")
        plan = upgrade.load_plan(plan_path)
        image_path = Path(plan["images"][0]["path"])
        image_path.write_bytes(b"tampered-after-preflight")
        facts = {"flash_locked": "0", "device": "test-device"}
        calls = []
        def fake_run(args, timeout=None):
            calls.append(args)
            if args == ["fastboot", "devices"]:
                return subprocess.CompletedProcess(args, 0, "ABC123 fastboot\n")
            if args[-2:] == ["getvar", "unlocked"]:
                return subprocess.CompletedProcess(args, 0, "unlocked: yes\n")
            if args[-2:] == ["getvar", "product"]:
                return subprocess.CompletedProcess(args, 0, "product: test-device\n")
            return subprocess.CompletedProcess(args, 0, "")
        with mock.patch.object(upgrade, "run", fake_run), \
                mock.patch.object(upgrade, "require_tool", lambda _name: None), \
                mock.patch.object(upgrade.time, "sleep", lambda _seconds: None), \
                self.assertRaisesRegex(upgrade.UpgradeError, "changed after plan validation"):
            upgrade.apply_plan("ABC123", plan, None, facts)
        self.assertFalse(any("flash" in command for command in calls))

    def test_apply_refuses_locked_fastboot_before_any_partition_write(self):
        plan = upgrade.load_plan(self.plan(expected_product="test-device"))
        facts = {"flash_locked": "0", "device": "test-device"}
        calls = []
        def fake_run(args, timeout=None):
            calls.append(args)
            if args == ["fastboot", "devices"]:
                return subprocess.CompletedProcess(args, 0, "ABC123 fastboot\n")
            if args[-2:] == ["getvar", "unlocked"]:
                return subprocess.CompletedProcess(args, 0, "unlocked: no\n")
            return subprocess.CompletedProcess(args, 0, "")
        with mock.patch.object(upgrade, "run", fake_run), \
                mock.patch.object(upgrade, "require_tool", lambda _name: None), \
                mock.patch.object(upgrade.time, "sleep", lambda _seconds: None), \
                self.assertRaises(upgrade.UpgradeError):
            upgrade.apply_plan("ABC123", plan, None, facts)
        self.assertFalse(any("flash" in command for command in calls))

    def test_expected_fingerprint_mismatch_is_refused(self):
        plan = upgrade.load_plan(self.plan(expected_fingerprint="other/build"))
        with self.assertRaises(SystemExit):
            upgrade.preflight(plan, {"flash_locked": "0", "fingerprint": "vendor/build"})


if __name__ == "__main__":
    unittest.main()
