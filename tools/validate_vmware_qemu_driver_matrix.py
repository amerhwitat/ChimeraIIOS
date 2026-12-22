#!/usr/bin/env python3
"""Validate VM device inventory and honest native-vs-host driver boundaries."""
from __future__ import annotations
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PATH = ROOT / "drivers/virtualization/vmware-qemu-device-matrix.json"
data = json.loads(PATH.read_text(encoding="utf-8"))
assert data["schema_version"] == 1
assert data["os"] in {"ChimeraIIOS", "OctavianOS", "LinuxKoronos"}
assert {"nic", "display", "storage"} <= {x["class"] for x in data["devices"]}
assert len(data["devices"]) >= 15
ids = [(x["vendor_id"], x["device_id"]) for x in data["devices"]]
assert len(ids) == len(set(ids)), "duplicate virtual PCI ID"
assert all(len(x["vendor_id"]) == 4 and len(x["device_id"]) == 4 for x in data["devices"])
if data["kernel_model"] == "Freestanding Koronos":
    boundary = data["execution_boundary"].lower()
    assert "linux" in boundary and ".ko" in boundary
    if data["os"] == "ChimeraIIOS":
        assert any(x["status"] == "inventory_only" for x in data["devices"])
    if data["os"] == "OctavianOS":
        assert any(x["status"] == "native_legacy_virtio_net_existing_qemu_gate" for x in data["devices"])
        assert any(x["status"] == "firmware_framebuffer_fallback_only" for x in data["devices"])
else:
    assert data["os"] == "LinuxKoronos"
    assert "Linux" in data["kernel_model"]
    assert all(x["status"] == "linux_kernel_module_expected_package_or_builtin_best_effort" for x in data["devices"])
print(f"PASS: {data['os']} VM hardware inventory ({len(data['devices'])} devices; NIC/display/storage).")
print("Inventory validation only; it does not prove guest driver runtime acceptance.")
