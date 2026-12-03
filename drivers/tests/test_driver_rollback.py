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
