from __future__ import annotations
import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CANDIDATES = [
    ROOT / "services/apache/apache-sync.py",
    ROOT / "vendor/chimera-ii-os/source/services/apache/apache-sync.py",
    ROOT / "rootfs/opt/chimera/apache/apache-sync.py",
]
SOURCE = next((p for p in CANDIDATES if p.is_file()), None)
if SOURCE is None:
    raise RuntimeError("Apache sync implementation not found")
SPEC = importlib.util.spec_from_file_location("apache_sync_under_test", SOURCE)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)

class PublishedDigestTests(unittest.TestCase):
    def test_sha256_exact_length(self):
        value = "a" * 64
        self.assertEqual(MODULE.extract_published_digest(f"SHA256 (pkg.tar.gz) = {value}", "sha256"), value)

    def test_sha512_exact_length(self):
        value = "b" * 128
        self.assertEqual(MODULE.extract_published_digest(value, "sha512"), value)

    def test_rejects_truncated_digest(self):
        with self.assertRaises(ValueError):
            MODULE.extract_published_digest("a" * 63, "sha256")

    def test_rejects_invalid_algorithm(self):
        with self.assertRaises(ValueError):
            MODULE.extract_published_digest("abc", "md5")

if __name__ == "__main__":
    unittest.main()
