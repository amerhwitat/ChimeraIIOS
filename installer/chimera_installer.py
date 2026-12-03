#!/usr/bin/env python3
"""Chimera II OS adaptive installer planner.

Inventory-first and non-destructive. This program builds a reviewable install
plan; it does not partition disks, format filesystems, enroll Secure Boot keys,
install bootloaders, or replace drivers.
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import subprocess
import uuid
from datetime import datetime, timezone
from pathlib import Path

EDITIONS = {
    "desktop": {"purpose": "Aurora Wayland Glass workstation", "arch": ["x86_64", "arm64"], "uefi": True},
    "server": {"purpose": "routing, services, storage and compute", "arch": ["x86_64", "arm64", "riscv64"], "uefi": True},
    "mobile": {"purpose": "mobile hardware profile", "arch": ["arm64"], "uefi": True},
    "edge": {"purpose": "edge/network/AI node", "arch": ["x86_64", "arm64", "riscv64"], "uefi": True},
    "iot": {"purpose": "constrained embedded/IoT node", "arch": ["arm64", "riscv64"], "uefi": False},
    "cvel": {"purpose": "virtualized CVEL/experimental edition", "arch": ["x86_64", "arm64", "riscv64"], "uefi": True},
}


def run(cmd):
    try:
        result = subprocess.run(cmd, text=True, stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, timeout=4, check=False)
        return result.stdout.strip()
    except Exception:
        return ""


def read_kv(path):
    values = {}
    try:
        for line in Path(path).read_text(encoding="utf-8", errors="replace").splitlines():
            if "=" in line:
                key, value = line.split("=", 1)
                values[key.strip()] = value.strip()
    except OSError:
        pass
    return values


def read_text(path):
    try:
        return Path(path).read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return None


def network_inventory():
    result = []
    root = Path("/sys/class/net")
    if not root.exists():
        return result
    for item in sorted(root.iterdir()):
        name = item.name
        if name == "lo":
            continue
        device = item / "device"
        try:
            driver = (device / "driver").resolve().name
        except OSError:
            driver = None
        result.append({
            "name": name,
            "mac": read_text(item / "address"),
            "operstate": read_text(item / "operstate"),
            "speed_mbps": read_text(item / "speed"),
            "wireless": (item / "wireless").exists(),
            "driver": driver,
            "pci_vendor": read_text(device / "vendor"),
            "pci_device": read_text(device / "device"),
            "subsystem_vendor": read_text(device / "subsystem_vendor"),
            "subsystem_device": read_text(device / "subsystem_device"),
        })
    return result


def inventory():
    sysname = platform.system().lower()
    machine = platform.machine().lower()
    if Path("/sys/firmware/efi").exists():
        firmware = "uefi"
    elif sysname == "windows":
        firmware = "uefi_or_bios"
    else:
        firmware = "bios_or_unknown"
    memory = None
    if Path("/proc/meminfo").exists():
        for line in Path("/proc/meminfo").read_text(errors="ignore").splitlines():
            if line.startswith("MemTotal:"):
                memory = int(line.split()[1]) * 1024
                break
    disks = []
    if sysname == "linux":
        # Ask lsblk for a broad inventory, but intersect with the columns
        # supported by this util-linux version so one optional field cannot
        # make the entire disk scan fail on older rescue images.
        available = set()
        columns_raw = run(["lsblk", "--list-columns", "--json"])
        try:
            available = {str(row.get("name", "")).upper()
                         for row in json.loads(columns_raw).get("columns", [])}
        except (ValueError, AttributeError, TypeError):
            pass
        requested = [
            "NAME", "PATH", "SIZE", "TYPE", "FSTYPE", "FSVER", "MOUNTPOINTS",
            "MODEL", "VENDOR", "TRAN", "ROTA", "RO", "RM", "PTTYPE",
            "PARTTYPE", "PARTLABEL", "PARTUUID", "UUID", "LABEL", "WWN",
            "SERIAL", "PKNAME", "LOG-SEC", "PHY-SEC",
        ]
        columns = [name for name in requested if not available or name in available]
        raw = run(["lsblk", "-J", "-b", "-o", ",".join(columns)]) or "{}"
        try:
            disks = json.loads(raw).get("blockdevices", [])
        except (ValueError, AttributeError):
            disks = []
        # Retain a clear top-level inventory of whole disks while preserving
        # lsblk's nested partition tree and all discovered filesystem facts.
        for disk in disks:
            if isinstance(disk, dict):
                disk.setdefault("device_class", "disk" if disk.get("type") == "disk" else "block-device")
                disk.setdefault("media_hint", (
                    "ssd-or-nvme" if str(disk.get("tran", "")).lower() == "nvme"
                    or disk.get("rota") in (False, 0, "0") else
                    "rotational" if disk.get("rota") in (True, 1, "1") else "unknown"
                ))
    elif sysname == "windows":
        powershell = shutil.which("powershell") or shutil.which("pwsh")
        if powershell:
            # Read-only inventory: never call Clear-Disk, Initialize-Disk,
            # Set-Partition, Format-Volume, or Set-Disk from discovery.
            script = (
                "$ErrorActionPreference='Stop'; "
                "$rows=@(Get-Disk | ForEach-Object { "
                "$d=$_; $parts=@(Get-Partition -DiskNumber $d.Number -ErrorAction SilentlyContinue | "
                "ForEach-Object { $p=$_; $v=Get-Volume -Partition $p -ErrorAction SilentlyContinue; "
                "[pscustomobject]@{Number=$p.PartitionNumber;Size=$p.Size;Type=$p.Type;"
                "DriveLetter=$p.DriveLetter;IsBoot=$p.IsBoot;IsSystem=$p.IsSystem;"
                "FileSystem=if($v){$v.FileSystem}else{$null};FileSystemLabel=if($v){$v.FileSystemLabel}else{$null};"
                "HealthStatus=if($v){$v.HealthStatus}else{$null}} }); "
                "[pscustomobject]@{Number=$d.Number;FriendlyName=$d.FriendlyName;SerialNumber=$d.SerialNumber;"
                "UniqueId=$d.UniqueId;BusType=[string]$d.BusType;PartitionStyle=[string]$d.PartitionStyle;"
                "OperationalStatus=($d.OperationalStatus -join ',');HealthStatus=[string]$d.HealthStatus;"
                "IsBoot=$d.IsBoot;IsSystem=$d.IsSystem;IsReadOnly=$d.IsReadOnly;Size=$d.Size;Partitions=$parts} "
                "}) | ConvertTo-Json -Depth 8 -Compress; $rows"
            )
            raw = run([powershell, "-NoProfile", "-NonInteractive", "-Command", script])
            try:
                parsed = json.loads(raw) if raw else []
                disks = parsed if isinstance(parsed, list) else ([parsed] if isinstance(parsed, dict) else [])
            except ValueError:
                disks = []
    # Firmware boot entries and common boot-manager evidence are read-only.
    boot_entries = run(["efibootmgr", "-v"]) if shutil.which("efibootmgr") else ""
    os_probe = run(["os-prober"]) if shutil.which("os-prober") else ""
    bootloader_evidence = {
        "efi_boot_entries": boot_entries.splitlines() if boot_entries else [],
        "os_prober_entries": os_probe.splitlines() if os_probe else [],
        "grub_cfg_present": any(Path(p).exists() for p in (
            "/boot/grub/grub.cfg", "/boot/grub2/grub.cfg", "/efi/EFI"),
        ),
        "windows_boot_manager_present": any(Path(p).exists() for p in (
            "/boot/efi/EFI/Microsoft/Boot/bootmgfw.efi",
            "/efi/EFI/Microsoft/Boot/bootmgfw.efi",
        )),
        "note": "Read-only indicators only; absence of evidence is not proof that a disk is empty.",
    }
    return {
        "schema": "CHIMERA-INSTALL-INVENTORY-1",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "host_id": str(uuid.uuid4()),
        "os": sysname,
        "kernel": platform.release(),
        "architecture": machine,
        "firmware": firmware,
        "cpu": platform.processor(),
        "cpu_count": os.cpu_count(),
        "memory_bytes": memory,
        "disks": disks,
        "bootloader_evidence": bootloader_evidence,
        "network_interfaces": network_inventory(),
        "virtualization": run(["systemd-detect-virt"]) if shutil.which("systemd-detect-virt") else "unknown",
        "network_tools": {name: bool(shutil.which(name)) for name in
                          ["ip", "nmcli", "iw", "rfkill", "networkctl", "udhcpc", "dhclient"]},
        "secure_boot": run(["mokutil", "--sb-state"]) if shutil.which("mokutil") else "unknown",
        "existing_os_evidence": {
            "windows": Path("/Windows").exists() or Path("/mnt/c/Windows").exists(),
            "linux": Path("/etc/os-release").exists(),
            "macos": sysname == "darwin",
        },
    }


def recommend(inv):
    architecture = inv["architecture"]
    if architecture in ("aarch64", "arm64"):
        target_arch = "arm64"
    elif "riscv" in architecture:
        target_arch = "riscv64"
    else:
        target_arch = "x86_64"
    memory = inv.get("memory_bytes") or 0
    if memory and memory < 2 * 1024**3:
        edition = "iot"
    elif memory and memory < 4 * 1024**3:
        edition = "edge"
    else:
        edition = "desktop"
    if inv.get("virtualization") not in ("unknown", "none", ""):
        edition = "cvel"
    compatible = [name for name, spec in EDITIONS.items() if target_arch in spec["arch"]]
    if edition not in compatible:
        edition = compatible[0] if compatible else "server"
    return {
        "recommended_edition": edition,
        "target_arch": target_arch,
        "compatible_editions": compatible,
        "reason": "Hardware/firmware inventory heuristic; user selection remains authoritative.",
    }


def plan(inv, choice=None, qfs_block_size=4096, target_disk=None, install_mode="preserve"):
    recommendation = recommend(inv)
    edition = choice or recommendation["recommended_edition"]
    if edition not in EDITIONS:
        raise SystemExit(f"Unknown edition: {edition}")
    if recommendation["target_arch"] not in EDITIONS[edition]["arch"]:
        raise SystemExit("Selected edition is not compatible with detected architecture")
    disks = inv.get("disks", [])
    disk_names = {str(disk.get("name", "")) for disk in disks if isinstance(disk, dict)}
    if target_disk and target_disk not in disk_names:
        raise SystemExit(f"Target disk is not in the detected inventory: {target_disk}")
    network = read_kv("/etc/chimera/installer-network.conf")
    source = read_kv("/etc/chimera/installer-source.conf")
    if install_mode not in ("single", "dual", "multi", "preserve"):
        raise SystemExit(f"Unknown install mode: {install_mode}")
    if install_mode in ("dual", "multi") and not inv.get("bootloader_evidence"):
        raise SystemExit("Dual/multi-boot requires boot-manager inventory before planning")
    network_ready = any(
        str(item.get("operstate", "")).lower() == "up"
        for item in inv.get("network_interfaces", [])
    ) or bool(read_kv("/etc/chimera/installer-network.conf"))
    workflow = [
        {"order": 1, "id": "network", "title": "Configure network adapters",
         "required_before": "repository-selection", "status": "configured" if network_ready else "needs-user-configuration",
         "details": "Select wired/wireless NIC, driver, DHCP or static IPv4/IPv6, DNS and test connectivity."},
        {"order": 2, "id": "source", "title": "Select and verify installation source",
         "status": "pending", "details": "Verify signed repository metadata and edition availability."},
        {"order": 3, "id": "locale", "title": "Language, keyboard and accessibility",
         "status": "pending", "details": "Choose Arabic/English locale, RTL/LTR direction, and input switching."},
        {"order": 4, "id": "software", "title": "Select edition, desktop and optional packages",
         "status": "pending"},
        {"order": 5, "id": "storage", "title": "Review disks, partitions, filesystems and boot managers",
         "status": "pending", "details": "Inventory is read-only; preserve existing boot entries unless the user explicitly changes the plan."},
        {"order": 6, "id": "identity", "title": "Users, credentials, time and security",
         "status": "pending"},
        {"order": 7, "id": "summary", "title": "Review installation summary",
         "status": "requires-explicit-confirmation", "details": "Confirm starts a separately implemented platform backend; Cancel exits without storage writes."},
    ]
    return {
        "schema": "CHIMERA-INSTALL-PLAN-1",
        "inventory": inv,
        "workflow": workflow,
        "review_transaction": {
            "state": "awaiting-review",
            "summary_required": True,
            "confirm_action": "not-implemented-storage-backend-required",
            "cancel_action": "discard-plan-no-disk-writes",
            "destructive_operations_enabled": False,
            "requires_per_disk_operation_list": True,
            "requires_bootloader_backup_and_restore_plan": install_mode in ("dual", "multi"),
        },
        "selection": {
            "edition": edition,
            "architecture": recommendation["target_arch"],
            "install_mode": install_mode,
            "mode": "preserve-existing-os" if install_mode == "preserve" else install_mode + "-boot-request",
            "boot": "UEFI-first; legacy fallback only when explicitly supported",
            "disk_policy": "never auto-partition or erase in unattended mode",
            "secure_boot_policy": "detect and report; signing/enrollment is an explicit step",
            "filesystem": {"native": "qfs", "block_size_bytes": qfs_block_size, "sector_size_bytes": 512},
        },
        "recommendation": recommendation,
        "network": {
            "interfaces": inv.get("network_interfaces", []),
            "installer_session": network,
            "configured": bool(network),
            "offline_allowed": True,
        },
        "source": {
            "selection": source,
            "metadata_verified": False,
            "note": "Source selection is recorded; repository signatures/metadata still require verification.",
        },
        "storage": {
            "detected_disks": disks,
            "selected_target": target_disk,
            "mode": "read-only-plan",
            "destructive_actions": [],
            "formatting_enabled": False,
            "note": "No partition, filesystem, encryption or bootloader writes are implemented by this planner.",
        },
        "software": {
            "base_profile": edition,
            "desktop": "aurora" if edition == "desktop" else None,
            "server_roles": ["httpd", "mail"] if edition == "server" else [],
            "optional_groups": ["browser", "mail-client", "development-toolchains", "compatibility-runtime"],
        },
        "driver_policy": {
            "recommendations_only": True,
            "auto_replace": False,
            "require_signature_or_hash": True,
            "rollback_required": True,
        },
        "boot_policy": {
            "uefi_first": True,
            "bios_fallback_if_supported": True,
            "secure_boot": "detect-and-report; signed enrollment explicit",
        },
        "identity_security": {
            "root_uid": 0,
            "local_databases": ["/etc/passwd", "/etc/shadow", "/etc/group", "/etc/gshadow"],
            "root_password": "interactive-at-install",
            "remote_root_login": False,
            "ad_providers": ["sssd", "winbind"],
            "domain_join": "explicit-administrator-action",
        },
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--edition", choices=EDITIONS)
    parser.add_argument("--qfs-block-size", type=int, default=4096)
    parser.add_argument("--target-disk")
    parser.add_argument("--install-mode", choices=("single", "dual", "multi", "preserve"), default="preserve")
    parser.add_argument("--output", default="chimera-install-plan.json")
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--confirm-destructive", action="store_true")
    args = parser.parse_args()
    hardware = inventory()
    install_plan = plan(hardware, args.edition, args.qfs_block_size, args.target_disk, args.install_mode)
    if args.apply and not args.confirm_destructive:
        raise SystemExit("--apply requires --confirm-destructive; this installer never silently erases disks")
    if args.apply:
        install_plan["selection"]["mode"] = "apply-requested"
        install_plan["selection"]["note"] = (
            "Disk/boot mutation must be implemented by a platform-specific, signed installer backend."
        )
    Path(args.output).write_text(json.dumps(install_plan, indent=2), encoding="utf-8")
    print(json.dumps(install_plan, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
