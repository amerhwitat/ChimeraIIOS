from pathlib import Path
import importlib.util
import json
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("storage_operations", ROOT / "tools/installer/storage_operations.py")
storage = importlib.util.module_from_spec(spec)
spec.loader.exec_module(storage)

def test_storage_operations_default_to_dry_run_and_require_explicit_confirmation():
    import argparse
    args = argparse.Namespace(operation="format", device="/dev/testdisk", number=2,
        start="1MiB", end="100%", filesystem="ext4", vg="", lv="", size="100%FREE",
        apply=False, confirm="")
    storage.resolve_disk = lambda _: {"path":"/dev/testdisk","serial":"TEST-ONLY","type":"disk","children":[{"path":"/dev/testdisk2","type":"part","mountpoints":[]}]}
    result = storage.execute(args)
    assert result["mode"] == "dry-run"
    assert result["destructive"] is True
    assert result["confirmation_phrase"] == "FORMAT /dev/testdisk2 AS EXT4 ON DISK SERIAL:TEST-ONLY"
    assert result["native_koronos_supported"] is False

def test_storage_adapter_refuses_mounted_disk():
    try:
        storage.assert_unmounted({"path":"/dev/testdisk","mountpoints":["/"],"children":[]})
    except ValueError as exc:
        assert "mounted" in str(exc)
    else:
        raise AssertionError("mounted disk was not rejected")

def test_storage_adapter_rejects_unknown_filesystem_and_untrusted_boundary():
    storage.resolve_disk = lambda _: {"path":"/dev/testdisk","serial":"TEST-ONLY","type":"disk","children":[]}
    try:
        storage.plan("format","/dev/testdisk",filesystem="vfs")
    except ValueError as exc:
        assert "unsupported filesystem" in str(exc)
    else:
        raise AssertionError("unknown filesystem accepted")
    try:
        storage.plan("create","/dev/testdisk",start="1; rm -rf /",end="100%")
    except ValueError as exc:
        assert "boundaries" in str(exc)
    else:
        raise AssertionError("invalid partition boundary accepted")


def test_lvm_plan_includes_explicit_logical_volume_filesystem():
    storage.resolve_disk = lambda _: {"path":"/dev/testdisk","serial":"TEST-ONLY","type":"disk","children":[{"path":"/dev/testdisk2","type":"part","mountpoints":[]}]}
    result = storage.plan("lvm","/dev/testdisk",number=2,vg="chimera_vg",lv="root",filesystem="ext4")
    assert result["command"] == ["pvcreate","/dev/testdisk2"]
    assert result["logical_volume"] == "/dev/chimera_vg/root"
    assert result["format_command"] == ["mkfs.ext4","-F","/dev/chimera_vg/root"]
    assert result["confirmation_phrase"] == "INITIALIZE LVM ON /dev/testdisk2 DISK SERIAL:TEST-ONLY"

def test_desktop_and_installer_expose_live_arabic_english_switch():
    js = (ROOT / "desktop/aurora-shell/assets/i18n.js").read_text(encoding="utf-8")
    html = (ROOT / "desktop/aurora-shell/index.html").read_text(encoding="utf-8")
    gui = json.loads((ROOT / "installer/gui/aurora-installer-ui.json").read_text(encoding="utf-8"))
    assert 'id = "tbLanguage"' in js
    assert 'localStorage.setItem("aurora.uiLanguage"' in js
    assert 'Alt+Shift+L' in js
    assert 'assets/i18n.js' in html
    assert gui["language_support"]["available"] == ["en","ar"]
    assert gui["language_support"]["switchable_during_install"] is True
    builder = (ROOT / "build-chimera-iso.sh").read_text(encoding="utf-8")
    assert 'storage_operations.py' in builder
    assert 'aurora-installer-ui.json' in builder
    installer = (ROOT / "installer/gui/aurora-installer.sh").read_text(encoding="utf-8")
    assert 'configure_storage_operations()' in installer
    assert 'storage_operations.py' in installer
    assert 'CREATE PARTITION ON' in (ROOT / "tools/installer/storage_operations.py").read_text(encoding="utf-8")

def test_ext2_and_ext3_are_supported_and_vfs_is_not_a_format():
    assert storage.FILESYSTEMS["ext2"] == ("mkfs.ext2",)
    assert storage.FILESYSTEMS["ext3"] == ("mkfs.ext3",)
    storage.resolve_disk = lambda _: {"path":"/dev/testdisk","serial":"TEST-ONLY","type":"disk","children":[]}
    try:
        storage.plan("format", "/dev/testdisk", filesystem="vfs")
    except ValueError as exc:
        assert "VFS is a kernel abstraction" in str(exc)
    else:
        raise AssertionError("VFS must not be offered as a disk formatter")

def test_qfs_requires_explicit_backend_qualification():
    import os
    previous = os.environ.pop("CHIMERA_QFS_FORMATTER_VALIDATED", None)
    try:
        try:
            storage.ensure_tools(["mkfs.qfs"])
        except RuntimeError as exc:
            assert "not qualified" in str(exc)
        else:
            raise AssertionError("QFS must remain disabled without explicit qualification")
    finally:
        if previous is not None:
            os.environ["CHIMERA_QFS_FORMATTER_VALIDATED"] = previous

def test_installer_language_can_be_reselected_between_setup_stages():
    script = (ROOT / "installer/gui/aurora-installer.sh").read_text(encoding="utf-8")
    assert script.count("choose_installer_language") >= 7
    assert 'installer_text "Change language"' in script
    assert 'installer_text "Delete partition"' in script
    assert 'installer_text "Format partition"' in script
    assert 'installer_text "Create LVM volume"' in script
    assert '--column="Model" FALSE "${rows[1]}"' in script
    assert 'if [[ "$action" == "$(installer_text "Create partition")" ]]; then' in script

def test_shared_web_shell_loads_bilingual_switch():
    html = (ROOT / "desktop/web-shell/index.html").read_text(encoding="utf-8")
    js = (ROOT / "desktop/web-shell/i18n.js").read_text(encoding="utf-8")
    assert 'src="i18n.js"' in html
    assert "koronos.uiLanguage" in js
    assert "Alt+Shift+L" in js
    assert "document.documentElement.dir" in js

def test_apply_refuses_disk_without_stable_identity_before_any_write():
    import argparse
    args = argparse.Namespace(operation="format", device="/dev/testdisk", number=2,
        start="1MiB", end="100%", filesystem="ext4", vg="", lv="", size="100%FREE",
        apply=True, confirm="FORMAT /dev/testdisk2 AS EXT4 ON DISK UNVERIFIED")
    storage.resolve_disk = lambda _: {"path":"/dev/testdisk","type":"disk","children":[{"path":"/dev/testdisk2","type":"part","mountpoints":[]}]}
    try:
        storage.execute(args)
    except PermissionError as exc:
        assert "stable serial or WWN identity" in str(exc)
    else:
        raise AssertionError("destructive operation accepted without stable disk identity")


def test_partition_path_uses_sata_and_nvme_device_conventions():
    assert storage.partition_path("/dev/sda", 2) == "/dev/sda2"
    assert storage.partition_path("/dev/nvme0n1", 2) == "/dev/nvme0n1p2"

if __name__ == "__main__":
    tests = [test_storage_operations_default_to_dry_run_and_require_explicit_confirmation,
             test_storage_adapter_refuses_mounted_disk,
             test_storage_adapter_rejects_unknown_filesystem_and_untrusted_boundary,
             test_lvm_plan_includes_explicit_logical_volume_filesystem,
             test_desktop_and_installer_expose_live_arabic_english_switch,
             test_ext2_and_ext3_are_supported_and_vfs_is_not_a_format,
             test_qfs_requires_explicit_backend_qualification,
             test_installer_language_can_be_reselected_between_setup_stages,
             test_shared_web_shell_loads_bilingual_switch,
             test_apply_refuses_disk_without_stable_identity_before_any_write,
             test_partition_path_uses_sata_and_nvme_device_conventions]
    for test in tests: test()
    print(f"PASS: {len(tests)} storage/i18n tests")
