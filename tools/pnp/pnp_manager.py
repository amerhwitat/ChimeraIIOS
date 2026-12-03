#!/usr/bin/env python3
"""Read-only Plug-and-Play inventory and driver recommendation planner.

The planner never loads, unloads, replaces, or installs a driver. It correlates
PCI IDs with the signed/reference catalog and emits a user-approval queue.
"""
from __future__ import annotations
import argparse
import json
import platform
import re
import subprocess
from pathlib import Path


def read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8").strip()
    except (OSError, UnicodeError):
        return ""


def profile_index(catalog: dict) -> dict:
    profiles = {}
    for family in catalog.get("families", []):
        for pci_id in family.get("pci", []):
            profiles[str(pci_id).lower().removeprefix("0x")] = family
    return profiles


def recommend(vendor: str, device: str, profiles: dict) -> dict | None:
    profile = profiles.get(f"{vendor}:{device}")
    if not profile:
        return None
    return {
        "profile_id": profile.get("id"),
        "vendor": profile.get("vendor"),
        "linux_reference_driver": profile.get("linux"),
        "source": profile.get("source"),
        "status": "reference-only-not-ported",
        "requires_user_approval": True,
        "installable": False,
        "prompt": "Review this candidate and its signed/qualified Koronos package before replacing the current driver.",
    }


def linux_inventory(sysfs: Path, profiles: dict) -> list[dict]:
    devices = sysfs / "bus/pci/devices"
    result = []
    if not devices.is_dir():
        return result
    for device in sorted(devices.iterdir(), key=lambda p: p.name):
        vendor = read(device / "vendor").lower().removeprefix("0x")
        product = read(device / "device").lower().removeprefix("0x")
        class_code = read(device / "class").lower().removeprefix("0x")
        if not vendor or not product:
            continue
        driver_link = device / "driver"
        bound_driver = driver_link.resolve().name if driver_link.exists() else ""
        result.append({
            "pci_address": device.name,
            "vendor_id": vendor,
            "device_id": product,
            "subsystem_vendor_id": read(device / "subsystem_vendor").lower().removeprefix("0x"),
            "subsystem_device_id": read(device / "subsystem_device").lower().removeprefix("0x"),
            "class_code": class_code,
            "modalias": read(device / "modalias"),
            "bound_driver": bound_driver or None,
            "binding_state": "bound" if bound_driver else "unbound",
            "device_class": "network" if class_code.startswith("02") else "pci",
            "recommendation": recommend(vendor, product, profiles) if class_code.startswith("02") else None,
        })
    return result


def windows_inventory(profiles: dict) -> list[dict]:
    command = [
        "powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
        "Get-PnpDevice -PresentOnly | Select-Object Class,FriendlyName,InstanceId,Status | ConvertTo-Json -Compress",
    ]
    completed = subprocess.run(command, capture_output=True, text=True, timeout=30, check=True)
    payload = json.loads(completed.stdout or "[]")
    if isinstance(payload, dict):
        payload = [payload]
    result = []
    for item in payload:
        instance = str(item.get("InstanceId", ""))
        match = re.search(r"PCI\\VEN_([0-9A-F]{4})&DEV_([0-9A-F]{4})", instance, re.I)
        vendor, device = (match.group(1).lower(), match.group(2).lower()) if match else ("", "")
        result.append({
            "name": item.get("FriendlyName"), "class": item.get("Class"),
            "instance_id": instance, "status": item.get("Status"),
            "vendor_id": vendor or None, "device_id": device or None,
            "recommendation": recommend(vendor, device, profiles) if vendor else None,
        })
    return result


def _pci_hex(value) -> str:
    if isinstance(value, int):
        return f"{value:04x}"
    raw = str(value or "").strip().lower()
    if raw.startswith("0x"):
        raw = raw[2:]
    if not raw or not re.fullmatch(r"[0-9a-f]{1,8}", raw):
        return ""
    return raw[-4:].zfill(4)


def _walk_macos_pci(node):
    if isinstance(node, dict):
        yield node
        for value in node.values():
            yield from _walk_macos_pci(value)
    elif isinstance(node, list):
        for value in node:
            yield from _walk_macos_pci(value)


def mac_inventory(profiles: dict) -> list[dict]:
    command = ["system_profiler", "SPPCIDataType", "-json"]
    completed = subprocess.run(command, capture_output=True, text=True, timeout=30, check=True)
    payload = json.loads(completed.stdout or "{}")
    result = []
    seen = set()
    for item in _walk_macos_pci(payload):
        vendor = _pci_hex(item.get("vendor-id") or item.get("vendor_id"))
        device = _pci_hex(item.get("device-id") or item.get("device_id"))
        if not vendor or not device:
            continue
        class_code = str(item.get("class-code") or item.get("class_code") or "").lower().removeprefix("0x")
        name = str(item.get("_name") or item.get("name") or item.get("device_name") or "PCI device")
        is_network = class_code.startswith("02") or bool(re.search(r"ethernet|network|wireless|wi-?fi", name, re.I))
        if not is_network or (vendor, device) in seen:
            continue
        seen.add((vendor, device))
        result.append({
            "name": name,
            "vendor_id": vendor,
            "device_id": device,
            "class_code": class_code or None,
            "device_class": "network",
            "recommendation": recommend(vendor, device, profiles),
        })
    return result

def build_plan(sysfs: Path, catalog_path: Path) -> dict:
    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    if catalog.get("status") != "reference-only-not-ported":
        raise ValueError("Driver catalog must remain reference-only until native qualification")
    profiles = profile_index(catalog)
    system = platform.system()
    try:
        if system in {"Linux", "Koronos"}:
            pci_devices = sysfs / "bus/pci/devices"
            if not pci_devices.is_dir():
                devices, status, error = [], "unavailable", "PCI sysfs is not mounted; native PCI enumeration is not exposed to this scanner"
            else:
                devices = linux_inventory(sysfs, profiles)
                status = "observed" if devices else "no-pci-devices-observed"
                error = None
        elif system == "Windows":
            devices = windows_inventory(profiles)
            status = "observed"
            error = None
        elif system == "Darwin":
            devices = mac_inventory(profiles)
            status = "observed"
            error = None
        else:
            devices, status, error = [], "unsupported-platform", f"unsupported platform: {system}"
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError) as exc:
        devices, status, error = [], "unavailable", str(exc)[:240]
    recommendations = []
    for item in devices:
        candidate = item.get("recommendation")
        if candidate:
            recommendations.append({"pci_address": item.get("pci_address"), **candidate})
    return {
        "schema": "koronos-pnp-plan-v1",
        "mode": "read-only-discovery-and-recommendation",
        "host": {"platform": system, "status": status, "error": error},
        "devices": devices,
        "recommendations": recommendations,
        "policy": {
            "automatic_driver_replacement": False,
            "user_approval_required": True,
            "signature_and_qualification_required": True,
            "rollback_required_before_activation": True,
            "driver_installation_performed": False,
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sysfs", type=Path, default=Path("/sys"))
    parser.add_argument("--catalog", type=Path, default=Path(__file__).resolve().parents[2] / "drivers/catalog/nic-reference-catalog.json")
    parser.add_argument("--output", type=Path, default=Path("-"))
    args = parser.parse_args()
    plan = build_plan(args.sysfs, args.catalog)
    rendered = json.dumps(plan, indent=2, sort_keys=True) + "\n"
    if str(args.output) == "-":
        print(rendered, end="")
    else:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
