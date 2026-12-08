#!/usr/bin/env python3
"""Boot-target-aware NIC definition and detection for Chimera II OS.

This tool reads Linux sysfs only. It does not call ip/dhclient, does not write
network configuration and does not modify hardware. It produces one JSON
artifact that names the boot target (live/installer/recovery/installed), the
detected platform/hypervisor, every interface with its PCI or bus binding, the
selected driver, and the target's NIC policy.

VMware guests are classified through DMI plus the PCI vendor/device map
(vmxnet3 at 15ad:07b0, e1000/e1000e at 8086:100f/8086:10d3). The freestanding
Koronos ring-3 targets do not yet ship a native NIC driver; this tool is the
Linux-hosted media/installer/recovery/installed implementation and says so in
its output instead of claiming a native microkernel driver.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCHEMA = "CHIMERA-NIC-DEFINITION-1"
CONFIG_SCHEMA = "CHIMERA-NIC-BOOT-TARGETS-1"
TARGETS = ("live", "installer", "recovery", "installed")
TARGET_KEYS = (
    "description",
    "auto_dhcp",
    "persist_config",
    "requires_nic",
    "allow_offline",
    "writes_allowed",
    "failure_mode",
    "evidence",
)
DIAGNOSTIC_BUSES = {"vmbus", "virtio"}


class ProbeError(Exception):
    """Raised for invalid configuration or target selection."""


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


def default_config_path() -> Path:
    override = os.environ.get("CHIMERA_NIC_CONFIG")
    if override:
        return Path(override)
    return repo_root() / "config" / "network" / "nic-boot-targets.json"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    try:
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1 << 20), b""):
                digest.update(chunk)
    except OSError:
        return ""
    return digest.hexdigest()


# ----------------------------------------------------------------- sysfs reads


def _read(path: Path, default: str = "") -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return default


def _read_int(path: Path, default: int = 0) -> int:
    try:
        return int(_read(path, str(default)) or default)
    except ValueError:
        return default


def _norm_pci(value: str) -> str:
    token = (value or "").strip().lower()
    if token.startswith("0x"):
        token = token[2:]
    return token.zfill(4)[:4] if token else ""


def _uevent(device: Path) -> dict[str, str]:
    fields: dict[str, str] = {}
    for line in _read(device / "uevent").splitlines():
        if "=" in line:
            key, value = line.split("=", 1)
            fields[key.strip()] = value.strip()
    return fields


def read_driver(device: Path) -> str:
    """Return the bound driver name from uevent, a sysfs symlink or a fixture file."""
    if not device.exists():
        return "unknown"
    uevent = _uevent(device)
    if uevent.get("DRIVER"):
        return uevent["DRIVER"]
    link = device / "driver"
    try:
        if link.is_symlink():
            return link.resolve().name
    except OSError:
        pass
    text = _read(link)
    if text and "/" not in text and "\n" not in text:
        return text
    return "unknown"


def read_bus(device: Path, uevent: dict[str, str] | None = None) -> str:
    if not device.exists():
        return "unknown"
    subsystem = device / "subsystem"
    try:
        if subsystem.is_symlink():
            return subsystem.resolve().name
    except OSError:
        pass
    text = _read(subsystem)
    if text and "/" not in text:
        return text
    fields = uevent if uevent is not None else _uevent(device)
    modalias = fields.get("MODALIAS", "")
    if modalias.startswith("vmbus:"):
        return "vmbus"
    if modalias.startswith("pci:") or "PCI_ID" in fields:
        return "pci"
    if modalias.startswith("usb:") or "PRODUCT" in fields:
        return "usb"
    if modalias.startswith("platform:"):
        return "platform"
    return "unknown"


def read_pci(device: Path) -> dict[str, str]:
    if not device.exists():
        return {"vendor": "", "device": "", "id": "", "subsystem": ""}
    uevent = _uevent(device)
    vendor = ""
    device_id = ""
    pci_id = uevent.get("PCI_ID", "")
    if ":" in pci_id:
        vendor, device_id = pci_id.split(":", 1)
    if not vendor:
        vendor = _read(device / "vendor")
    if not device_id:
        device_id = _read(device / "device")
    vendor = _norm_pci(vendor)
    device_id = _norm_pci(device_id)
    return {
        "vendor": vendor,
        "device": device_id,
        "id": f"{vendor}:{device_id}" if vendor and device_id else "",
        "subsystem": uevent.get("PCI_SUBSYS_ID", "").lower(),
    }


# -------------------------------------------------------------------- platform


def detect_platform(config: dict[str, Any], dmi_base: Path) -> dict[str, Any]:
    vendor = _read(dmi_base / "sys_vendor")
    product = _read(dmi_base / "product_name")
    board = _read(dmi_base / "board_vendor")
    bios = _read(dmi_base / "bios_vendor")
    blob = " | ".join(part for part in (vendor, product, board, bios) if part).lower()
    hypervisor = "bare_metal"
    matched = ""
    for name, spec in config.get("hypervisors", {}).items():
        if name == "bare_metal":
            continue
        for marker in list(spec.get("dmi_vendors", [])) + list(spec.get("dmi_products", [])):
            if marker and marker.lower() in blob:
                hypervisor = name
                matched = marker
                break
        if hypervisor != "bare_metal":
            break
    return {
        "hypervisor": hypervisor,
        "vendor": vendor,
        "product": product,
        "board_vendor": board,
        "bios_vendor": bios,
        "dmi_source": "sysfs" if blob else "unavailable",
        "matched_marker": matched,
    }


def infer_hypervisor(raw_nics: list[dict[str, Any]], config: dict[str, Any]) -> str:
    vendor_map: dict[str, str] = {}
    for name, spec in config.get("hypervisors", {}).items():
        if name == "bare_metal":
            continue
        for vendor in spec.get("pci_vendors", []):
            vendor_map[_norm_pci(vendor)] = name
    for nic in raw_nics:
        vendor = nic["pci"]["vendor"]
        if vendor and vendor in vendor_map:
            return vendor_map[vendor]
        if nic["bus"] in config.get("hypervisors", {}).get("hyperv", {}).get("buses", []):
            return "hyperv"
    if any(nic["driver"] == "vmxnet3" for nic in raw_nics):
        return "vmware"
    return "bare_metal"


# --------------------------------------------------------------- NIC inventory


def scan_interfaces(base: Path = Path("/sys/class/net")) -> list[dict[str, Any]]:
    """Enumerate every interface under a sysfs net class directory."""
    nics: list[dict[str, Any]] = []
    if not base.is_dir():
        return nics
    virtual_vendors = {"15ad", "1af4", "80ee", "0b1b"}
    for entry in sorted(base.iterdir(), key=lambda item: item.name):
        name = entry.name
        device = entry / "device"
        physical = device.exists()
        uevent = _uevent(device) if physical else {}
        pci = read_pci(device)
        bus = read_bus(device, uevent)
        driver = read_driver(device)
        iface_type = _read_int(entry / "type", 1)
        loopback = name == "lo" or iface_type == 772
        wireless = (entry / "wireless").exists() or (entry / "phy80211").exists()
        hypervisor_bus = bus in DIAGNOSTIC_BUSES
        virtual = (
            not physical
            or hypervisor_bus
            or pci["vendor"] in virtual_vendors
        )
        nic = {
            "name": name,
            "mac": _read(entry / "address"),
            "driver": driver or "unknown",
            "bus": bus,
            "pci": pci,
            "operstate": _read(entry / "operstate", "unknown"),
            "carrier": _read(entry / "carrier", "unknown"),
            "speed_mbps": _read(entry / "speed", "unknown"),
            "mtu": _read_int(entry / "mtu", 0),
            "type": iface_type,
            "wireless": wireless,
            "loopback": loopback,
            "physical": physical,
            "virtual": virtual,
            "adapter": None,
            "recommended_driver": None,
            "vmware_adapter": None,
            "class": "loopback" if loopback else ("wireless" if wireless else ("virtual" if virtual else "physical")),
            "install_usable": physical and driver not in ("", "unknown") and not loopback,
        }
        nics.append(nic)
    return nics


def classify_nic(
    nic: dict[str, Any],
    config: dict[str, Any],
    platform_info: dict[str, Any],
) -> dict[str, Any]:
    driver_map = config.get("driver_map", {})
    bus_map = config.get("bus_driver_map", {})
    entry = driver_map.get(nic["pci"]["id"])
    bus_entry = bus_map.get(f"{nic['bus']}:{nic['driver']}")
    vendor_hypervisor = None
    adapter = None
    recommended = None
    virtual = bool(nic["virtual"])
    if entry:
        adapter = entry.get("adapter")
        recommended = entry.get("driver")
        vendor_hypervisor = entry.get("hypervisor")
        virtual = bool(entry.get("virtual")) or virtual
    elif bus_entry:
        adapter = bus_entry.get("adapter")
        recommended = nic["driver"]
        vendor_hypervisor = bus_entry.get("hypervisor")
        virtual = True
    hypervisor = vendor_hypervisor or platform_info.get("hypervisor") or "bare_metal"
    if platform_info.get("hypervisor") == "bare_metal" and vendor_hypervisor is None and nic["physical"]:
        virtual = False
    elif hypervisor != "bare_metal" and nic["physical"]:
        # Emulated adapters inside a hypervisor are virtual even when their PCI
        # vendor/device id matches a physical Intel/Realtek part.
        virtual = True
    is_vmware_adapter = nic["pci"]["vendor"] == "15ad" or (
        hypervisor == "vmware" and nic["driver"] in ("vmxnet3", "e1000", "e1000e")
    )
    nic["adapter"] = adapter
    nic["recommended_driver"] = recommended
    nic["virtual"] = virtual
    nic["vmware_adapter"] = adapter if is_vmware_adapter else None
    nic["hypervisor"] = hypervisor
    if nic["loopback"]:
        nic["class"] = "loopback"
    elif nic["pci"]["vendor"] == "15ad" or (hypervisor == "vmware" and nic["physical"]):
        nic["class"] = "vmware"
    elif nic["wireless"]:
        nic["class"] = "wireless"
    elif virtual:
        nic["class"] = "virtual"
    else:
        nic["class"] = "physical"
    nic["install_usable"] = bool(
        nic["physical"] and nic["driver"] not in ("", "unknown") and not nic["loopback"]
    )
    return nic


# ----------------------------------------------------------------- definition


def load_config(path: Path | None = None) -> dict[str, Any]:
    config_path = path or default_config_path()
    try:
        config = json.loads(config_path.read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        raise ProbeError(f"configuration not found: {config_path}") from error
    except json.JSONDecodeError as error:
        raise ProbeError(f"configuration is not valid JSON: {config_path}: {error}") from error
    validate_config(config)
    return config


def validate_config(config: dict[str, Any]) -> None:
    if config.get("schema") != CONFIG_SCHEMA:
        raise ProbeError(f"configuration schema must be {CONFIG_SCHEMA}")
    targets = config.get("targets")
    if not isinstance(targets, dict):
        raise ProbeError("configuration targets must be an object")
    missing = [name for name in TARGETS if name not in targets]
    if missing:
        raise ProbeError("configuration is missing boot targets: " + ", ".join(missing))
    for name in TARGETS:
        policy = targets[name]
        absent = [key for key in TARGET_KEYS if key not in policy]
        if absent:
            raise ProbeError(f"target {name} is missing keys: {', '.join(absent)}")
        for key in ("auto_dhcp", "persist_config", "requires_nic", "allow_offline", "writes_allowed"):
            if not isinstance(policy[key], bool):
                raise ProbeError(f"target {name}.{key} must be a boolean")
        if policy["persist_config"] and not policy["writes_allowed"]:
            raise ProbeError(f"target {name} persists configuration but forbids writes")
        if not isinstance(policy["evidence"], list) or not policy["evidence"]:
            raise ProbeError(f"target {name}.evidence must be a non-empty list")
    if config["targets"]["recovery"]["writes_allowed"]:
        raise ProbeError("recovery must remain read-only")
    if not config["targets"]["installer"]["requires_nic"]:
        raise ProbeError("installer must require a NIC unless an explicit offline plan is requested")
    hypervisors = config.get("hypervisors")
    if not isinstance(hypervisors, dict) or "bare_metal" not in hypervisors:
        raise ProbeError("configuration must define hypervisors.bare_metal")
    for pci_id, entry in config.get("driver_map", {}).items():
        if ":" not in pci_id:
            raise ProbeError(f"driver_map key is not a PCI id: {pci_id}")
        for key in ("driver", "adapter", "virtual", "source"):
            if key not in entry:
                raise ProbeError(f"driver_map[{pci_id}] is missing {key}")


def build_definition(
    target: str,
    *,
    config: dict[str, Any] | None = None,
    config_path: Path | None = None,
    base: Path = Path("/sys/class/net"),
    dmi_base: Path = Path("/sys/class/dmi/id"),
    offline: bool = False,
    require_nic: bool = False,
    host: str | None = None,
) -> dict[str, Any]:
    config = config or load_config(config_path)
    if target not in config["targets"]:
        raise ProbeError(f"unknown target {target!r}; expected one of {', '.join(TARGETS)}")
    policy = dict(config["targets"][target])
    policy["target"] = target
    if offline and not policy.get("allow_offline", False):
        raise ProbeError(f"target {target} does not allow offline mode")

    raw_nics = scan_interfaces(base)
    platform_info = detect_platform(config, dmi_base)
    if platform_info["hypervisor"] == "bare_metal":
        inferred = infer_hypervisor(raw_nics, config)
        if inferred != "bare_metal":
            platform_info["hypervisor"] = inferred
            platform_info["inferred_from"] = "pci"
    nics = [classify_nic(nic, config, platform_info) for nic in raw_nics]
    usable = [nic for nic in nics if nic["install_usable"]]

    errors: list[str] = []
    warnings: list[str] = []
    nic_required = require_nic or (policy["requires_nic"] and not offline)
    if nic_required and not usable:
        errors.append(
            "nic_missing: no device-bound network interface was detected; "
            + (
                "pass --offline to plan an offline install explicitly"
                if target == "installer"
                else "attach a supported NIC or check the hypervisor adapter"
            )
        )
    elif not usable:
        if offline and target == "installer":
            warnings.append("offline_mode: installer plan will proceed without a detected NIC")
        else:
            warnings.append("nic_missing: no device-bound network interface was detected; target continues in degraded mode")
    if usable and all(nic["operstate"] == "down" for nic in usable):
        warnings.append("nic_link_down: detected interface(s) have no carrier yet")

    vmware_spec = config.get("hypervisors", {}).get("vmware", {})
    vmware_adapters = [nic["vmware_adapter"] for nic in nics if nic["vmware_adapter"]]
    vmware = {
        "host": platform_info["hypervisor"] == "vmware",
        "adapters": vmware_adapters,
        "recommended": None,
        "host_tooling": vmware_spec.get("host_tooling"),
        "host_env": vmware_spec.get("host_env"),
        "note": vmware_spec.get("note"),
    }
    if platform_info["hypervisor"] == "vmware":
        has_vmxnet3 = any(nic["driver"] == "vmxnet3" for nic in nics)
        vmware["recommended"] = "vmxnet3" if has_vmxnet3 else vmware_spec.get("default_adapter")
        if not has_vmxnet3:
            warnings.append(
                "vmware_no_vmxnet3: VMware guest is not using vmxnet3; "
                "set CHIMERA_VM_NIC=vmxnet3 in the host helper for the recommended adapter"
            )

    status = "blocked" if errors else ("degraded" if warnings else "ready")

    recommendations: list[str] = []
    if platform_info["hypervisor"] == "vmware":
        recommendations.append(
            "VMware host: use vmxnet3 for the guest NIC (host tooling sets CHIMERA_VM_NIC=vmxnet3)."
        )
    if target == "live":
        recommendations.append("Live mode writes no persistent NIC configuration; DHCP is best effort.")
    elif target == "installer":
        recommendations.append(
            "Installer: review `python3 tools/installer/nic_first_plan.py plan --disk <id>` before any storage write."
        )
    elif target == "recovery":
        recommendations.append("Recovery is read-only: NIC inventory only, no DHCP and no configuration writes.")
    elif target == "installed":
        recommendations.append("Installed system: systemd-networkd owns persistent configuration; inspect with networkctl.")
    if not usable:
        recommendations.append("Attach a supported NIC or pass --offline for an explicitly offline install plan.")

    definition = {
        "schema": SCHEMA,
        "generated_at": now_iso(),
        "host": host or platform.node(),
        "target": target,
        "source": "sysfs",
        "sysfs": str(base),
        "dmi": str(dmi_base),
        "status": status,
        "offline": offline,
        "policy": policy,
        "platform": platform_info,
        "nics": nics,
        "vmware": vmware,
        "errors": errors,
        "warnings": warnings,
        "recommendations": recommendations,
        "native_kernel_nic": config.get("native_kernel_nic", {}),
        "config_schema": config.get("schema"),
        "config_sha256": sha256_file(config_path) if config_path else "",
        "evidence": {
            "nic_count": len([nic for nic in nics if not nic["loopback"]]),
            "usable_nic_count": len(usable),
            "vmware_guest": platform_info["hypervisor"] == "vmware",
            "dmi": platform_info["dmi_source"],
            "native_kernel_nic_implemented": bool(config.get("native_kernel_nic", {}).get("implemented")),
        },
    }
    return definition


# ----------------------------------------------------------------------- CLI


def _write(payload: dict[str, Any], out: str | None, quiet: bool) -> None:
    text = json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=False)
    if out:
        Path(out).parent.mkdir(parents=True, exist_ok=True)
        Path(out).write_text(text + "\n", encoding="utf-8")
    if not quiet:
        print(text)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Detect and define NICs for a Chimera II OS boot target")
    sub = parser.add_subparsers(dest="command", required=True)

    probe = sub.add_parser("probe", help="emit a NIC definition for one boot target")
    probe.add_argument("--target", required=True, choices=TARGETS)
    probe.add_argument("--config")
    probe.add_argument("--base", default="/sys/class/net")
    probe.add_argument("--dmi", default="/sys/class/dmi/id")
    probe.add_argument("--offline", action="store_true")
    probe.add_argument("--require-nic", action="store_true")
    probe.add_argument("--out")
    probe.add_argument("--quiet", action="store_true")

    validate = sub.add_parser("validate-config", help="validate the boot-target configuration")
    validate.add_argument("--config")
    validate.add_argument("--quiet", action="store_true")

    args = parser.parse_args(argv)
    try:
        if args.command == "validate-config":
            path = Path(args.config) if args.config else default_config_path()
            config = load_config(path)
            _write(
                {
                    "schema": config["schema"],
                    "valid": True,
                    "targets": sorted(config["targets"]),
                    "hypervisors": sorted(config["hypervisors"]),
                    "driver_map_entries": len(config.get("driver_map", {})),
                    "config_sha256": sha256_file(path),
                },
                None,
                args.quiet,
            )
            return 0
        config_path = Path(args.config) if args.config else default_config_path()
        definition = build_definition(
            args.target,
            config_path=config_path,
            base=Path(args.base),
            dmi_base=Path(args.dmi),
            offline=args.offline,
            require_nic=args.require_nic,
        )
        _write(definition, args.out, args.quiet)
        return 3 if definition["status"] == "blocked" else 0
    except ProbeError as error:
        print(f"nic-probe: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
