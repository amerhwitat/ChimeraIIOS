from __future__ import annotations

import importlib.util
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[2]
SPEC = importlib.util.spec_from_file_location(
    "chimera_mobile_upgrade", ROOT / "tools/mobile/chimera-mobile-upgrade.py"
)
assert SPEC and SPEC.loader
upgrade = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(upgrade)


def completed(stdout: str = "", returncode: int = 0) -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess([], returncode, stdout, None)


def test_apply_backs_up_in_adb_mode_before_fastboot(monkeypatch, tmp_path: Path):
    events: list[str] = []
    commands: list[list[str]] = []
    monkeypatch.setattr(upgrade, "require_tool", lambda name: None)

    def fake_backup(serial: str, destination: Path):
        events.append("backup")
        return {"archive": str(destination / "backup.ab"), "archive_bytes": 12}

    def fake_run(args, timeout=None):
        commands.append(args)
        if args[:2] == ["fastboot", "devices"]:
            return completed("SERIAL-123\tfastboot\n")
        return completed()

    monkeypatch.setattr(upgrade, "backup", fake_backup)
    monkeypatch.setattr(upgrade, "run", fake_run)
    monkeypatch.setattr(upgrade.time, "sleep", lambda seconds: None)

    plan = {"images": [{
        "partition": "boot",
        "path": tmp_path / "boot.img",
        "sha256": "a" * 64,
    }]}
    upgrade.apply_plan("SERIAL-123", plan, tmp_path)

    assert events == ["backup"]
    assert commands[0] == ["adb", "-s", "SERIAL-123", "reboot", "bootloader"]
    assert commands[1] == ["fastboot", "devices"]
    assert commands[2][:5] == ["fastboot", "-s", "SERIAL-123", "flash", "boot"]
    assert commands[-1] == ["fastboot", "-s", "SERIAL-123", "reboot"]


def test_apply_refuses_unexpected_fastboot_device(monkeypatch, tmp_path: Path):
    commands: list[list[str]] = []
    monkeypatch.setattr(upgrade, "require_tool", lambda name: None)
    monkeypatch.setattr(upgrade, "backup", lambda serial, destination: None)

    def fake_run(args, timeout=None):
        commands.append(args)
        if args[:2] == ["fastboot", "devices"]:
            return completed("OTHER-DEVICE\tfastboot\n")
        return completed()

    monkeypatch.setattr(upgrade, "run", fake_run)
    plan = {"images": [{
        "partition": "boot",
        "path": tmp_path / "boot.img",
        "sha256": "a" * 64,
    }]}

    with pytest.raises(upgrade.UpgradeError, match="device set changed"):
        upgrade.apply_plan("SERIAL-123", plan, None)
    assert not any("flash" in command for command in commands)
