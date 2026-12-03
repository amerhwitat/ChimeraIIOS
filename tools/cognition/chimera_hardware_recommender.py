#!/usr/bin/env python3
"""Evidence-scored hardware recommendations using an optional online source index.

The recurrent scorer is deterministic and untrained. Online research is a separate,
allowlisted metadata-only step; no downloaded driver code or firmware is executed.
"""
from __future__ import annotations
import argparse
import json
import math
import platform
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE_INDEX = ROOT / "build/driver-research/catalog.json"
INDEXER = ROOT / "tools/driver_research/update_catalog.py"

FAMILIES = {
    "gpu": [("Intel", ["xe", "i915"]), ("AMD", ["amdgpu", "radeon"]), ("NVIDIA", ["nouveau"]), ("Virtual", ["virtio_gpu", "qxl", "vmwgfx"])],
    "network": [("Intel", ["igc", "e1000e", "igb", "ixgbe", "i40e", "ice"]), ("Realtek", ["r8169", "r8125", "rtw88", "rtw89"]), ("Qualcomm", ["ath11k_pci", "ath10k_pci", "alx"]), ("Broadcom", ["brcmfmac", "tg3", "bnxt_en"]), ("VMware", ["vmxnet3", "vmxnet", "e1000", "e1000e"]), ("Virtual", ["virtio_net"])],
    "storage": [("NVMe", ["nvme"]), ("AHCI/SATA", ["ahci", "libata"]), ("VirtIO", ["virtio_blk", "virtio_scsi"])],
    "audio": [("Intel HDA/SOF", ["snd_hda_intel", "snd_sof"]), ("USB Audio", ["snd_usb_audio"])],
    "usb": [("xHCI", ["xhci_pci"]), ("USB storage", ["uas", "usb_storage"])],
}

SOURCE_PATHS = {
    "Realtek": ("drivers/net/ethernet/realtek",),
    "Intel": ("drivers/net/ethernet/intel", "drivers/net/wireless/intel/iwlwifi"),
    "Qualcomm": ("drivers/net/ethernet/atheros", "drivers/net/wireless/ath"),
    "Broadcom": ("drivers/net/ethernet/broadcom", "drivers/net/wireless/broadcom"),
    "Virtual": ("drivers/net/virtio_net.c",),
    "VMware": ("drivers/net/vmxnet3",),
}


def recurrent(features: list[float]) -> float:
    """Deterministic recurrent evidence scorer, not a trained neural network."""
    state = [0.0] * 16
    mean = sum(features) / max(1, len(features))
    for _ in range(6):
        state = [math.tanh(0.82 * h + 0.18 * mean + 0.005 * ((i % 5) - 2)) for i, h in enumerate(state)]
    return sum(state) / len(state)


def loaded_modules() -> str:
    try:
        return subprocess.run(["lsmod"], capture_output=True, text=True, timeout=3, check=False).stdout.lower()
    except Exception:
        return ""


def refresh_source_index() -> None:
    if not INDEXER.is_file():
        raise RuntimeError(f"allowlisted source indexer missing: {INDEXER}")
    subprocess.run([sys.executable, str(INDEXER), "--output", str(SOURCE_INDEX)], check=True, timeout=900)


def source_matches(vendor: str, driver_names: list[str], catalog: dict) -> list[dict]:
    paths = SOURCE_PATHS.get(vendor, ())
    matches = []
    for record in catalog.get("sources", []):
        path = record.get("path", "")
        if record.get("status") != "metadata-only-review-required":
            continue
        if any(path.startswith(prefix) for prefix in paths) or any(name in path for name in driver_names):
            matches.append({
                "repository": record.get("repository"),
                "commit": record.get("commit"),
                "path": path,
                "blob_sha": record.get("blob_sha"),
                "url": record.get("html_url"),
                "license_review": record.get("license_policy"),
                "status": "metadata-only-review-required",
            })
        if len(matches) >= 12:
            break
    return matches


def recommend(inventory: dict, catalog: dict | None = None) -> dict:
    catalog = catalog or {}
    blob = json.dumps(inventory, sort_keys=True).lower() + "\n" + "\n".join(
        str(item.get("raw", "")) for item in inventory.get("devices", [])
    ).lower()
    loaded = loaded_modules()
    output = []
    for device_class, vendors in FAMILIES.items():
        for vendor, drivers in vendors:
            hits = sum(blob.count(value.lower()) for value in [vendor, *drivers])
            active = sum(loaded.count(driver.lower()) for driver in drivers)
            sources = source_matches(vendor, drivers, catalog)
            matched_nics = []
            if device_class == "network":
                vendor_ids = {
                    "Intel": {"8086"}, "Realtek": {"10ec"},
                    "Qualcomm": {"168c", "17cb"}, "Broadcom": {"14e4"},
                    "VMware": {"15ad"}, "Virtual": {"1af4"},
                }.get(vendor, set())
                for nic in inventory.get("network", []):
                    module = str(nic.get("bound_module") or nic.get("bound_driver") or "").lower()
                    vendor_id = str(nic.get("vendor_id") or "").lower().removeprefix("0x")
                    by_module = module in {name.lower() for name in drivers}
                    by_vendor_id = vendor_id in vendor_ids
                    if by_module or by_vendor_id:
                        matched_nics.append({
                            "interface": nic.get("interface"),
                            "bus": nic.get("bus"),
                            "vendor_id": nic.get("vendor_id"),
                            "device_id": nic.get("device_id"),
                            "bound_module": module or None,
                            "modalias": nic.get("modalias"),
                            "match_basis": "bound-module" if by_module else "PCI-vendor-id",
                            "binding_state": nic.get("binding_state", "bound" if module else "unknown"),
                        })
            if hits or active or sources or matched_nics:
                source_hits = len(sources)
                score = recurrent([
                    min(1, hits / 3), min(1, active / 2),
                    1 if device_class in blob else 0,
                    1 if platform.system() == "Linux" else 0,
                    min(1, source_hits / 8),
                ])
                output.append({
                    "class": device_class,
                    "vendor_family": vendor,
                    "drivers": drivers,
                    "score": round(score, 6),
                    "evidence": {
                        "inventory_hits": hits,
                        "loaded_module_hits": active,
                        "upstream_source_metadata_hits": source_hits,
                        "matched_interfaces": matched_nics,
                    },
                    "upstream_sources": sources,
                    "action": "review_exact_hardware_id_and_port_native_driver",
                    "automatic_install": False,
                    "evidence_grade": "E1-source-metadata-only" if sources else "E0-model-hypothesis",
                    "driver_status": ("host-bound-reference-only" if any(x.get("bound_module") for x in matched_nics) else "unbound-hardware-reference-only") if matched_nics else "unverified-reference",
                })
    output.sort(key=lambda item: (item["class"], -item["score"], item["vendor_family"]))
    return {
        "schema": "CHIMERA-HARDWARE-RECOMMENDATIONS-2",
        "generated_at": time.time(),
        "model": {
            "type": "deterministic-recurrent-evidence-scorer",
            "trained": False,
            "llm_inference": "not-configured",
            "internet_research": "allowlisted-metadata-index",
            "no_driver_code_execution": True,
        },
        "source_index": {
            "path": str(SOURCE_INDEX) if catalog else None,
            "sources": len(catalog.get("sources", [])),
            "metadata_only": True,
        },
        "policy": "recommend_only_until_explicit_install_policy",
        "policy_details": "Exact device match, per-file license review, signature/hash verification, native hardware tests, rollback plan and explicit user approval are required. Host-bound modules are reference evidence only.",
        "hardware_summary": inventory.get("host", {}),
        "network_inventory": inventory.get("network", []),
        "recommendations": output,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventory", default="")
    parser.add_argument("--output", default="/var/lib/chimera/drivers/ai-recommendations.json")
    parser.add_argument("--source-index", type=Path, default=SOURCE_INDEX)
    parser.add_argument("--refresh-sources", action="store_true", help="query the allowlisted public source metadata index")
    args = parser.parse_args()

    if args.refresh_sources:
        refresh_source_index()
    if args.inventory:
        inventory = json.loads(Path(args.inventory).read_text(encoding="utf-8"))
    else:
        candidates = [Path("/usr/share/chimera/hardware/host_scanner.py"), ROOT / "hardware/host_scanner.py"]
        scanner = next((path for path in candidates if path.exists()), None)
        if scanner is None:
            raise SystemExit("hardware host scanner is not installed")
        inventory = json.loads(subprocess.run([sys.executable, str(scanner)], capture_output=True, text=True, check=True, timeout=30).stdout)

    catalog = {}
    if args.source_index.is_file():
        catalog = json.loads(args.source_index.read_text(encoding="utf-8"))
    result = recommend(inventory, catalog)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
