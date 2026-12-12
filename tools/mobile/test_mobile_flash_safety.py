"""Static safety contracts for the mobile flashing entry points."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GUI = (ROOT / "tools/mobile/chimera-mobile-flash-gui.py").read_text(encoding="utf-8")
CLI = (ROOT / "tools/mobile/chimera-mobile-flash.sh").read_text(encoding="utf-8")
UPGRADE = (ROOT / "tools/mobile/chimera-mobile-upgrade.py").read_text(encoding="utf-8")


def test_gui_exposes_only_profiled_flash_and_owner_authorized_upgrade():
    assert "Flash ROM" in GUI
    assert "Apply upgrade (userdata untouched)" in GUI
    assert "Advanced Generic Flash" not in GUI
    assert "generic_flash" not in GUI


def test_cli_refuses_profile_free_generic_flash():
    assert 'generic-flash)' in CLI
    assert "Generic profile-free flashing is disabled" in CLI
    generic = CLI.split("generic-flash)", 1)[1].split(";;", 1)[0]
    assert "Generic profile-free flashing is disabled" in generic
    assert "fastboot" not in generic
    assert "subprocess.run" not in generic
    help_text = CLI.split('help)', 1)[1]
    assert "Disabled: profile-free flashing is refused" in help_text
    assert "GENERIC_MANIFEST" not in help_text
    assert "Advanced generic Fastboot partition flashing" not in help_text


def test_upgrade_never_writes_user_data_or_security_partitions():
    for protected in ("userdata", "metadata", "frp", "persist", "misc"):
        assert protected in UPGRADE
    assert "userdata was not written" in UPGRADE
    assert "flash_locked" in UPGRADE
    assert "verified_boot" in UPGRADE


def test_no_security_bypass_commands_are_exposed():
    lower = GUI.lower() + CLI.lower() + UPGRADE.lower()
    for forbidden in ("fastboot oem unlock", "fastboot flashing unlock", "fastboot oem frp", "disable-verity"):
        assert forbidden not in lower
