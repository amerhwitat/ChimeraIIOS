"""Explicit, auditable driver rollback transactions.

This module manages driver binding metadata only. A privileged native adapter must
perform the actual device unbind/rebind; this module never runs shell commands,
loads kernel modules, or installs binaries.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import tempfile
from typing import Callable


@dataclass(frozen=True)
class DriverBinding:
    device_id: str
    driver_id: str
    version: str
    package_sha256: str
    evidence: str
    package_path: str
    installed_at: str


class DriverRollbackError(RuntimeError):
    pass


def _atomic_json(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=path.name + ".", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=2, sort_keys=True)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    except Exception:
        try:
            os.unlink(temporary)
        except FileNotFoundError:
            pass
        raise


class DriverRollbackManager:
    """Keep immutable known-good snapshots and request adapter-backed rollback."""

    def __init__(self, state_path: Path, snapshot_dir: Path):
        self.state_path = Path(state_path)
        self.snapshot_dir = Path(snapshot_dir)

    def _state(self) -> dict:
        if not self.state_path.exists():
            return {"schema": "koronos-driver-state/v1", "devices": {}}
        state = json.loads(self.state_path.read_text(encoding="utf-8"))
        if state.get("schema") != "koronos-driver-state/v1":
            raise DriverRollbackError("unsupported driver state schema")
        if not isinstance(state.get("devices"), dict):
            raise DriverRollbackError("invalid driver state")
        return state

    def record_known_good(self, binding: DriverBinding) -> Path:
        if not binding.device_id or not binding.driver_id or not binding.version:
            raise DriverRollbackError("device, driver and version are required")
        if len(binding.package_sha256) != 64 or any(
            char not in "0123456789abcdef" for char in binding.package_sha256.lower()
        ):
            raise DriverRollbackError("a valid SHA-256 digest is required")
        if binding.evidence not in {"E4-lab-hardware-test", "E5-release-deployment", "E4", "E5"} or not binding.package_path:
            raise DriverRollbackError("only E4/E5 evidence and a package path can be marked known-good")
        snapshot = {
            **asdict(binding),
            "recorded_at": datetime.now(timezone.utc).isoformat(),
            "known_good": True,
        }
        target = self.snapshot_dir / (binding.device_id.replace("/", "_") + ".json")
        _atomic_json(target, snapshot)
        state = self._state()
        state["devices"][binding.device_id] = {
            "current": asdict(binding),
            "known_good_snapshot": str(target),
            "updated_at": snapshot["recorded_at"],
        }
        _atomic_json(self.state_path, state)
        return target

    def rollback(
        self,
        device_id: str,
        *,
        explicit_user_approval: bool,
        verify_package: Callable[[Path, str], bool],
        activate_binding: Callable[[dict], bool],
    ) -> dict:
        if explicit_user_approval is not True:
            raise DriverRollbackError("explicit per-device user approval is required")
        state = self._state()
        device = state["devices"].get(device_id)
        if not device:
            raise DriverRollbackError("no saved binding exists for this device")
        snapshot_path = Path(device["known_good_snapshot"])
        if not snapshot_path.is_file():
            raise DriverRollbackError("known-good driver snapshot is missing")
        snapshot = json.loads(snapshot_path.read_text(encoding="utf-8"))
        package_path = Path(snapshot["package_path"])
        if not package_path.is_file() or not verify_package(
            package_path, snapshot["package_sha256"]
        ):
            raise DriverRollbackError("rollback package failed integrity verification")
        if activate_binding(snapshot) is not True:
            raise DriverRollbackError("native adapter did not confirm rollback activation")
        state["devices"][device_id]["current"] = {
            key: snapshot[key] for key in (
                "device_id", "driver_id", "version", "package_sha256",
                "evidence", "package_path", "installed_at"
            )
        }
        state["devices"][device_id]["updated_at"] = datetime.now(timezone.utc).isoformat()
        _atomic_json(self.state_path, state)
        return {
            "ok": True,
            "device_id": device_id,
            "restored_driver": snapshot["driver_id"],
            "restored_version": snapshot["version"],
            "evidence": snapshot["evidence"],
        }
