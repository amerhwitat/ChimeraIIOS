#!/usr/bin/env python3
"""Read-only NIC inventory and Koronos driver-family recommender.

This tool discovers host-visible adapters. It never downloads, installs, unloads,
or activates a driver. Native Koronos support must be implemented and tested
against the HAL before a recommendation can be promoted to a native driver.
"""
from __future__ import annotations
import argparse
import json
import platform
import re
import subprocess
from pathlib import Path

FAMILIES = [
    {"vendor": "8086", "name": "Intel", "match": ["e1000e", "igb", "igc", "ixgbe", "i40e", "ice", "iwlwifi"]},
    {"vendor": "10ec", "name": "Realtek", "match": ["r8169", "r8125", "rtw88", "rtw89"]},
    {"vendor": "14e4", "name": "Broadcom", "match": ["tg3", "bnxt_en", "brcmfmac", "brcmsmac"]},
    {"vendor": "15b3", "name": "NVIDIA/Mellanox", "match": ["mlx5_core", "mlx4_en"]},
    {"vendor": "1af4", "name": "VirtIO", "match": ["virtio_net"]},
    {"vendor": "1d0f", "name": "Amazon ENA", "match": ["ena"]},
    {"vendor": "1ae0", "name": "Google", "match": ["gve"]},
    {"vendor": "8086", "name": "Intel Wi-Fi", "match": ["iwlwifi"]},
]

def run(args: list[str]) -> str:
    try:
        p = subprocess.run(args, check=False, capture_output=True, text=True, timeout=8)
        return p.stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return ""

def linux_inventory() -> list[dict]:
    result = []
    root = Path("/sys/class/net")
    for iface in sorted(root.iterdir()) if root.exists() else []:
        if iface.name == "lo":
            continue
        item = {"interface": iface.name, "source": "sysfs"}
        for key, file in (("address", "address"), ("operstate", "operstate"), ("mtu", "mtu")):
            try: item[key] = (iface / file).read_text().strip()
            except OSError: pass
        device = iface / "device"
        try:
            item["pci_bdf"] = device.resolve().name
            for key, file in (("vendor_id", "vendor"), ("device_id", "device")):
                item[key] = (device / file).read_text().strip().replace("0x", "")
            driver = device / "driver"
            if driver.exists(): item["active_driver"] = driver.resolve().name
        except OSError:
            pass
        result.append(item)
    return result

def windows_inventory() -> list[dict]:
    raw = run(["powershell", "-NoProfile", "-Command",
      "Get-NetAdapter -IncludeHidden | Select-Object Name,InterfaceDescription,Status,DriverInformation,MacAddress | ConvertTo-Json -Compress"])
    if not raw: return []
    try:
        data = json.loads(raw)
        if isinstance(data, dict): data = [data]
        return [{"interface": x.get("Name"), "description": x.get("InterfaceDescription"),
                 "status": x.get("Status"), "driver": x.get("DriverInformation"),
                 "address": x.get("MacAddress"), "source": "Get-NetAdapter"} for x in data]
    except (ValueError, AttributeError): return []

def darwin_inventory() -> list[dict]:
    raw = run(["system_profiler", "SPNetworkDataType", "-json"])
    if not raw: return []
    try:
        data = json.loads(raw)
        return [{"interface": x.get("_name"), "source": "system_profiler",
                 "details": x} for x in data.get("SPNetworkDataType", [])]
    except (ValueError, AttributeError): return []

def recommend(item: dict) -> dict:
    vendor = str(item.get("vendor_id", "")).lower().replace("0x", "")
    driver = str(item.get("active_driver", ""))
    matches = [x for x in FAMILIES if x["vendor"] == vendor]
    candidates = sorted({m for x in matches for m in x["match"]})
    if driver and driver in candidates:
        status = "host-driver-observed"
    elif candidates:
        status = "candidate-family-only"
    else:
        status = "unmatched-needs-identification"
    return {"status": status, "candidate_driver_families": candidates,
            "warning": "Candidate names are references, not proof of Koronos ABI compatibility."}

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="emit JSON")
    args = parser.parse_args()
    system = platform.system()
    if system == "Linux": devices = linux_inventory()
    elif system == "Windows": devices = windows_inventory()
    elif system == "Darwin": devices = darwin_inventory()
    else: devices = []
    for item in devices: item["recommendation"] = recommend(item)
    report = {"schema": "KORONOS-NIC-INVENTORY-1", "platform": system,
              "read_only": True, "adapter_count": len(devices), "adapters": devices}
    if args.json: print(json.dumps(report, indent=2, sort_keys=True))
    else:
        print(f"NIC inventory: {system} ({len(devices)} adapters)")
        for item in devices:
            print(f"- {item.get('interface')}: {item.get('active_driver', item.get('driver', 'driver unknown'))}")
            print(f"  {item['recommendation']['status']}: {', '.join(item['recommendation']['candidate_driver_families']) or 'no safe match'}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
