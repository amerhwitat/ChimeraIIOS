import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/pnp"))
from pnp_manager import build_plan


class PnPManagerTests(unittest.TestCase):
    def test_unbound_vmware_vmxnet3_is_detected_and_recommended_without_install(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            pci = root / "sys/bus/pci/devices/0000:03:00.0"
            pci.mkdir(parents=True)
            (pci / "vendor").write_text("0x15ad\n")
            (pci / "device").write_text("0x07b0\n")
            (pci / "class").write_text("0x020000\n")
            (pci / "modalias").write_text("pci:v000015ADd000007B0\n")
            catalog = root / "nic-reference-catalog.json"
            catalog.write_text(json.dumps({
                "status": "reference-only-not-ported",
                "families": [{
                    "id": "vmware-vmxnet3", "vendor": "VMware",
                    "pci": ["15ad:07b0"], "linux": "vmxnet3",
                    "source": "https://elixir.bootlin.com/linux/v7.2.2/source/drivers/net/vmxnet3",
                }],
            }))
            with patch("pnp_manager.platform.system", return_value="Linux"):
                plan = build_plan(root / "sys", catalog)
            self.assertEqual(plan["devices"][0]["binding_state"], "unbound")
            self.assertEqual(plan["recommendations"][0]["linux_reference_driver"], "vmxnet3")
            self.assertTrue(plan["recommendations"][0]["requires_user_approval"])
            self.assertFalse(plan["recommendations"][0]["installable"])
            self.assertFalse(plan["policy"]["driver_installation_performed"])

    def test_non_network_pci_device_is_not_given_a_nic_driver(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            pci = root / "sys/bus/pci/devices/0000:00:02.0"
            pci.mkdir(parents=True)
            (pci / "vendor").write_text("0x8086\n")
            (pci / "device").write_text("0x1234\n")
            (pci / "class").write_text("0x030000\n")
            catalog = root / "catalog.json"
            catalog.write_text(json.dumps({"status": "reference-only-not-ported", "families": []}))
            with patch("pnp_manager.platform.system", return_value="Linux"):
                plan = build_plan(root / "sys", catalog)
            self.assertEqual(plan["devices"][0]["device_class"], "pci")
            self.assertIsNone(plan["devices"][0]["recommendation"])

    def test_macos_ethernet_pci_device_gets_reference_recommendation(self):
        import subprocess
        payload = {
            "SPPCIDataType": [{
                "_name": "Ethernet Controller",
                "vendor-id": "0x8086",
                "device-id": "0x15f3",
                "class-code": "0x020000",
            }, {
                "_name": "Display Controller",
                "vendor-id": "0x8086",
                "device-id": "0x1234",
                "class-code": "0x030000",
            }]
        }
        family = {
            "id": "intel-ethernet", "vendor": "Intel",
            "linux": "igc", "source": "https://elixir.bootlin.com/linux/v7.2.2/source/drivers/net/ethernet/intel/igc",
        }
        with patch("pnp_manager.subprocess.run", return_value=subprocess.CompletedProcess([], 0, json.dumps(payload), "")):
            from pnp_manager import mac_inventory
            devices = mac_inventory({"8086:15f3": family})
        self.assertEqual(len(devices), 1)
        self.assertEqual(devices[0]["vendor_id"], "8086")
        self.assertEqual(devices[0]["device_id"], "15f3")
        self.assertEqual(devices[0]["recommendation"]["linux_reference_driver"], "igc")
        self.assertTrue(devices[0]["recommendation"]["requires_user_approval"])

    def test_koronos_platform_uses_pci_sysfs_when_exposed(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            pci = root / "sys/bus/pci/devices/0000:03:00.0"
            pci.mkdir(parents=True)
            (pci / "vendor").write_text("0x15ad\\n")
            (pci / "device").write_text("0x07b0\\n")
            (pci / "class").write_text("0x020000\\n")
            catalog = root / "catalog.json"
            catalog.write_text(json.dumps({"status": "reference-only-not-ported", "families": []}))
            with patch("pnp_manager.platform.system", return_value="Koronos"):
                plan = build_plan(root / "sys", catalog)
            self.assertEqual(plan["host"]["status"], "observed")
            self.assertEqual(plan["devices"][0]["vendor_id"], "15ad")

    def test_koronos_without_pci_sysfs_reports_unavailable(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            catalog = root / "catalog.json"
            catalog.write_text(json.dumps({"status": "reference-only-not-ported", "families": []}))
            with patch("pnp_manager.platform.system", return_value="Koronos"):
                plan = build_plan(root / "missing-sys", catalog)
            self.assertEqual(plan["host"]["status"], "unavailable")
            self.assertIn("PCI sysfs", plan["host"]["error"])


if __name__ == "__main__":
    unittest.main()
