import json
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
SRC = (ROOT / "mobile-maintenance/flash_gui.py").read_text(encoding="utf-8")
TRUST = json.loads((ROOT / "mobile-maintenance/trust/approved-keys.json").read_text(encoding="utf-8"))

class SafetyContract(unittest.TestCase):
    def test_flashing_disabled_without_pinned_oem_key(self):
        self.assertEqual(TRUST["approved_key_sha256"], [])

    def test_explicit_partition_allowlist_excludes_security_and_userdata(self):
        m = re.search(r"ALLOWED\s*=\s*\{([^}]+)\}", SRC)
        self.assertIsNotNone(m)
        allowed = set(re.findall(r'"([^"]+)"', m.group(1)))
        self.assertTrue({"boot", "system", "vendor"}.issubset(allowed))
        self.assertTrue({"vbmeta", "frp", "bootloader", "userdata", "persist", "modem"}.isdisjoint(allowed))

    def test_flash_requires_unlocked_matching_fastboot_device(self):
        self.assertIn('self.device.get("mode")=="fastboot"', SRC)
        self.assertIn('self.device.get("product")==self.manifest.get("product")', SRC)
        self.assertIn('"yes","true","1"', SRC)

    def test_oem_signature_and_hash_are_verified(self):
        self.assertIn('["openssl","dgst","-sha256","-verify"', SRC)
        self.assertIn('sha(img)!=item.get("sha256","").lower()', SRC)
        self.assertIn('"Verified OK"', SRC)

    def test_app_backup_inventory_and_restore_are_explicitly_data_limited(self):
        self.assertIn('"pm","list","packages","-3"', SRC)
        self.assertIn('"pm","path",package', SRC)
        self.assertIn('KORONOS-ANDROID-APP-BACKUP-1', SRC)
        self.assertIn('install-multiple', SRC)
        self.assertIn('app-private data and login sessions are not included', SRC)
        self.assertIn('candidate.parents', SRC)

    def test_shared_storage_and_contacts_vcf_backup_are_available(self):
        self.assertIn('def backup_storage(self):', SRC)
        self.assertIn('"DCIM","Pictures","Movies","Music","Documents","Download"', SRC)
        self.assertIn('Contacts VCF', SRC)
        self.assertIn('KORONOS-ANDROID-SHARED-BACKUP-1', SRC)

    def test_tk_event_queue_is_implemented_for_runtime_and_worker_callbacks(self):
        self.assertIn('def post_ui(self, callback):', SRC)
        self.assertIn('def log_async(self, message):', SRC)
        self.assertIn('def _drain_ui_queue(self):', SRC)
        self.assertIn('self.after(50, self._drain_ui_queue)', SRC)
        self.assertIn('self.ui_queue.get_nowait()', SRC)

    def test_shared_storage_restore_is_scoped_and_non_deleting(self):
        self.assertIn('def restore_storage(self):', SRC)
        self.assertIn('KORONOS-ANDROID-SHARED-BACKUP-1', SRC)
        self.assertIn('"push"', SRC)
        self.assertIn('Same-named files may be overwritten; other files are not deleted', SRC)
        self.assertIn('("DCIM","Pictures","Movies","Music","Documents","Download")', SRC)

    def test_no_unlock_or_security_bypass_command(self):
        for forbidden in ("fastboot flashing unlock", "fastboot oem unlock", "--disable-verity", "--disable-verification"):
            self.assertNotIn(forbidden, SRC)

if __name__ == "__main__":
    unittest.main()

# Regression coverage: app/contacts backup is explicit and APK-only restore never claims private-data migration.
