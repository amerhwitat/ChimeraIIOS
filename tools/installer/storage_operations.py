#!/usr/bin/env python3
"""Guarded Linux-host partition and filesystem adapter for the Chimera installer.

Default operation is inventory/plan only. Writes require root, --apply, an
explicit target disk, and an operation-specific exact confirmation phrase.
This is a hosted Linux adapter; it does not claim native Koronos VFS support.
"""
from __future__ import annotations
import argparse
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

FILESYSTEMS = {
    "ext2": ("mkfs.ext2",), "ext3": ("mkfs.ext3",), "ext4": ("mkfs.ext4",), "xfs": ("mkfs.xfs",),
    "btrfs": ("mkfs.btrfs",), "vfat": ("mkfs.fat",),
    "fat12": ("mkfs.fat",), "fat16": ("mkfs.fat",), "fat32": ("mkfs.fat",),
    "exfat": ("mkfs.exfat",), "ntfs": ("mkfs.ntfs",),
    "qfs": ("mkfs.qfs",),
}
PARTITION_TOOLS = ("lsblk", "parted")
LVM_TOOLS = ("pvcreate", "vgcreate", "lvcreate")

def run(args: list[str], *, capture: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(args, check=False, text=True, capture_output=capture)

def inventory() -> dict:
    if not shutil.which("lsblk"):
        raise RuntimeError("lsblk is required for disk inventory")
    result = run(["lsblk", "--json", "-o", "NAME,PATH,TYPE,SIZE,MODEL,SERIAL,PKNAME,PTTYPE,FSTYPE,MOUNTPOINTS,TRAN,ROTA,WWN"])
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or "lsblk inventory failed")
    return json.loads(result.stdout)

def _walk(nodes):
    for node in nodes:
        yield node
        yield from _walk(node.get("children", []))

def smart_health(path: str) -> dict:
    """Read SMART health only; never changes device state."""
    if not shutil.which("smartctl"):
        return {"status": "unknown", "reason": "smartctl is not installed"}
    result = run(["smartctl", "-H", "-j", path])
    payload = None
    for candidate in (result.stdout, result.stderr):
        try:
            payload = json.loads(candidate)
            break
        except (TypeError, json.JSONDecodeError):
            continue
    if not isinstance(payload, dict):
        return {"status": "unknown", "reason": "SMART health data unavailable"}
    passed = payload.get("smart_status", {}).get("passed")
    nvme = payload.get("nvme_smart_health_information_log", {})
    if isinstance(nvme, dict) and "critical_warning" in nvme:
        try:
            if int(nvme["critical_warning"]) != 0:
                return {"status": "failing", "reason": "NVMe critical warning is set"}
            if passed is None:
                passed = True
        except (TypeError, ValueError):
            pass
    if passed is False:
        return {"status": "failing", "reason": "SMART reports a failing health state"}
    if passed is True:
        return {"status": "passed", "reason": "SMART health check passed"}
    return {"status": "unknown", "reason": "device did not provide a definitive SMART health result"}


def recommend_disks() -> list[dict]:
    """Return non-destructive disk suitability hints; never select or modify a disk."""
    recommendations = []
    for disk in disks():
        path = disk.get("path") or ""
        transport = str(disk.get("tran") or "unknown").lower()
        rota = disk.get("rota")
        if transport == "nvme":
            medium = "NVMe SSD"
        elif str(rota) == "0":
            medium = "SSD"
        elif str(rota) == "1":
            medium = "HDD"
        else:
            medium = "unknown"
        health = smart_health(path) if path else {"status": "unknown", "reason": "missing device path"}
        if health["status"] == "failing":
            hint = "avoid for installation; back up data and inspect the device"
        elif health["status"] != "passed":
            hint = "manual health inspection required; no suitability recommendation"
        elif medium in {"NVMe SSD", "SSD"}:
            hint = "preferred system-disk candidate; verify capacity, firmware and workload"
        elif medium == "HDD":
            hint = "suitable bulk-storage candidate; verify performance and health"
        else:
            hint = "manual review required; device type is unknown"
        recommendations.append({
            "path": path, "model": disk.get("model"), "serial": disk.get("serial"),
            "transport": transport, "medium": medium, "smart": health,
            "recommendation": hint,
        })
    return recommendations


def disks() -> list[dict]:
    data = inventory()
    return [node for node in _walk(data.get("blockdevices", [])) if node.get("type") == "disk"]

def resolve_disk(path: str) -> dict:
    requested = os.path.realpath(path)
    for disk in disks():
        actual = os.path.realpath(disk.get("path") or "")
        if actual and actual == requested:
            return disk
    raise ValueError("target must be an inventoried whole disk (not a partition)")

def descendants(node: dict) -> list[dict]:
    return list(_walk(node.get("children", [])))

def require_partition(disk: dict, number: int) -> str:
    expected = os.path.realpath(partition_path(disk["path"], number))
    for node in descendants(disk):
        path = node.get("path") or ""
        if node.get("type") == "part" and path and os.path.realpath(path) == expected:
            return path
    raise ValueError(f"partition {number} does not exist on selected disk")

def assert_unmounted(disk: dict) -> None:
    for node in [disk, *descendants(disk)]:
        mounts = node.get("mountpoints") or []
        if any(mounts):
            raise ValueError(f"refusing operation: {node.get('path')} is mounted at {mounts}")

def ensure_tools(names) -> None:
    if "mkfs.qfs" in names and os.environ.get("CHIMERA_QFS_FORMATTER_VALIDATED") != "1":
        raise RuntimeError("QFS formatter is not qualified; set CHIMERA_QFS_FORMATTER_VALIDATED=1 only after backend validation")
    missing = [name for name in names if not shutil.which(name)]
    if missing:
        raise RuntimeError("missing required tools: " + ", ".join(missing))

def partition_path(disk_path: str, number: int) -> str:
    base = os.path.basename(disk_path)
    suffix = "p" + str(number) if base[-1:].isdigit() else str(number)
    return str(Path(disk_path).parent / (base + suffix))

def plan(operation: str, disk_path: str, *, number: int = 1, start: str = "1MiB",
         end: str = "100%", filesystem: str = "ext4", vg: str = "", lv: str = "",
         size: str = "100%FREE") -> dict:
    disk = resolve_disk(disk_path)
    assert_unmounted(disk)
    device = disk["path"]
    if operation == "delete":
        if number < 1:
            raise ValueError("partition number must be positive")
        target = require_partition(disk, number)
        command = ["parted", "-s", device, "rm", str(number)]
    elif operation == "create":
        if not re.fullmatch(r"[0-9]+(?:MiB|GiB|MB|GB|%)", start) or not re.fullmatch(r"[0-9]+(?:MiB|GiB|MB|GB|%)|100%", end):
            raise ValueError("partition boundaries must use explicit MiB/GiB/MB/GB or 100% units")
        command = ["parted", "-s", device, "mkpart", "primary", start, end]
        target = "new partition after kernel reread"
    elif operation == "format":
        if number < 1:
            raise ValueError("partition number must be positive")
        if filesystem not in FILESYSTEMS:
            raise ValueError("unsupported filesystem; VFS is a kernel abstraction, not a disk format")
        part = require_partition(disk, number)
        force_flag = {"ext2":"-F","ext3":"-F","ext4":"-F","xfs":"-f","btrfs":"-f","ntfs":"-F"}.get(filesystem)
        command = [FILESYSTEMS[filesystem][0], force_flag, part] if force_flag else [FILESYSTEMS[filesystem][0], part]
        if filesystem == "fat12": command = ["mkfs.fat", "-F", "12", part]
        if filesystem == "fat16": command = ["mkfs.fat", "-F", "16", part]
        if filesystem == "fat32" or filesystem == "vfat": command = ["mkfs.fat", "-F", "32", part]
        target = part
    elif operation == "lvm":
        if number < 1:
            raise ValueError("partition number must be positive")
        if not re.fullmatch(r"[A-Za-z0-9+_.-]{1,64}", vg) or not re.fullmatch(r"[A-Za-z0-9+_.-]{1,64}", lv):
            raise ValueError("LVM volume-group and logical-volume names are required and must be simple identifiers")
        if not re.fullmatch(r"[1-9][0-9]*(?:%FREE|%VG|[bBsSkKmMgGtTpPeE]?)", size):
            raise ValueError("LVM size must be a positive extent count, percentage, or size suffix")
        part = require_partition(disk, number)
        if filesystem not in FILESYSTEMS:
            raise ValueError("unsupported LVM filesystem; VFS is a kernel abstraction, not a disk format")
        command = ["pvcreate", part]
        target = part
        logical_path = f"/dev/{vg}/{lv}"
        force_flag = {"ext2":"-F","ext3":"-F","ext4":"-F","xfs":"-f","btrfs":"-f","ntfs":"-F"}.get(filesystem)
        format_command = [FILESYSTEMS[filesystem][0], force_flag, logical_path] if force_flag else [FILESYSTEMS[filesystem][0], logical_path]
        if filesystem == "fat12": format_command = ["mkfs.fat", "-F", "12", logical_path]
        if filesystem == "fat16": format_command = ["mkfs.fat", "-F", "16", logical_path]
        if filesystem in {"fat32","vfat"}: format_command = ["mkfs.fat", "-F", "32", logical_path]
    else:
        raise ValueError("operation must be list, delete, create, format, or lvm")
    serial = str(disk.get("serial") or "").strip()
    wwn = str(disk.get("wwn") or "").strip()
    identity = ("SERIAL:" + serial) if serial else (("WWN:" + wwn) if wwn else "UNVERIFIED")
    phrases = {
        "delete": f"DELETE {device} PARTITION {number} ON DISK {identity}",
        "create": f"CREATE PARTITION ON {device} DISK {identity}",
        "format": f"FORMAT {target} AS {filesystem.upper()} ON DISK {identity}",
        "lvm": f"INITIALIZE LVM ON {target} DISK {identity}",
    }
    result = {"operation": operation, "disk": device, "disk_serial": disk.get("serial"),
              "disk_wwn": disk.get("wwn"), "disk_identity": identity,
              "target": target, "command": command, "confirmation_phrase": phrases[operation],
              "destructive": operation != "list", "native_koronos_supported": False,
              "host_adapter": "linux-userspace"}
    if operation == "lvm":
        result["logical_volume"] = logical_path
        result["format_command"] = format_command
        result["filesystem"] = filesystem
    return result

def execute(args) -> dict:
    spec = plan(args.operation, args.device, number=args.number, start=args.start,
                end=args.end, filesystem=args.filesystem, vg=args.vg, lv=args.lv)
    if not args.apply:
        return {"mode":"dry-run", **spec}
    if spec.get("disk_identity") == "UNVERIFIED":
        raise PermissionError("refusing destructive operation: disk has no stable serial or WWN identity")
    if os.geteuid() != 0:
        raise PermissionError("applying storage changes requires root")
    if not args.confirm:
        raise PermissionError("an exact operation-specific confirmation phrase is required")
    expected = spec["confirmation_phrase"]
    if args.operation in {"delete", "create"}:
        ensure_tools(["parted"])
    elif args.operation == "format":
        ensure_tools([FILESYSTEMS[args.filesystem][0]])
    elif args.operation == "lvm":
        ensure_tools([*LVM_TOOLS, FILESYSTEMS[args.filesystem][0]])
    else:
        raise ValueError("unsupported write operation")
    if args.confirm != expected:
        raise PermissionError("confirmation phrase did not exactly match the selected target and operation")
    completed = run(spec["command"])
    if completed.returncode:
        raise RuntimeError(completed.stderr.strip() or "storage operation failed")
    if args.operation == "lvm":
        if shutil.which("udevadm"):
            settle = run(["udevadm", "settle"])
            if settle.returncode: raise RuntimeError(settle.stderr.strip() or "udev did not settle after PV creation")
        vg_cmd = run(["vgcreate", args.vg, spec["target"]])
        if vg_cmd.returncode: raise RuntimeError(vg_cmd.stderr.strip() or "vgcreate failed")
        lv_cmd = run(["lvcreate", "-l", args.size, "-n", args.lv, args.vg])
        if lv_cmd.returncode: raise RuntimeError(lv_cmd.stderr.strip() or "lvcreate failed")
        fs_cmd = run(spec["format_command"])
        if fs_cmd.returncode: raise RuntimeError(fs_cmd.stderr.strip() or "logical volume was created but filesystem formatting failed; preserve the LVM metadata and inspect before retrying")
    return {"mode":"applied", **spec, "returncode":completed.returncode,
            "note":"Re-inventory and verify partition table/filesystem before mounting."}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=["list","recommend","delete","create","format","lvm"])
    parser.add_argument("--device", help="exact whole-disk path from inventory")
    parser.add_argument("--number", type=int, default=1)
    parser.add_argument("--start", default="1MiB")
    parser.add_argument("--end", default="100%")
    parser.add_argument("--filesystem", choices=sorted(FILESYSTEMS), default="ext4")
    parser.add_argument("--vg", default="")
    parser.add_argument("--lv", default="")
    parser.add_argument("--size", default="100%FREE")
    parser.add_argument("--apply", action="store_true", help="perform the destructive operation")
    parser.add_argument("--confirm", default="", help="exact phrase printed by the reviewed operation")
    args = parser.parse_args()
    if args.operation == "list":
        print(json.dumps(inventory(), indent=2)); return
    if args.operation == "recommend":
        print(json.dumps({"read_only": True, "recommendations": recommend_disks()}, indent=2)); return
    if not args.device:
        parser.error("--device is required for a storage operation")
    print(json.dumps(execute(args), indent=2))

if __name__ == "__main__":
    main()
