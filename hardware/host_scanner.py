#!/usr/bin/env python3
"""Read-only host hardware inventory; never loads, replaces or unloads a driver."""
import datetime
import json
import os
import platform
import shutil
import subprocess
from pathlib import Path


def run(cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=15).stdout[:200000]
    except Exception:
        return ""


def read_text(path):
    try:
        return Path(path).read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return ""


def linux_network_inventory(sys_class_net="/sys/class/net", pci_devices="/sys/bus/pci/devices"):
    """Return bound interfaces and unbound PCI network controllers, without MAC addresses."""
    root = Path(sys_class_net)
    pci_root = Path(pci_devices)
    rows = []
    by_bdf = {}
    if root.is_dir():
        for iface in sorted(root.iterdir(), key=lambda item: item.name):
            if iface.name == "lo":
                continue
            device_link = iface / "device"
            if not device_link.exists():
                rows.append({
                    "interface": iface.name, "bus": "virtual",
                    "operstate": read_text(iface / "operstate"),
                    "mtu": read_text(iface / "mtu"),
                    "bound_driver": "", "bound_module": "",
                    "vendor_id": "", "device_id": "", "modalias": "",
                })
                continue
            device = device_link.resolve()
            vendor = read_text(device / "vendor") or read_text(device / "idVendor")
            product = read_text(device / "device") or read_text(device / "idProduct")
            driver_path = device / "driver"
            module_path = driver_path / "module"
            driver = driver_path.resolve().name if driver_path.exists() else ""
            module = module_path.resolve().name if module_path.exists() else driver
            bus = "pci" if read_text(device / "vendor") else ("usb" if read_text(device / "idVendor") else "unknown")
            row = {
                "interface": iface.name, "bus": bus,
                "pci_address": device.name if bus == "pci" else "",
                "vendor_id": vendor.lower(), "device_id": product.lower(),
                "subsystem_vendor_id": read_text(device / "subsystem_vendor").lower(),
                "subsystem_device_id": read_text(device / "subsystem_device").lower(),
                "class_code": read_text(device / "class").lower(),
                "modalias": read_text(device / "modalias"),
                "bound_driver": driver, "bound_module": module,
                "operstate": read_text(iface / "operstate"),
                "mtu": read_text(iface / "mtu"), "ifindex": read_text(iface / "ifindex"),
                "binding_state": "bound" if driver else "unbound",
            }
            if bus == "pci" and row["pci_address"]:
                by_bdf[row["pci_address"]] = row
            rows.append(row)

    # Interfaces without a bound netdev are invisible in /sys/class/net.
    # Scan PCI base class 02 separately so the driver recommender can identify
    # unbound Ethernet/network controllers rather than incorrectly reporting
    # that the hardware is absent.
    if pci_root.is_dir():
        for device in sorted(pci_root.iterdir(), key=lambda item: item.name):
            class_code = read_text(device / "class").lower()
            if not class_code.removeprefix("0x").startswith("02"):
                continue
            bdf = device.resolve().name
            if bdf in by_bdf:
                by_bdf[bdf]["class_code"] = class_code
                continue
            driver_path = device / "driver"
            driver = driver_path.resolve().name if driver_path.exists() else ""
            module_path = driver_path / "module"
            module = module_path.resolve().name if module_path.exists() else driver
            rows.append({
                "interface": None, "bus": "pci", "pci_address": bdf,
                "vendor_id": read_text(device / "vendor").lower(),
                "device_id": read_text(device / "device").lower(),
                "subsystem_vendor_id": read_text(device / "subsystem_vendor").lower(),
                "subsystem_device_id": read_text(device / "subsystem_device").lower(),
                "class_code": class_code, "modalias": read_text(device / "modalias"),
                "bound_driver": driver, "bound_module": module,
                "operstate": "", "mtu": "", "ifindex": "",
                "binding_state": "bound-no-netdev" if driver else "unbound",
            })
    return rows

def linux_block_inventory():
    raw = run(["lsblk", "-J", "-o", "NAME,KNAME,PATH,TYPE,SIZE,PHY-SEC,LOG-SEC,MIN-IO,OPT-IO,ROTA,TRAN,FSTYPE,MOUNTPOINTS,MODEL"])
    try:
        return json.loads(raw).get("blockdevices", [])
    except Exception:
        return []


def scan():
    osname = platform.system()
    out = {
        "schema": "chimera-hardware-inventory-v3",
        "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "host": {
            "os": osname,
            "release": platform.release(),
            "machine": platform.machine(),
            "python": platform.python_version(),
            "page_size": getattr(os, "sysconf", lambda *_: 4096)("SC_PAGE_SIZE") if hasattr(os, "sysconf") else 4096,
        },
        "devices": [],
        "network": [],
        "storage": [],
    }
    if osname == "Linux":
        out["host"]["dmi"] = run(["dmidecode", "-t", "system"]) if shutil.which("dmidecode") else ""
        if shutil.which("lspci"):
            out["devices"].append({"class": "pci", "raw": run(["lspci", "-Dnnk"])})
        if shutil.which("lsusb"):
            out["devices"].append({"class": "usb", "raw": run(["lsusb", "-nn"])})
        out["devices"].append({"class": "sysfs", "entries": os.listdir("/sys/devices")[:1000] if os.path.isdir("/sys/devices") else []})
        out["network"] = linux_network_inventory()
        out["storage"] = linux_block_inventory()
    elif osname == "Windows":
        ps = shutil.which("powershell") or shutil.which("pwsh")
        if ps:
            out["devices"].append({"class": "pnp", "raw": run([ps, "-NoProfile", "-Command", "Get-PnpDevice | Select Status,Class,FriendlyName,InstanceId | ConvertTo-Json -Depth 4"])})
            out["host"]["computer"] = run([ps, "-NoProfile", "-Command", "Get-CimInstance Win32_ComputerSystem | ConvertTo-Json -Depth 4"])
            raw = run([ps, "-NoProfile", "-Command", "Get-NetAdapter | Select Name,InterfaceDescription,Status,DriverName,DriverVersion,PnPDeviceID | ConvertTo-Json -Depth 4"])
            try:
                parsed = json.loads(raw) if raw else []
                out["network"] = parsed if isinstance(parsed, list) else ([parsed] if parsed else [])
            except json.JSONDecodeError:
                out["network"] = []
    elif osname == "Darwin":
        out["devices"].append({"class": "system_profiler", "raw": run(["system_profiler", "SPHardwareDataType", "SPPCIDataType", "SPUSBDataType", "SPDisplaysDataType", "SPNetworkDataType"])})
        out["devices"].append({"class": "ioreg", "raw": run(["ioreg", "-l"])})
        out["network"] = [{"platform": "Darwin", "source": "system_profiler", "raw": run(["system_profiler", "SPNetworkDataType"])}]
    return out


if __name__ == "__main__":
    print(json.dumps(scan(), indent=2))
