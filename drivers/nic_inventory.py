#!/usr/bin/env python3
"""Read-only NIC inventory with PCI-ID-aware Koronos driver recommendations.

Supports host inventory on Linux, Windows and macOS. Recommendations are
candidate references only; this tool never downloads, installs or activates
drivers. Native Koronos support requires a HAL driver and hardware testing.
"""
from __future__ import annotations
import argparse
import json
import platform
import subprocess
from pathlib import Path

# PCI IDs are deliberately explicit. VMware's virtual devices can be exposed
# as vmxnet3, legacy vmxnet, or emulated Intel E1000/E1000E depending on the
# virtual-machine hardware configuration.
PCI_DEVICES = {
    ("15ad", "07b0"): ("VMware", "vmxnet3", ["vmxnet3"]),
    ("15ad", "0720"): ("VMware", "vmxnet", ["vmxnet"]),
    ("8086", "100f"): ("Intel-compatible emulated NIC", "e1000", ["e1000"]),
    ("8086", "10d3"): ("Intel-compatible emulated NIC", "e1000e", ["e1000e"]),
    ("1af4", "1000"): ("VirtIO", "virtio-net legacy", ["virtio_net"]),
    ("1af4", "1041"): ("VirtIO", "virtio-net modern", ["virtio_net"]),
    ("1022", "2000"): ("AMD PCnet-compatible emulation", "pcnet32", ["pcnet32"]),
}
VENDOR_FAMILIES = {
    "8086": ("Intel", ["e1000e", "igb", "igc", "ixgbe", "i40e", "ice"]),
    "10ec": ("Realtek", ["r8169", "r8125"]),
    "14e4": ("Broadcom", ["tg3", "bnxt_en"]),
    "15b3": ("NVIDIA/Mellanox", ["mlx4_en", "mlx5_core"]),
    "1af4": ("VirtIO", ["virtio_net"]),
    "1d0f": ("Amazon", ["ena"]),
    "1ae0": ("Google", ["gve"]),
}

def run(args: list[str]) -> str:
    try:
        p = subprocess.run(args, check=False, capture_output=True, text=True, timeout=8)
        return p.stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return ""

def pci_info(device: Path) -> dict:
    out = {}
    for key, name in (("vendor_id", "vendor"), ("device_id", "device"), ("subsystem_vendor_id", "subsystem_vendor"), ("subsystem_device_id", "subsystem_device")):
        try:
            out[key] = (device / name).read_text().strip().lower().replace("0x", "")
        except OSError:
            pass
    try:
        out["pci_bdf"] = device.resolve().name
    except OSError:
        pass
    return out

def linux_inventory(sys_class_net: Path = Path("/sys/class/net"),
                    pci_devices: Path = Path("/sys/bus/pci/devices")) -> list[dict]:
    """Enumerate bound interfaces AND unbound PCI Ethernet controllers.

    The PCI scan is essential: /sys/class/net alone hides NICs without a
    bound network driver. This remains read-only and does not bind drivers.
    """
    result = []
    by_bdf = {}
    if sys_class_net.exists():
        for iface in sorted(sys_class_net.iterdir()):
            if iface.name == "lo":
                continue
            item = {"interface": iface.name, "source": "sysfs-net"}
            for key, filename in (("address", "address"), ("operstate", "operstate"), ("mtu", "mtu")):
                try:
                    item[key] = (iface / filename).read_text().strip()
                except OSError:
                    pass
            device = iface / "device"
            if device.exists():
                item.update(pci_info(device))
                try:
                    item["active_driver"] = (device / "driver").resolve().name
                except OSError:
                    item["active_driver"] = None
                if item.get("pci_bdf"):
                    by_bdf[item["pci_bdf"]] = item
            result.append(item)

    if pci_devices.exists():
        for device in sorted(pci_devices.iterdir()):
            info = pci_info(device)
            try:
                class_code = (device / "class").read_text().strip().lower().replace("0x", "")
            except OSError:
                continue
            # PCI base class 02 = network controller; include Ethernet and
            # other network controllers, not unrelated PCI devices.
            if not class_code.startswith("02"):
                continue
            bdf = info.get("pci_bdf", device.name)
            if bdf in by_bdf:
                by_bdf[bdf]["pci_class"] = class_code
                continue
            item = {"interface": None, "source": "sysfs-pci", "pci_bdf": bdf,
                    "pci_class": class_code, **info, "active_driver": None,
                    "binding_state": "unbound-or-no-netdev"}
            result.append(item)
    for item in result:
        item.setdefault("binding_state", "bound" if item.get("active_driver") else "driver-unknown")
    return result
def windows_inventory() -> list[dict]:
    script = "Get-NetAdapter -IncludeHidden | Select-Object Name,InterfaceDescription,Status,DriverInformation,MacAddress,PnPDeviceID | ConvertTo-Json -Compress"
    raw = run(["powershell", "-NoProfile", "-Command", script])
    if not raw:
        return []
    try:
        data = json.loads(raw)
        if isinstance(data, dict):
            data = [data]
        result = []
        for x in data:
            item = {"interface": x.get("Name"), "description": x.get("InterfaceDescription"),
                    "status": x.get("Status"), "driver": x.get("DriverInformation"),
                    "address": x.get("MacAddress"), "pnp_device_id": x.get("PnPDeviceID"),
                    "source": "Get-NetAdapter"}
            # PCI\\VEN_xxxx&DEV_yyyy identifiers are parsed without assuming
            # that every adapter is a PCI device.
            pnp = str(item.get("pnp_device_id") or "").upper()
            import re
            ven = re.search(r"VEN_([0-9A-F]{4})", pnp)
            dev = re.search(r"DEV_([0-9A-F]{4})", pnp)
            if ven: item["vendor_id"] = ven.group(1).lower()
            if dev: item["device_id"] = dev.group(1).lower()
            result.append(item)
        return result
    except (ValueError, AttributeError):
        return []

def darwin_inventory() -> list[dict]:
    raw = run(["system_profiler", "SPNetworkDataType", "-json"])
    if not raw:
        return []
    try:
        data = json.loads(raw)
        return [{"interface": x.get("_name"), "source": "system_profiler",
                 "details": x} for x in data.get("SPNetworkDataType", [])]
    except (ValueError, AttributeError):
        return []

def recommend(item: dict) -> dict:
    vendor = str(item.get("vendor_id", "")).lower().replace("0x", "")
    device = str(item.get("device_id", "")).lower().replace("0x", "")
    active = str(item.get("active_driver", item.get("driver", "")))
    exact = PCI_DEVICES.get((vendor, device))
    if exact:
        maker, model, candidates = exact
        status = "exact-pci-reference"
    else:
        family = VENDOR_FAMILIES.get(vendor)
        maker, candidates = family if family else ("Unknown", [])
        model = "vendor-family" if family else "unidentified"
        status = "vendor-family-only" if family else "unmatched-needs-identification"
    return {"vendor": maker, "device_profile": model,
            "candidate_driver_families": candidates, "active_driver_observed": active or None,
            "status": status,
            "koronos_native_status": "not-implemented-until-hal-and-hardware-tests-pass",
            "warning": "Reference match is not proof of Koronos ABI compatibility."}

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="emit JSON")
    args = parser.parse_args()
    system = platform.system()
    if system == "Linux": devices = linux_inventory()
    elif system == "Windows": devices = windows_inventory()
    elif system == "Darwin": devices = darwin_inventory()
    else: devices = []
    for item in devices:
        item["recommendation"] = recommend(item)
    report = {"schema": "KORONOS-NIC-INVENTORY-2", "platform": system,
              "read_only": True, "adapter_count": len(devices), "adapters": devices}
    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        print(f"NIC inventory: {system} ({len(devices)} adapters)")
        for item in devices:
            rec = item["recommendation"]
            print(f"- {item.get('interface')}: {item.get('active_driver', item.get('driver', 'driver unknown'))}")
            print(f"  {rec['status']} / {rec['device_profile']}: {', '.join(rec['candidate_driver_families']) or 'no safe match'}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
