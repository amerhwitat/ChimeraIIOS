#!/usr/bin/env python3
"""NIC-first installation planner with a reviewed transaction and rollback journal.

This module is intentionally non-destructive.  It inventories network interfaces
first, then storage, and only then emits a plan.  A plan becomes actionable only
after the operator echoes its exact confirmation token; even then this planner
writes a journal and never partitions, formats or installs a bootloader itself.
Privileged writes belong to a signed platform backend that consumes the journal.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

SCHEMA = "CHIMERA-NIC-FIRST-PLAN-1"
JOURNAL_SCHEMA = "CHIMERA-INSTALL-JOURNAL-1"
ROLLBACK_SCHEMA = "CHIMERA-ROLLBACK-PLAN-1"
VERSION = 1
SKIP_BLOCK_PREFIXES = ("loop", "ram", "zram", "dm-", "md", "sr")
CONFIRMATION_MINUTES = 15

# NIC detection is shared with tools/network/nic_probe.py so the installer,
# live, recovery and installed targets cannot drift into different definitions.
_NETWORK_TOOLS = Path(__file__).resolve().parents[1] / "network"
if str(_NETWORK_TOOLS) not in sys.path:
    sys.path.insert(0, str(_NETWORK_TOOLS))
try:  # pragma: no cover - exercised by every normal checkout
    import nic_probe  # type: ignore  # noqa: E402
except Exception:  # pragma: no cover - standalone fallback
    nic_probe = None


class PlanError(SystemExit):
    def __init__(self, message: str, code: int = 2) -> None:
        super().__init__("nic-first-installer: " + message)
        self.exit_code = code


def now() -> datetime:
    return datetime.now(timezone.utc).replace(microsecond=0)


def iso(moment: datetime | None = None) -> str:
    return (moment or now()).isoformat().replace("+00:00", "Z")


def canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def read_text(path: Path, default: str = "") -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return default


# ------------------------------------------------------------------ inventory


def scan_nics(
    base: Path = Path("/sys/class/net"),
    dmi_base: Path = Path("/sys/class/dmi/id"),
) -> list[dict[str, Any]]:
    """Return NICs with driver, bus, PCI ids, hypervisor and VMware classification."""
    if nic_probe is not None:
        try:
            config = nic_probe.load_config()
            platform_info = nic_probe.detect_platform(config, dmi_base)
            raw = nic_probe.scan_interfaces(base)
            if platform_info["hypervisor"] == "bare_metal":
                inferred = nic_probe.infer_hypervisor(raw, config)
                if inferred != "bare_metal":
                    platform_info["hypervisor"] = inferred
                    platform_info["inferred_from"] = "pci"
            return [nic_probe.classify_nic(nic, config, platform_info) for nic in raw]
        except Exception:
            pass
    return _legacy_scan_nics(base)


def _legacy_scan_nics(base: Path) -> list[dict[str, Any]]:
    nics: list[dict[str, Any]] = []
    if not base.is_dir():
        return nics
    for entry in sorted(base.iterdir(), key=lambda item: item.name):
        name = entry.name
        if name == "lo":
            continue
        driver = ""
        try:
            driver = (entry / "device" / "driver").resolve().name
        except OSError:
            driver = ""
        mac = read_text(entry / "address")
        nics.append(
            {
                "name": name,
                "mac": mac,
                "operstate": read_text(entry / "operstate", "unknown"),
                "speed_mbps": read_text(entry / "speed", "unknown"),
                "driver": driver or "unknown",
                "physical": (entry / "device").exists(),
                "wireless": (entry / "wireless").exists() or (entry / "phy80211").exists(),
                "virtual": not (entry / "device").exists(),
                "bus": "unknown",
                "pci": {"vendor": "", "device": "", "id": "", "subsystem": ""},
                "adapter": None,
                "hypervisor": "bare_metal",
                "vmware_adapter": None,
                "install_usable": (entry / "device").exists() and bool(driver),
            }
        )
    return nics


def detect_platform_info(dmi_base: Path = Path("/sys/class/dmi/id")) -> dict[str, Any] | None:
    if nic_probe is None:
        return None
    try:
        config = nic_probe.load_config()
        info = nic_probe.detect_platform(config, dmi_base)
        if info["hypervisor"] == "bare_metal":
            inferred = nic_probe.infer_hypervisor(nic_probe.scan_interfaces(), config)
            if inferred != "bare_metal":
                info["hypervisor"] = inferred
                info["inferred_from"] = "pci"
        return info
    except Exception:
        return None


def _by_id(block: Path) -> str:
    try:
        for candidate in sorted(Path("/dev/disk/by-id").glob("*")):
            try:
                if candidate.resolve() == block.resolve():
                    return str(candidate)
            except OSError:
                continue
    except OSError:
        pass
    return "/dev/" + block.name


def _root_disk_names() -> set[str]:
    names: set[str] = set()
    try:
        for line in Path("/proc/mounts").read_text(encoding="utf-8").splitlines():
            fields = line.split()
            if len(fields) < 2 or fields[1] != "/":
                continue
            device = fields[0]
            if not device.startswith("/dev/"):
                continue
            stem = Path(device).name
            stem = re.sub(r"p?\d+$", "", stem)
            names.add(stem)
    except OSError:
        pass
    return names


def scan_disks(base: Path = Path("/sys/block")) -> list[dict[str, Any]]:
    disks: list[dict[str, Any]] = []
    root = _root_disk_names()
    if not base.is_dir():
        return disks
    for entry in sorted(base.iterdir(), key=lambda item: item.name):
        name = entry.name
        if name.startswith(SKIP_BLOCK_PREFIXES):
            continue
        try:
            sectors = int(read_text(entry / "size", "0") or 0)
        except ValueError:
            sectors = 0
        partitions: list[dict[str, Any]] = []
        for part in sorted(entry.glob(entry.name + "*")):
            if part == entry or not part.is_dir():
                continue
            partitions.append(
                {
                    "name": part.name,
                    "sectors": int(read_text(part / "size", "0") or 0),
                }
            )
        disks.append(
            {
                "id": _by_id(entry),
                "kernel_name": name,
                "size_bytes": sectors * 512,
                "model": read_text(entry / "device" / "model", "unknown"),
                "serial": read_text(entry / "device" / "serial", ""),
                "removable": read_text(entry / "removable", "0") == "1",
                "read_only": read_text(entry / "ro", "0") == "1",
                "rotational": read_text(entry / "queue" / "rotational", "0") == "1",
                "is_running_root": name in root,
                "partitions": partitions,
            }
        )
    return disks


def load_inventory(fixture: str | None) -> dict[str, Any]:
    if fixture:
        data = json.loads(Path(fixture).read_text(encoding="utf-8"))
        return {
            "source": "fixture:" + str(Path(fixture).name),
            "host": data.get("host", platform.node()),
            "platform": data.get("platform"),
            "nics": data.get("nics", []),
            "disks": data.get("disks", []),
        }
    return {
        "source": "sysfs",
        "host": platform.node(),
        "platform": detect_platform_info(),
        "nics": scan_nics(),
        "disks": scan_disks(),
    }


def _usable_nic(nic: dict[str, Any]) -> bool:
    """A NIC is install-usable when it has a real device binding and a driver.

    Hypervisor paravirtual/emulated adapters (vmxnet3, e1000e, virtio-net,
    hv_netvsc) are installed on a device and are therefore usable even though
    they are marked virtual. Container-only interfaces have no device binding.
    """
    if "install_usable" in nic:
        return bool(nic["install_usable"])
    return bool(nic.get("physical")) and nic.get("driver", "unknown") not in ("", "unknown")


# ---------------------------------------------------------------------- plan


def _choose_disk(disks: list[dict[str, Any]], selector: str | None) -> dict[str, Any] | None:
    if not selector:
        return None
    for disk in disks:
        if selector in {disk["id"], disk["kernel_name"], "/dev/" + disk["kernel_name"]}:
            return disk
    return None


def build_plan(
    inventory: dict[str, Any],
    *,
    disk_selector: str | None = None,
    offline: bool = False,
    allow_removable: bool = False,
) -> dict[str, Any]:
    nics = inventory.get("nics", [])
    disks = inventory.get("disks", [])
    errors: list[str] = []
    disk = _choose_disk(disks, disk_selector)

    physical = [nic for nic in nics if _usable_nic(nic)]
    if not physical and not offline:
        errors.append("nic_missing: no physical network interface was detected; use --offline to plan an offline install explicitly")
    if disk is None:
        errors.append("disk_not_selected: pass --disk with an exact /dev/disk/by-id or kernel name")
    else:
        if disk.get("is_running_root"):
            errors.append("disk_is_running_root: refusing to plan writes to the disk that hosts the running system")
        if disk.get("read_only"):
            errors.append("disk_read_only: the selected device is read-only")
        if disk.get("removable") and not allow_removable:
            errors.append("disk_removable: pass --allow-removable to target removable media")
        if disk.get("size_bytes", 0) < 8 * 1024**3:
            errors.append("disk_too_small: Chimera II OS requires at least 8 GiB")

    nic_summary = [
        {
            "name": nic.get("name"),
            "mac": nic.get("mac"),
            "driver": nic.get("driver"),
            "operstate": nic.get("operstate"),
            "wireless": bool(nic.get("wireless")),
            "bus": nic.get("bus", "unknown"),
            "pci": nic.get("pci", {}),
            "virtual": bool(nic.get("virtual")),
            "adapter": nic.get("adapter"),
            "hypervisor": nic.get("hypervisor"),
            "vmware_adapter": nic.get("vmware_adapter"),
            "install_usable": _usable_nic(nic),
        }
        for nic in physical
    ]
    disk_summary = (
        {
            "id": disk["id"],
            "kernel_name": disk["kernel_name"],
            "size_bytes": disk["size_bytes"],
            "model": disk.get("model"),
            "serial": disk.get("serial", ""),
            "removable": bool(disk.get("removable")),
            "partitions": disk.get("partitions", []),
        }
        if disk
        else None
    )

    steps = [
        {
            "order": 1,
            "id": "nic_inventory_and_firmware",
            "description": "Enumerate physical and hypervisor NICs (including VMware vmxnet3/e1000e and virtio-net) and resolve firmware/driver packages before touching storage.",
            "mutates_disk": False,
            "evidence": "nic inventory with MAC/driver/bus/PCI id/hypervisor and operstate",
            "rollback": None,
        },
        {
            "order": 2,
            "id": "network_reachability_check",
            "description": "Confirm the install network path (DHCP or explicit static plan) so driver and package sources are reachable.",
            "mutates_disk": False,
            "evidence": "link state and gateway/DNS plan",
            "rollback": None,
        },
        {
            "order": 3,
            "id": "disk_inventory",
            "description": "Record every candidate disk, partition table and serial before any write.",
            "mutates_disk": False,
            "evidence": "disk inventory including serial and partition list",
            "rollback": None,
        },
        {
            "order": 4,
            "id": "partition_table_write",
            "description": "Write GPT and ESP after snapshotting existing signatures.",
            "mutates_disk": True,
            "evidence": "sgdisk backup of the pre-existing table",
            "rollback": "restore the saved partition-table backup and re-read the kernel table",
        },
        {
            "order": 5,
            "id": "filesystem_create",
            "description": "Create the target filesystems selected by the profile.",
            "mutates_disk": True,
            "evidence": "filesystem UUIDs recorded in the journal",
            "rollback": "wipe the newly created signatures with the recorded UUIDs only",
        },
        {
            "order": 6,
            "id": "base_install",
            "description": "Deploy the signed Chimera II root filesystem.",
            "mutates_disk": True,
            "evidence": "installed file manifest and package signature report",
            "rollback": "remove only files listed in the install manifest",
        },
        {
            "order": 7,
            "id": "bootloader_install",
            "description": "Install the signed bootloader and register firmware entries.",
            "mutates_disk": True,
            "evidence": "NVRAM/boot entry list captured before and after",
            "rollback": "restore prior boot entries and the saved ESP contents",
        },
        {
            "order": 8,
            "id": "post_install_network_validation",
            "description": "Boot the installed system and verify the same NICs, drivers and link state.",
            "mutates_disk": False,
            "evidence": "post-install NIC inventory matching the pre-install plan",
            "rollback": None,
        },
    ]

    body = {
        "schema": SCHEMA,
        "version": VERSION,
        "created_at": iso(),
        "host": inventory.get("host"),
        "platform": inventory.get("platform"),
        "inventory_source": inventory.get("source"),
        "offline": offline,
        "allow_removable": allow_removable,
        "nics": nic_summary,
        "disk": disk_summary,
        "steps": steps,
        "policy": {
            "nic_first": True,
            "storage_after_network": True,
            "hypervisor_nic_supported": True,
            "destructive_writes_require_exact_token": True,
            "planner_writes_no_disk": True,
            "rollback_journal_required": True,
        },
    }
    token = sha256_text(canonical({key: value for key, value in body.items() if key != "created_at"}))
    plan = dict(body)
    plan["errors"] = errors
    plan["ready"] = not errors
    plan["confirmation"] = {
        "token": token,
        "statement": "CONFIRM CHIMERA INSTALL " + token[:16],
        "expires_minutes": CONFIRMATION_MINUTES,
        "issued_at": iso(),
    }
    return plan


# ------------------------------------------------------------------ journal


def accept_plan(plan: dict[str, Any], token: str) -> dict[str, Any]:
    if plan.get("schema") != SCHEMA:
        raise PlanError("plan schema mismatch")
    if plan.get("errors"):
        raise PlanError("plan is not ready: " + "; ".join(plan["errors"]))
    expected = plan.get("confirmation", {}).get("token")
    if not token or token != expected:
        raise PlanError("confirmation token does not match the reviewed plan")
    issued = plan.get("confirmation", {}).get("issued_at", "")
    try:
        issued_at = datetime.fromisoformat(issued.replace("Z", "+00:00"))
        if now() - issued_at > timedelta(minutes=CONFIRMATION_MINUTES):
            raise PlanError("confirmation token expired; regenerate the plan")
    except ValueError:
        raise PlanError("plan has an invalid issued_at timestamp")

    journal = {
        "schema": JOURNAL_SCHEMA,
        "version": VERSION,
        "plan_token": expected,
        "disk": plan.get("disk"),
        "nics": plan.get("nics"),
        "accepted_at": iso(),
        "status": "confirmed",
        "executed": False,
        "note": "No disk was modified by the planner. A signed backend must execute this journal.",
        "steps": [
            {
                "order": step["order"],
                "id": step["id"],
                "status": "pending",
                "mutates_disk": step["mutates_disk"],
                "rollback": step["rollback"],
            }
            for step in plan.get("steps", [])
        ],
    }
    journal["checksum"] = sha256_text(canonical({key: value for key, value in journal.items() if key != "checksum"}))
    return journal


def verify_journal(journal: dict[str, Any]) -> None:
    if journal.get("schema") != JOURNAL_SCHEMA:
        raise PlanError("journal schema mismatch")
    checksum = journal.get("checksum")
    payload = {key: value for key, value in journal.items() if key != "checksum"}
    if not checksum or checksum != sha256_text(canonical(payload)):
        raise PlanError("journal checksum mismatch; refusing to plan a rollback from a modified journal")


def build_rollback(journal: dict[str, Any]) -> dict[str, Any]:
    verify_journal(journal)
    reverse = [step for step in reversed(journal.get("steps", [])) if step.get("mutates_disk")]
    return {
        "schema": ROLLBACK_SCHEMA,
        "version": VERSION,
        "source_journal_checksum": journal["checksum"],
        "created_at": iso(),
        "disk": journal.get("disk"),
        "status": "planned-not-executed",
        "steps": [
            {
                "order": index + 1,
                "id": step["id"],
                "action": step.get("rollback") or "manual review",
                "source_order": step["order"],
            }
            for index, step in enumerate(reverse)
        ],
        "note": "Rollback is planned here and must be executed by the same signed backend that owns the journal.",
    }


# ---------------------------------------------------------------------- CLI


def write_json(path: str | Path | None, payload: dict[str, Any]) -> None:
    text = json.dumps(payload, indent=2, ensure_ascii=False)
    if path:
        Path(path).write_text(text + "\n", encoding="utf-8")
    print(text)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="NIC-first Chimera II install planner (no disk writes)")
    sub = parser.add_subparsers(dest="command", required=True)

    plan_cmd = sub.add_parser("plan", help="inventory network/storage and emit a reviewed plan")
    plan_cmd.add_argument("--inventory", help="JSON fixture for deterministic inventory")
    plan_cmd.add_argument("--disk", help="exact /dev/disk/by-id or kernel disk name")
    plan_cmd.add_argument("--offline", action="store_true", help="allow a plan without a physical NIC")
    plan_cmd.add_argument("--allow-removable", action="store_true")
    plan_cmd.add_argument("--out")

    accept_cmd = sub.add_parser("accept", help="validate an exact token and write an execution journal")
    accept_cmd.add_argument("--plan", required=True)
    accept_cmd.add_argument("--token", required=True)
    accept_cmd.add_argument("--out", required=True)

    rollback_cmd = sub.add_parser("rollback", help="plan a rollback from a verified journal")
    rollback_cmd.add_argument("--journal", required=True)
    rollback_cmd.add_argument("--out")

    args = parser.parse_args(argv)
    if args.command == "plan":
        inventory = load_inventory(args.inventory)
        plan = build_plan(
            inventory,
            disk_selector=args.disk,
            offline=args.offline,
            allow_removable=args.allow_removable,
        )
        write_json(args.out, plan)
        return 0 if plan["ready"] else 2
    if args.command == "accept":
        plan = json.loads(Path(args.plan).read_text(encoding="utf-8"))
        journal = accept_plan(plan, args.token)
        write_json(args.out, journal)
        return 0
    if args.command == "rollback":
        journal = json.loads(Path(args.journal).read_text(encoding="utf-8"))
        rollback = build_rollback(journal)
        write_json(args.out, rollback)
        return 0
    return 2


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except PlanError as error:
        print(str(error), file=sys.stderr)
        raise SystemExit(error.exit_code)
