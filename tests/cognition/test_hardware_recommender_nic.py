import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOOL = ROOT / "tools/cognition/chimera_hardware_recommender.py"


def test_recommender_uses_exact_host_bound_nic_as_reference_only(tmp_path):
    inventory = {
        "schema": "chimera-hardware-inventory-v3",
        "host": {"os": "Linux", "machine": "x86_64"},
        "devices": [],
        "network": [{
            "interface": "enp0s31f6",
            "bus": "pci",
            "vendor_id": "0x8086",
            "device_id": "0x15f3",
            "bound_driver": "igc",
            "bound_module": "igc",
            "modalias": "pci:v00008086d000015F3",
        }],
        "storage": [],
    }
    source = tmp_path / "inventory.json"
    output = tmp_path / "recommendations.json"
    source.write_text(json.dumps(inventory), encoding="utf-8")
    subprocess.run(
        [sys.executable, str(TOOL), "--inventory", str(source), "--output", str(output)],
        check=True,
    )
    result = json.loads(output.read_text(encoding="utf-8"))
    intel = next(
        item for item in result["recommendations"]
        if item["class"] == "network" and item["vendor_family"] == "Intel"
    )
    assert intel["evidence_grade"] in {"E0-model-hypothesis", "E1-source-metadata-only"}
    assert intel["driver_status"] == "host-bound-reference-only"
    assert intel["evidence"]["matched_interfaces"][0]["interface"] == "enp0s31f6"
    assert intel["evidence"]["matched_interfaces"][0]["device_id"] == "0x15f3"
    assert intel["automatic_install"] is False
    assert result["policy"] == "recommend_only_until_explicit_install_policy"


def test_recommender_identifies_unbound_vmware_pci_nic_without_installing(tmp_path):
    inventory = {
        "schema": "chimera-hardware-inventory-v3",
        "host": {"os": "Linux", "machine": "x86_64"},
        "devices": [],
        "network": [{
            "interface": None, "bus": "pci", "vendor_id": "0x15ad",
            "device_id": "0x07b0", "bound_driver": "", "bound_module": "",
            "binding_state": "unbound", "modalias": "pci:v000015ADd000007B0",
        }],
        "storage": [],
    }
    source = tmp_path / "inventory.json"
    output = tmp_path / "recommendations.json"
    source.write_text(json.dumps(inventory), encoding="utf-8")
    subprocess.run(
        [sys.executable, str(TOOL), "--inventory", str(source), "--output", str(output)],
        check=True,
    )
    result = json.loads(output.read_text(encoding="utf-8"))
    vmware = next(
        item for item in result["recommendations"]
        if item["class"] == "network" and item["vendor_family"] == "VMware"
    )
    assert vmware["drivers"] == ["vmxnet3", "vmxnet", "e1000", "e1000e"]
    assert vmware["driver_status"] == "unbound-hardware-reference-only"
    assert vmware["evidence"]["matched_interfaces"][0]["device_id"] == "0x07b0"
    assert vmware["evidence"]["matched_interfaces"][0]["match_basis"] == "PCI-vendor-id"
    assert vmware["automatic_install"] is False
