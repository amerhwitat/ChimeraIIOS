"""The GUI must expose the compliant, data-preserving upgrade path only."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GUI = ROOT / "tools" / "mobile" / "chimera-mobile-flash-gui.py"
PLANNER = ROOT / "tools" / "mobile" / "chimera-mobile-upgrade.py"


def test_gui_wires_the_data_preserving_planner():
    source = GUI.read_text(encoding="utf-8")
    assert "chimera-mobile-upgrade.py" in source
    for token in ('"--facts"', '"--plan"', '"--backup"', '"--restore"', '"--apply"',
                  '"--accept-owner-authorization"', '"--skip-backup"'):
        assert token in source, token
    assert "userdata untouched" in source
    assert "no unlock / Verified Boot / FRP bypass" in source
    assert source.count("messagebox.askyesno") >= 5


def test_planner_refuses_bypass_and_protected_partitions():
    source = PLANNER.read_text(encoding="utf-8")
    assert "FORBIDDEN" in source
    for partition in ("userdata", "metadata", "frp", "persist", "misc"):
        assert partition in source
    assert "flash_locked" in source
    assert "official owner-authorized OEM unlock" in source
    assert "disables Verified Boot" in source
    assert "Verified Boot is out of scope" in source
    assert "SHA-256 mismatch" in source
    assert "--accept-owner-authorization" in source
    # There is no code path that unlocks, wipes FRP or writes userdata.
    for forbidden in ("fastboot oem unlock", "fastboot flashing unlock", "frp bypass", "erase userdata"):
        assert forbidden not in source.lower()


def test_generic_unprofiled_flashing_is_disabled():
    cli = (ROOT / "tools" / "mobile" / "chimera-mobile-flash.sh").read_text(encoding="utf-8")
    gui = GUI.read_text(encoding="utf-8")
    assert "generic-flash)" in cli
    assert "Generic partition flashing is disabled" in cli
    assert "generic_flash()" not in cli
    assert "Advanced Generic Flash" not in gui
    assert "def generic_flash" not in gui


def test_separate_gui_build_script_is_present_and_safe():
    build_script = ROOT / "tools" / "mobile" / "build-chimera-mobile-flash-gui.sh"
    source = build_script.read_text(encoding="utf-8")
    assert "--check" in source and "--build" in source
    assert "chimera-mobile-flash-tool-source.zip" in source
    assert "does not bypass OEM authorization" in source

    assert not (ROOT / "tools" / "mobile" / "generic-flash-manifest.example.json").exists()


def test_generated_research_package_is_never_treated_as_flashable():
    builder = (ROOT / "tools" / "mobile" / "chimera-mobile-build.py").read_text(encoding="utf-8")
    cli = (ROOT / "tools" / "mobile" / "chimera-mobile-flash.sh").read_text(encoding="utf-8")
    gui = GUI.read_text(encoding="utf-8")
    assert "def profile_matches" in builder
    assert "required=(\"manufacturer\",\"model\",\"device\",\"architecture\")" in builder
    assert '"flashable":flashable' in builder
    assert '"vendor_authorized") is True' in builder
    assert '"signature_verified") is True' in builder
    assert '"authorization_reference")' in builder
    assert '"rollback_index") is not None' in builder
    assert "Direct ROM flashing is disabled" in cli
    assert "fastboot flash" not in cli
    assert "report.get(\"flashable\") is not True" in gui
    assert 'self.flash_button.state(["disabled"])' in gui
    assert 'self.flash_button.state(["!disabled"])' in gui
