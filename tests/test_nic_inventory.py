#!/usr/bin/env python3
"""Offline regression tests for PCI-ID NIC recommendation mapping."""
import importlib.util
import pathlib
import unittest
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
MODULE = ROOT / "drivers" / "nic_inventory.py"
spec = importlib.util.spec_from_file_location("nic_inventory", MODULE)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

class NicProfileTests(unittest.TestCase):
    def test_vmware_vmxnet3_exact_match(self):
        r = mod.recommend({"vendor_id": "15ad", "device_id": "07b0"})
        self.assertEqual(r["device_profile"], "vmxnet3")
        self.assertEqual(r["candidate_driver_families"], ["vmxnet3"])
        self.assertEqual(r["status"], "exact-pci-reference")

    def test_vmware_legacy_vmxnet(self):
        r = mod.recommend({"vendor_id": "15ad", "device_id": "0720"})
        self.assertEqual(r["device_profile"], "vmxnet")
        self.assertIn("vmxnet", r["candidate_driver_families"])

    def test_intel_emulation(self):
        r = mod.recommend({"vendor_id": "8086", "device_id": "100f"})
        self.assertEqual(r["device_profile"], "e1000")

    def test_virtio_modern(self):
        r = mod.recommend({"vendor_id": "1af4", "device_id": "1041"})
        self.assertEqual(r["device_profile"], "virtio-net modern")

    def test_unknown_device_is_not_guessed(self):
        r = mod.recommend({"vendor_id": "ffff", "device_id": "eeee"})
        self.assertEqual(r["status"], "unmatched-needs-identification")
        self.assertEqual(r["candidate_driver_families"], [])

    def test_linux_scan_finds_unbound_pci_nic(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            net = root / "class-net"
            pci = root / "pci-devices"
            net.mkdir()
            dev = pci / "0000:03:00.0"
            dev.mkdir(parents=True)
            (dev / "vendor").write_text("0x15ad")
            (dev / "device").write_text("0x07b0")
            (dev / "class").write_text("0x020000")
            found = mod.linux_inventory(net, pci)
            self.assertEqual(len(found), 1)
            self.assertIsNone(found[0]["interface"])
            self.assertEqual(found[0]["pci_bdf"], "0000:03:00.0")
            self.assertEqual(found[0]["binding_state"], "unbound-or-no-netdev")
            self.assertEqual(mod.recommend(found[0])["device_profile"], "vmxnet3")

    def test_linux_scan_ignores_non_network_pci_devices(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            net = root / "class-net"
            pci = root / "pci-devices"
            net.mkdir()
            dev = pci / "0000:00:02.0"
            dev.mkdir(parents=True)
            (dev / "vendor").write_text("0x8086")
            (dev / "device").write_text("0x1234")
            (dev / "class").write_text("0x030000")
            self.assertEqual(mod.linux_inventory(net, pci), [])

    def test_never_claims_native_support(self):
        r = mod.recommend({"vendor_id": "15ad", "device_id": "07b0"})
        self.assertIn("not-implemented", r["koronos_native_status"])

if __name__ == "__main__":
    unittest.main()
