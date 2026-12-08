"""Behavioural tests for the target-gated NIC bootstrap wrapper.

The wrapper is executed with a sysfs fixture and a PATH that shadows ip/dhclient
with marker scripts. Recovery, installer and dry-run must never invoke them.
"""
from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "tools" / "network" / "nic_bootstrap.sh"
CONFIG = ROOT / "config" / "network" / "nic-boot-targets.json"


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text + "\n", encoding="utf-8")


def make_nic(root: Path, name: str = "ens192", driver: str = "vmxnet3") -> None:
    iface = root / "class" / "net" / name
    _write(iface / "address", "52:54:00:aa:bb:cc")
    _write(iface / "operstate", "up")
    _write(iface / "type", "1")
    _write(iface / "mtu", "1500")
    _write(iface / "speed", "10000")
    _write(iface / "carrier", "1")
    dev = iface / "device"
    _write(dev / "subsystem", "pci")
    _write(dev / "vendor", "0x15ad")
    _write(dev / "device", "0x07b0")
    _write(dev / "uevent", f"DRIVER={driver}\nPCI_ID=15AD:07B0\n")


def make_empty(root: Path) -> None:
    (root / "class" / "net").mkdir(parents=True, exist_ok=True)


def fake_network_bin(tmp_path: Path) -> tuple[Path, Path]:
    marker = tmp_path / "network-command-ran"
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    for name in ("ip", "dhclient"):
        path = bin_dir / name
        path.write_text(f'#!/bin/sh\necho "{name} $*" >> "{marker}"\nexit 0\n', encoding="utf-8")
        path.chmod(0o755)
    return bin_dir, marker


def run(tmp_path: Path, target: str, *, sysroot: Path, extra: list[str] | None = None) -> subprocess.CompletedProcess:
    bin_dir, _ = fake_network_bin(tmp_path)
    env = os.environ.copy()
    env["CHIMERA_NIC_STATE_DIR"] = str(tmp_path / "state")
    env["CHIMERA_NIC_CONFIG"] = str(CONFIG)
    env["PATH"] = str(bin_dir) + os.pathsep + env.get("PATH", "")
    args = [
        "bash",
        str(SCRIPT),
        "--target",
        target,
        "--base",
        str(sysroot / "class" / "net"),
        "--dmi",
        str(sysroot / "class" / "dmi" / "id"),
        "--dry-run",
    ] + list(extra or [])
    return subprocess.run(args, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env)


def test_script_syntax():
    result = subprocess.run(["bash", "-n", str(SCRIPT)], text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    assert result.returncode == 0, result.stdout


def test_recovery_never_runs_network_commands(tmp_path):
    sysroot = tmp_path / "sys"
    make_nic(sysroot)
    bin_dir, marker = fake_network_bin(tmp_path)
    env = os.environ.copy()
    env["CHIMERA_NIC_STATE_DIR"] = str(tmp_path / "state")
    env["CHIMERA_NIC_CONFIG"] = str(CONFIG)
    env["PATH"] = str(bin_dir) + os.pathsep + env.get("PATH", "")
    result = subprocess.run(
        ["bash", str(SCRIPT), "--target", "recovery", "--base", str(sysroot / "class" / "net"),
         "--dmi", str(sysroot / "class" / "dmi" / "id")],
        text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env,
    )
    assert result.returncode == 0, result.stdout
    assert "read-only" in result.stdout
    assert not marker.exists()
    artifact = json.loads((tmp_path / "state" / "nic-definition.json").read_text(encoding="utf-8"))
    assert artifact["target"] == "recovery"
    assert artifact["policy"]["writes_allowed"] is False


def test_installer_blocks_without_nic_and_never_runs_network_commands(tmp_path):
    sysroot = tmp_path / "sys"
    make_empty(sysroot)
    bin_dir, marker = fake_network_bin(tmp_path)
    env = os.environ.copy()
    env["CHIMERA_NIC_STATE_DIR"] = str(tmp_path / "state")
    env["CHIMERA_NIC_CONFIG"] = str(CONFIG)
    env["PATH"] = str(bin_dir) + os.pathsep + env.get("PATH", "")
    result = subprocess.run(
        ["bash", str(SCRIPT), "--target", "installer", "--base", str(sysroot / "class" / "net"),
         "--dmi", str(sysroot / "class" / "dmi" / "id")],
        text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env,
    )
    assert result.returncode == 3, result.stdout
    assert "requires a NIC" in result.stdout
    assert not marker.exists()


def test_installer_offline_is_allowed(tmp_path):
    sysroot = tmp_path / "sys"
    make_empty(sysroot)
    result = run(tmp_path, "installer", sysroot=sysroot, extra=["--offline"])
    assert result.returncode == 0, result.stdout
    artifact = json.loads((tmp_path / "state" / "nic-definition.json").read_text(encoding="utf-8"))
    assert artifact["offline"] is True
    assert artifact["status"] == "degraded"


def test_live_dry_run_skips_dhcp(tmp_path):
    sysroot = tmp_path / "sys"
    make_nic(sysroot)
    bin_dir, marker = fake_network_bin(tmp_path)
    env = os.environ.copy()
    env["CHIMERA_NIC_STATE_DIR"] = str(tmp_path / "state")
    env["CHIMERA_NIC_CONFIG"] = str(CONFIG)
    env["PATH"] = str(bin_dir) + os.pathsep + env.get("PATH", "")
    result = subprocess.run(
        ["bash", str(SCRIPT), "--target", "live", "--base", str(sysroot / "class" / "net"),
         "--dmi", str(sysroot / "class" / "dmi" / "id"), "--dry-run"],
        text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env,
    )
    assert result.returncode == 0, result.stdout
    assert "dry-run" in result.stdout
    assert not marker.exists()
    artifact = json.loads((tmp_path / "state" / "nic-definition.json").read_text(encoding="utf-8"))
    assert artifact["platform"]["hypervisor"] == "vmware"
    assert artifact["nics"][0]["driver"] == "vmxnet3"


def test_bootstrap_never_mentions_destructive_storage_commands():
    source = SCRIPT.read_text(encoding="utf-8").lower()
    for forbidden in ("sgdisk", "fdisk", "mkfs", "mount ", "dd if=", "parted"):
        assert forbidden not in source
