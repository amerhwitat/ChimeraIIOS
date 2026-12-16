#!/usr/bin/env python3
"""Owner-authorized mobile data backup and data-preserving upgrade planner.

This tool is deliberately narrow:

* It never unlocks a bootloader, disables Verified Boot, clears FRP, or uses an
  OEM service credential.  It refuses to write when the live device reports a
  locked bootloader.
* It treats ``userdata`` and ``metadata`` as inviolable.  A plan that names
  either partition is rejected before any fastboot command runs.
* Every image is checked against an explicit SHA-256 before flashing.
* The default upgrade path takes an ADB backup first, then writes only the
  partitions in the plan.  Contacts and installed apps remain in userdata and
  are not reformatted.

The command is intentionally plan-driven.  A device profile or build report
alone is not enough to authorize writes.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCHEMA = "CHM-UPGRADE-MANIFEST-1"
FORBIDDEN = {"userdata", "metadata", "frp", "persist", "misc"}
PARTITION_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
MAX_IMAGES = 16


class UpgradeError(SystemExit):
    def __init__(self, message: str) -> None:
        super().__init__("mobile-upgrade: " + message)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(4 * 1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def run(args: list[str], timeout: int | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        args,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        timeout=timeout,
    )


def require_tool(name: str) -> None:
    if not shutil.which(name):
        raise UpgradeError(f"{name} is required but was not found on PATH")


def adb_devices() -> list[str]:
    require_tool("adb")
    run(["adb", "start-server"])
    result = run(["adb", "devices"], timeout=30)
    live: list[str] = []
    for line in result.stdout.splitlines()[1:]:
        fields = line.split()
        if len(fields) >= 2 and fields[1] == "device":
            live.append(fields[0])
    return live


def one_device() -> str:
    live = adb_devices()
    if len(live) != 1:
        raise UpgradeError(
            "expected exactly one authorized Android device in adb mode, "
            f"found {len(live)}: {live}"
        )
    return live[0]


def getprop(serial: str, prop: str) -> str:
    return run(["adb", "-s", serial, "shell", "getprop", prop], timeout=30).stdout.strip()


def device_facts(serial: str) -> dict[str, str]:
    keys = {
        "manufacturer": "ro.product.manufacturer",
        "model": "ro.product.model",
        "device": "ro.product.device",
        "product": "ro.build.product",
        "android": "ro.build.version.release",
        "fingerprint": "ro.build.fingerprint",
        "bootloader": "ro.bootloader",
        "flash_locked": "ro.boot.flash.locked",
        "verified_boot": "ro.boot.verifiedbootstate",
        "slot": "ro.boot.slot_suffix",
    }
    return {name: getprop(serial, prop) for name, prop in keys.items()}


def load_plan(path: Path) -> dict[str, Any]:
    try:
        plan = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise UpgradeError(f"plan not found: {path}")
    except json.JSONDecodeError as exc:
        raise UpgradeError(f"plan is not valid JSON: {exc}")
    if plan.get("schema") != SCHEMA:
        raise UpgradeError(f"plan schema must be {SCHEMA}")
    if plan.get("preserve_userdata") is not True:
        raise UpgradeError("this tool only performs upgrades with preserve_userdata=true")
    images = plan.get("images")
    if not isinstance(images, list) or not images:
        raise UpgradeError("plan contains no images")
    if len(images) > MAX_IMAGES:
        raise UpgradeError(f"plan contains more than {MAX_IMAGES} images")
    serial = str(plan.get("serial", "")).strip()
    if not serial:
        raise UpgradeError("plan must name the exact target serial")
    plan["serial"] = serial
    seen: set[str] = set()
    resolved: list[dict[str, Any]] = []
    for entry in images:
        if not isinstance(entry, dict):
            raise UpgradeError("each image entry must be an object")
        name = str(entry.get("partition", "")).strip()
        if not PARTITION_RE.match(name):
            raise UpgradeError(f"unsafe partition name: {name!r}")
        if name.lower() in FORBIDDEN:
            raise UpgradeError(
                f"partition {name!r} would destroy or rewrite user data; "
                "a data-preserving upgrade is not possible"
            )
        if name in seen:
            raise UpgradeError(f"duplicate partition in plan: {name}")
        seen.add(name)
        image = Path(entry.get("path", "")).expanduser()
        if not image.is_file():
            raise UpgradeError(f"image not found: {image}")
        expected = str(entry.get("sha256", "")).strip().lower()
        if not re.fullmatch(r"[0-9a-f]{64}", expected):
            raise UpgradeError(f"image {name} must declare a 64-character SHA-256")
        actual = sha256_file(image)
        if actual != expected:
            raise UpgradeError(f"SHA-256 mismatch for {name}: {actual} != {expected}")
        resolved.append({"partition": name, "path": image, "sha256": actual, "bytes": image.stat().st_size})
    plan["images"] = resolved
    return plan


def preflight(plan: dict[str, Any], facts: dict[str, str]) -> None:
    if facts.get("flash_locked") != "0":
        state = facts.get("flash_locked") or "unknown"
        raise UpgradeError(
            f"the live bootloader unlocked state is not verified (flash_locked={state}). "
            "Unlocking, disabling Verified Boot, or bypassing OEM authorization is out of scope."
        )
    expected = str(plan.get("expected_fingerprint", "")).strip()
    if expected and facts.get("fingerprint") != expected:
        raise UpgradeError(
            "current fingerprint does not match expected_fingerprint: "
            f"{facts.get('fingerprint')} != {expected}"
        )


def backup(serial: str, destination: Path) -> dict[str, Any]:
    destination.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    archive = destination / f"chimera-backup-{stamp}.ab"
    packages = run(["adb", "-s", serial, "shell", "cmd", "package", "list", "packages", "-3"], timeout=60)
    result = run(
        [
            "adb", "-s", serial, "backup",
            "-apk", "-shared", "-all",
            "-f", str(archive),
        ],
        timeout=900,
    )
    if result.returncode != 0 or not archive.is_file():
        raise UpgradeError(
            "adb backup did not produce an archive. Confirm the backup prompt on "
            "the device, or use --skip-backup to proceed without one.\n" + result.stdout[-2000:]
        )
    metadata = {
        "schema": "CHM-MOBILE-DATA-BACKUP-1",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "serial": serial,
        "facts": device_facts(serial),
        "archive": str(archive),
        "archive_sha256": sha256_file(archive),
        "archive_bytes": archive.stat().st_size,
        "third_party_packages": [
            line.split(":", 1)[1]
            for line in packages.stdout.splitlines()
            if line.startswith("package:")
        ],
        "limits": (
            "Android's backup transport is app-controlled. Contacts and app data "
            "are preserved by leaving userdata untouched; the ADB archive is a "
            "secondary copy and may omit apps that disallow backup."
        ),
    }
    (destination / f"chimera-backup-{stamp}.json").write_text(
        json.dumps(metadata, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return metadata


def restore(serial: str, archive: Path) -> None:
    if not archive.is_file():
        raise UpgradeError(f"backup archive not found: {archive}")
    result = run(["adb", "-s", serial, "restore", str(archive)], timeout=900)
    if result.returncode != 0:
        raise UpgradeError("adb restore failed:\n" + result.stdout[-2000:])
    print("restore requested; confirm the restore prompt on the device")


def fastboot_getvar(serial: str, name: str) -> str:
    result = run(["fastboot", "-s", serial, "getvar", name], timeout=30)
    match = re.search(rf"(?im)^\s*(?:\(bootloader\)\s*)?{re.escape(name)}:\s*(\S+)", result.stdout)
    if result.returncode != 0 or not match:
        raise UpgradeError(f"fastboot could not verify {name}; refusing to write partitions")
    return match.group(1).strip().lower()


def apply_plan(
    serial: str, plan: dict[str, Any], backup_dir: Path | None,
    facts: dict[str, str],
) -> None:
    require_tool("fastboot")
    if backup_dir is not None:
        print("backing up apps and shared storage before writing partitions")
        info = backup(serial, backup_dir)
        print(f"backup: {info['archive']} ({info['archive_bytes']} bytes)")

    # ADB and fastboot are separate device modes. Reboot through the documented
    # Android bootloader transition, then re-identify the exact device in fastboot.
    reboot = run(["adb", "-s", serial, "reboot", "bootloader"], timeout=30)
    if reboot.returncode != 0:
        raise UpgradeError("ADB could not request the documented bootloader transition:\n" + reboot.stdout[-2000:])
    deadline = time.monotonic() + 120
    fastboot_live: list[str] = []
    while time.monotonic() < deadline:
        listing = run(["fastboot", "devices"], timeout=30)
        fastboot_live = [
            fields[0] for line in listing.stdout.splitlines()
            if len(fields := line.split()) >= 2 and fields[1] == "fastboot"
        ]
        if fastboot_live == [serial]:
            break
        if fastboot_live and serial not in fastboot_live:
            raise UpgradeError(f"unexpected fastboot device set while waiting for {serial}: {fastboot_live}")
        time.sleep(2)
    if fastboot_live != [serial]:
        raise UpgradeError(f"fastboot did not expose exactly the planned serial {serial}; found {fastboot_live}")

    unlocked = fastboot_getvar(serial, "unlocked")
    if unlocked not in {"yes", "true", "1"}:
        raise UpgradeError(f"fastboot reports unlocked={unlocked!r}; no unlock or bypass is attempted")
    expected_product = str(plan.get("expected_product") or facts.get("device") or facts.get("product") or "").strip().lower()
    actual_product = fastboot_getvar(serial, "product")
    if not expected_product or actual_product != expected_product:
        raise UpgradeError(
            f"fastboot product mismatch or missing expected product: {actual_product!r} != {expected_product!r}"
        )

    for item in plan["images"]:
        image_path = Path(item["path"])
        if not image_path.is_file() or sha256_file(image_path) != item["sha256"]:
            raise UpgradeError(f"upgrade image changed after plan validation: {image_path}")
        print(f"flash {item['partition']} <- {item['path']} ({item['sha256'][:12]}…)")
        result = run(
            ["fastboot", "-s", serial, "flash", item["partition"], str(item["path"])],
            timeout=900,
        )
        if result.returncode != 0:
            raise UpgradeError(f"fastboot flash {item['partition']} failed:\n" + result.stdout[-2000:])
    reboot = run(["fastboot", "-s", serial, "reboot"], timeout=120)
    if reboot.returncode != 0:
        raise UpgradeError("fastboot reboot failed after flashing:\n" + reboot.stdout[-2000:])
    print("upgrade complete: userdata was not written; contacts and apps remain unless the image set itself is incompatible")


def plan_text(plan: dict[str, Any], facts: dict[str, str]) -> str:
    lines = [
        "data-preserving upgrade plan",
        f"  serial: {plan['serial']}",
        f"  profile: {plan.get('profile', '(not named)')}",
        f"  live: {facts.get('manufacturer')} {facts.get('model')} Android {facts.get('android')}",
        f"  fingerprint: {facts.get('fingerprint')}",
        f"  bootloader locked: {facts.get('flash_locked')}  verified boot: {facts.get('verified_boot')}",
        "  partitions:",
    ]
    for item in plan["images"]:
        lines.append(f"    {item['partition']}: {item['path']} ({item['bytes']} bytes)")
    lines.append("  userdata/metadata: untouched")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--facts", action="store_true", help="show detected device facts")
    group.add_argument("--backup", metavar="DIR", help="back up apps and shared storage")
    group.add_argument("--restore", metavar="ARCHIVE", help="restore an adb backup archive")
    group.add_argument("--plan", metavar="MANIFEST", help="validate and print an upgrade plan")
    group.add_argument("--apply", metavar="MANIFEST", help="flash an upgrade plan")
    parser.add_argument("--backup-dir", metavar="DIR", help="backup directory before --apply")
    parser.add_argument("--skip-backup", action="store_true", help="do not take an ADB backup before --apply")
    parser.add_argument("--accept-owner-authorization", action="store_true",
                        help="acknowledge that the owner authorized this device write")
    args = parser.parse_args()

    serial = one_device()
    if args.facts:
        print(json.dumps({"serial": serial, "facts": device_facts(serial)}, indent=2, ensure_ascii=False))
        return 0
    if args.backup:
        print(json.dumps(backup(serial, Path(args.backup).expanduser()), indent=2, ensure_ascii=False))
        return 0
    if args.restore:
        restore(serial, Path(args.restore).expanduser())
        return 0

    plan = load_plan(Path(args.plan or args.apply).expanduser())
    if plan["serial"] != serial:
        raise UpgradeError(f"plan serial {plan['serial']} does not match live device {serial}")
    facts = device_facts(serial)
    preflight(plan, facts)
    print(plan_text(plan, facts))
    if args.plan:
        print("\nplan valid; no fastboot writes were attempted")
        return 0
    if not args.accept_owner_authorization:
        raise UpgradeError("pass --accept-owner-authorization to perform the planned writes")
    backup_dir = None
    if not args.skip_backup:
        backup_dir = Path(args.backup_dir).expanduser() if args.backup_dir else Path("build/mobile/backups")
    apply_plan(serial, plan, backup_dir, facts)
    return 0


if __name__ == "__main__":
    sys.exit(main())
