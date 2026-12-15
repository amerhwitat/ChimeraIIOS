"""Explicit, auditable driver rollback transactions.

This module manages driver binding metadata only. A privileged native adapter must
perform the actual device unbind/rebind; this module never runs shell commands,
loads kernel modules, or installs binaries.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, replace
from datetime import datetime, timezone
import hashlib
import json
import os
import re
import shutil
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

        source = Path(binding.package_path)
        if not source.is_file():
            raise DriverRollbackError("driver package is missing")
        digest = binding.package_sha256.lower()
        actual = hashlib.sha256(source.read_bytes()).hexdigest()
        if actual != digest:
            raise DriverRollbackError("driver package SHA-256 does not match the declared digest")

        # Preserve the actual package bytes, not only a path that may later be
        # overwritten by an update. The content-addressed copy is verified both
        # before and after the atomic rename.
        package_dir = self.snapshot_dir / "packages"
        package_dir.mkdir(parents=True, exist_ok=True)
        package_copy = package_dir / f"{digest}.pkg"
        if package_copy.exists():
            copied_digest = hashlib.sha256(package_copy.read_bytes()).hexdigest()
            if copied_digest != digest:
                raise DriverRollbackError("existing immutable driver package snapshot failed integrity")
        else:
            fd, temporary = tempfile.mkstemp(prefix=digest + ".", suffix=".tmp", dir=package_dir)
            try:
                with os.fdopen(fd, "wb") as output, source.open("rb") as input_stream:
                    shutil.copyfileobj(input_stream, output)
                    output.flush()
                    os.fsync(output.fileno())
                if hashlib.sha256(Path(temporary).read_bytes()).hexdigest() != digest:
                    raise DriverRollbackError("copied driver package failed integrity verification")
                os.chmod(temporary, 0o444)
                os.replace(temporary, package_copy)
            finally:
                try:
                    os.unlink(temporary)
                except FileNotFoundError:
                    pass

        safe_device = re.sub(r"[^A-Za-z0-9_.:-]", "_", binding.device_id)
        if safe_device in {"", ".", ".."}:
            raise DriverRollbackError("device identifier is not safe for a snapshot filename")
        stored_binding = replace(binding, package_sha256=digest, package_path=str(package_copy))
        snapshot = {
            **asdict(stored_binding),
            "recorded_at": datetime.now(timezone.utc).isoformat(),
            "known_good": True,
            "package_snapshot_sha256": digest,
        }
        target = self.snapshot_dir / (safe_device + ".json")
        _atomic_json(target, snapshot)
        state = self._state()
        state["devices"][binding.device_id] = {
            "current": asdict(stored_binding),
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
