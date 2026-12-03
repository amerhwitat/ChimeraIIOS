#!/usr/bin/env python3
"""Regression tests for the non-destructive Chimera II installer planner."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "installer"))
sys.path.insert(0, str(ROOT / "installer"))

from installer_plan import build_plan, load_capability_catalog  # noqa: E402
import chimera_installer as native_installer  # noqa: E402


def test_linux_workstation_plan_is_safe() -> None:
    plan = build_plan("linux", "workstation")
    assert plan["schema"] == "chimera-ii-installer-plan"
    assert plan["platform"] == "linux"
    assert plan["profile"] == "workstation"
    assert plan["dry_run"] is True
    assert plan["destructive_storage"] is False
    assert plan["storage_policy"]["partition_table"] == "GPT"
    assert "hardware_inventory" in plan["steps"]
    assert "driver_plan" in plan["steps"]
    assert "aurora_wayland_optional" in plan["steps"]


def test_windows_server_plan_and_catalog() -> None:
    catalog = load_capability_catalog(ROOT / "tools" / "installer" / "installer_capabilities.json")
    assert isinstance(catalog, dict)
    plan = build_plan("windows", "server", dry_run=True)
    assert plan["platform"] == "windows"
    assert plan["profile"] == "server"
    assert plan["destructive_storage"] is False
    assert plan["driver_sources"] == ["windows_driver_catalog"]
    assert "network_services" in plan["steps"]
    assert "storage_services" in plan["steps"]




def test_native_plan_records_network_and_safe_storage() -> None:
    inventory = {
        "architecture": "x86_64", "virtualization": "none",
        "memory_bytes": 8 * 1024**3, "disks": [{"name": "sda", "type": "disk"}],
        "network_interfaces": [{"name": "ens33", "pci_vendor": "0x15ad", "pci_device": "0x07b0"}]
    }
    plan = native_installer.plan(inventory, "desktop", 4096, "sda")
    assert plan["network"]["interfaces"][0]["name"] == "ens33"
    assert plan["network"]["offline_allowed"] is True
    assert plan["storage"]["selected_target"] == "sda"
    assert plan["storage"]["formatting_enabled"] is False
    assert plan["storage"]["destructive_actions"] == []
    assert plan["driver_policy"]["auto_replace"] is False
    assert plan["source"]["metadata_verified"] is False


def test_native_plan_rejects_uninventoried_disk() -> None:
    inventory = {"architecture": "x86_64", "virtualization": "none",
                 "memory_bytes": 8 * 1024**3, "disks": [{"name": "sda"}],
                 "network_interfaces": []}
    try:
        native_installer.plan(inventory, "desktop", 4096, "sdb")
    except SystemExit as exc:
        assert "not in the detected inventory" in str(exc)
    else:
        raise AssertionError("un-inventoried target disk was accepted")


def test_native_installer_python_syntax() -> None:
    import py_compile
    py_compile.compile(str(ROOT / "installer" / "chimera_installer.py"), doraise=True)


def test_native_installer_shell_syntax() -> None:
    import subprocess
    subprocess.run(["bash", "-n", str(ROOT / "installer" / "gui" / "aurora-installer.sh")], check=True)


def test_native_plan_network_first_and_multiboot_review() -> None:
    inventory = {
        "architecture": "x86_64", "virtualization": "none",
        "memory_bytes": 8 * 1024**3, "disks": [{"name": "sda", "type": "disk"}],
        "network_interfaces": [],
        "bootloader_evidence": {
            "efi_boot_entries": ["Boot0001* Windows Boot Manager"],
            "os_prober_entries": ["/dev/sda2:Ubuntu:Ubuntu:linux"],
            "note": "read-only"
        }
    }
    plan = native_installer.plan(inventory, "desktop", 4096, "sda", "dual")
    assert [step["id"] for step in plan["workflow"][:2]] == ["network", "source"]
    assert plan["workflow"][-1]["id"] == "summary"
    assert plan["selection"]["install_mode"] == "dual"
    assert plan["review_transaction"]["state"] == "awaiting-review"
    assert plan["review_transaction"]["requires_bootloader_backup_and_restore_plan"] is True
    assert plan["review_transaction"]["destructive_operations_enabled"] is False
    assert plan["storage"]["formatting_enabled"] is False


def test_native_plan_supports_single_multi_and_preserve_modes() -> None:
    inventory = {
        "architecture": "x86_64", "virtualization": "none",
        "memory_bytes": 8 * 1024**3, "disks": [{"name": "sda", "type": "disk"}],
        "network_interfaces": [],
        "bootloader_evidence": {"efi_boot_entries": [], "os_prober_entries": [], "note": "read-only"}
    }
    for mode in ("single", "dual", "multi", "preserve"):
        plan = native_installer.plan(inventory, "desktop", 4096, "sda", mode)
        assert plan["selection"]["install_mode"] == mode
        assert plan["review_transaction"]["summary_required"] is True
        assert plan["review_transaction"]["destructive_operations_enabled"] is False


def test_network_is_first_interactive_installer_phase() -> None:
    phases = json.loads((ROOT / "installer" / "installation_phases.json").read_text())
    by_id = {phase["id"]: phase for phase in phases["phases"]}
    assert by_id["hardware"]["order"] < by_id["network"]["order"]
    assert by_id["network"]["order"] < by_id["source"]["order"]
    assert by_id["source"]["order"] < by_id["locale"]["order"]
    assert by_id["welcome"]["actions"] == ["show_welcome", "show_license"]
    assert by_id["network"]["actions"][0] == "enumerate_pci_usb_nics"
    assert by_id["network"]["order"] == 30
    assert by_id["source"]["order"] == 40
    orders = [phase["order"] for phase in phases["phases"]]
    assert len(orders) == len(set(orders)), "installer phase order values must be unique"
    assert orders == sorted(orders), "installer phases must be stored in execution order"
    assert by_id["identity-security"]["order"] > by_id["security"]["order"]
    network_script = (ROOT / "tools" / "chimera-installer-network.sh").read_text()
    assert "PCI=$vendor:$device" in network_script
    assert "MAC=$mac" in network_script
    assert "IPv4 reachability probe" in network_script
    contract = json.loads((ROOT / "install" / "installer-contract.json").read_text())
    tx = contract["transaction"]
    assert tx.index("network-interface-inventory") < tx.index("installation-source")
    assert contract["network"]["first_interactive_stage"] is True
    assert contract["network"]["offline_fallback"] is True
    assert (ROOT / "tools" / "chimera-installer-network.sh").is_file()
    assert (ROOT / "tools" / "chimera-udhcpc-script.sh").is_file()
    stage = (ROOT / "tools" / "chimera-stage-installer-media.sh").read_text()
    for applet in ("readlink", "basename", "dirname", "ip", "udhcpc", "tee"):
        assert applet in stage.split("for x in ", 1)[1].split("; do", 1)[0]
    assert stage.count('cp -f "$ROOT/tools/chimera-installer-network.sh"') == 1

def test_free_font_families_are_staged_as_optional_packages() -> None:
    script = (ROOT / "tools" / "provision-aurora-rootfs.sh").read_text()
    manifest = json.loads((ROOT / "config" / "aurora" / "font-packages.json").read_text())
    families = {entry["id"] for entry in manifest["families"]}
    assert {"noto", "noto-arabic", "dejavu", "liberation", "freefont"} <= families
    for package in ("fonts-dejavu-core", "fonts-liberation2", "fonts-freefont-otf",
                    "fonts-noto-extra", "fonts-noto-ui-core", "fonts-noto-ui-extra",
                    "fonts-sil-scheherazade", "fonts-hosny-amiri", "fonts-kacst-one"):
        assert package in script
    assert 'install_if_available "$pkg" || true' in script


class InstallerPlanRegressionTests(unittest.TestCase):
    def test_network_first_multiboot_review(self):
        test_native_plan_network_first_and_multiboot_review()

    def test_single_dual_multi_preserve_modes(self):
        test_native_plan_supports_single_multi_and_preserve_modes()

    def test_installer_source_compiles(self):
        test_native_installer_python_syntax()

    def test_free_font_families_are_optional(self):
        test_free_font_families_are_staged_as_optional_packages()

if __name__ == "__main__":
    tests = [test_linux_workstation_plan_is_safe, test_windows_server_plan_and_catalog, test_native_plan_records_network_and_safe_storage, test_native_plan_rejects_uninventoried_disk, test_native_plan_network_first_and_multiboot_review, test_native_plan_supports_single_multi_and_preserve_modes, test_native_installer_python_syntax, test_native_installer_shell_syntax, test_network_is_first_interactive_installer_phase]
    for test in tests:
        test()
    print(f"PASS: {len(tests)} installer planning and safety tests")
