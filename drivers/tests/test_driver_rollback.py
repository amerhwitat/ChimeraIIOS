import hashlib
import json
from pathlib import Path

import pytest

from drivers.python.driver_rollback import (
    DriverBinding,
    DriverRollbackError,
    DriverRollbackManager,
)


def binding(path: Path) -> DriverBinding:
    payload = b"verified-known-good-package"
    path.write_bytes(payload)
    return DriverBinding(
        device_id="pci:0000:03:00.0",
        driver_id="koronos-r8169",
        version="0.1.0",
        package_sha256=hashlib.sha256(payload).hexdigest(),
        evidence="E4-lab-hardware-test",
        package_path=str(path),
        installed_at="2026-12-01T00:00:00Z",
    )


def test_known_good_snapshot_is_recorded_atomically(tmp_path: Path):
    manager = DriverRollbackManager(tmp_path / "state.json", tmp_path / "snapshots")
    snap = manager.record_known_good(binding(tmp_path / "driver.pkg"))
    assert snap.is_file()
    state = json.loads((tmp_path / "state.json").read_text())
    assert state["devices"]["pci:0000:03:00.0"]["known_good_snapshot"] == str(snap)


def test_rollback_requires_explicit_approval(tmp_path: Path):
    manager = DriverRollbackManager(tmp_path / "state.json", tmp_path / "snapshots")
    manager.record_known_good(binding(tmp_path / "driver.pkg"))
    with pytest.raises(DriverRollbackError, match="approval"):
        manager.rollback(
            "pci:0000:03:00.0",
            explicit_user_approval=False,
            verify_package=lambda *_: True,
            activate_binding=lambda *_: True,
        )


def test_rollback_checks_hash_before_activation(tmp_path: Path):
    manager = DriverRollbackManager(tmp_path / "state.json", tmp_path / "snapshots")
    manager.record_known_good(binding(tmp_path / "driver.pkg"))
    activated = []
    with pytest.raises(DriverRollbackError, match="integrity"):
        manager.rollback(
            "pci:0000:03:00.0",
            explicit_user_approval=True,
            verify_package=lambda *_: False,
            activate_binding=lambda *_: activated.append(True),
        )
    assert activated == []


def test_rollback_calls_native_adapter_and_reports_restored_version(tmp_path: Path):
    manager = DriverRollbackManager(tmp_path / "state.json", tmp_path / "snapshots")
    manager.record_known_good(binding(tmp_path / "driver.pkg"))
    result = manager.rollback(
        "pci:0000:03:00.0",
        explicit_user_approval=True,
        verify_package=lambda path, digest: hashlib.sha256(path.read_bytes()).hexdigest() == digest,
        activate_binding=lambda record: record["driver_id"] == "koronos-r8169",
    )
    assert result["ok"] is True
    assert result["restored_version"] == "0.1.0"


def test_known_good_package_bytes_are_snapshotted_and_survive_source_change(tmp_path: Path):
    manager = DriverRollbackManager(tmp_path / "state.json", tmp_path / "snapshots")
    original = binding(tmp_path / "driver.pkg")
    snap = manager.record_known_good(original)
    record = json.loads(snap.read_text())
    package_copy = Path(record["package_path"])
    assert package_copy.is_file()
    assert package_copy.read_bytes() == b"verified-known-good-package"
    assert package_copy.stat().st_mode & 0o222 == 0
    original_path = Path(original.package_path)
    original_path.write_bytes(b"later-driver-update")
    activated = []
    result = manager.rollback(
        "pci:0000:03:00.0",
        explicit_user_approval=True,
        verify_package=lambda path, digest: hashlib.sha256(path.read_bytes()).hexdigest() == digest,
        activate_binding=lambda saved: activated.append(saved["package_path"]) or True,
    )
    assert result["ok"] is True
    assert activated == [str(package_copy)]


def test_known_good_package_hash_mismatch_is_rejected(tmp_path: Path):
    manager = DriverRollbackManager(tmp_path / "state.json", tmp_path / "snapshots")
    path = tmp_path / "driver.pkg"
    path.write_bytes(b"tampered-package")
    item = DriverBinding(
        device_id="pci:0000:03:00.0",
        driver_id="koronos-r8169",
        version="0.1.0",
        package_sha256=hashlib.sha256(b"expected-package").hexdigest(),
        evidence="E4-lab-hardware-test",
        package_path=str(path),
        installed_at="2026-12-01T00:00:00Z",
    )
    with pytest.raises(DriverRollbackError, match="does not match"):
        manager.record_known_good(item)
