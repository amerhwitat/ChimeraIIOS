"""Safe driver rollback metadata manager; actual device activation is delegated."""
from __future__ import annotations
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import json, os, tempfile
from pathlib import Path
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

def _atomic_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=path.name + ".", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(value, stream, indent=2, sort_keys=True)
            stream.write("\n"); stream.flush(); os.fsync(stream.fileno())
        os.replace(tmp, path)
    except Exception:
        try: os.unlink(tmp)
        except FileNotFoundError: pass
        raise

class DriverRollbackManager:
    def __init__(self, state_path: Path, snapshot_dir: Path):
        self.state_path, self.snapshot_dir = Path(state_path), Path(snapshot_dir)

    def _state(self):
        if not self.state_path.exists():
            return {"schema":"koronos-driver-state/v1","devices":{}}
        state=json.loads(self.state_path.read_text(encoding="utf-8"))
        if state.get("schema")!="koronos-driver-state/v1" or not isinstance(state.get("devices"),dict):
            raise DriverRollbackError("invalid or unsupported driver state")
        return state

    def record_known_good(self, binding: DriverBinding) -> Path:
        if not binding.device_id or not binding.driver_id or not binding.version:
            raise DriverRollbackError("device, driver and version are required")
        if len(binding.package_sha256)!=64 or any(c not in "0123456789abcdef" for c in binding.package_sha256.lower()):
            raise DriverRollbackError("valid SHA-256 required")
        if binding.evidence not in {"E4-lab-hardware-test", "E5-release-deployment", "E4", "E5"} or not binding.package_path:
            raise DriverRollbackError("only E4/E5 evidence and a package path can be marked known-good")
        record={**asdict(binding),"recorded_at":datetime.now(timezone.utc).isoformat(),"known_good":True}
        device_dir=self.snapshot_dir/binding.device_id.replace("/","_")
        device_dir.mkdir(parents=True,exist_ok=True)
        stamp=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        target=device_dir/f"{stamp}-{binding.package_sha256[:12]}.json"
        _atomic_json(target,record)
        state=self._state()
        previous=state["devices"].get(binding.device_id,{})
        history=list(previous.get("history",[]))
        legacy=previous.get("known_good_snapshot")
        if legacy and legacy not in history:
            history.append(legacy)
        history.append(str(target))
        state["devices"][binding.device_id]={"current":asdict(binding),"known_good_snapshot":str(target),"history":history,"updated_at":record["recorded_at"]}
        _atomic_json(self.state_path,state)
        return target

    def list_snapshots(self, device_id: str) -> list[dict]:
        device=self._state()["devices"].get(device_id)
        if not device:
            return []
        paths=list(device.get("history",[]))
        legacy=device.get("known_good_snapshot")
        if legacy and legacy not in paths:
            paths.append(legacy)
        snapshots=[]
        for raw in paths:
            path=Path(raw)
            if path.is_file():
                snapshots.append(json.loads(path.read_text(encoding="utf-8")))
        return snapshots

    def rollback(self, device_id: str, *, explicit_user_approval: bool,
                 verify_package: Callable[[Path,str],bool],
                 activate_binding: Callable[[dict],bool],
                 snapshot_id: str | None = None) -> dict:
        if explicit_user_approval is not True:
            raise DriverRollbackError("explicit per-device user approval is required")
        state=self._state(); device=state["devices"].get(device_id)
        if not device: raise DriverRollbackError("no saved binding exists for this device")
        candidates=list(device.get("history",[]))
        if not candidates and device.get("known_good_snapshot"):
            candidates=[device["known_good_snapshot"]]
        if snapshot_id:
            matches=[p for p in candidates if Path(p).name==snapshot_id or Path(p).stem==snapshot_id]
            if len(matches)!=1:
                raise DriverRollbackError("requested historical snapshot not found or ambiguous")
            snapshot_path=Path(matches[0])
        else:
            snapshot_path=Path(device.get("known_good_snapshot") or (candidates[-1] if candidates else ""))
        if not snapshot_path.is_file(): raise DriverRollbackError("known-good snapshot missing")
        snapshot=json.loads(snapshot_path.read_text(encoding="utf-8"))
        package=Path(snapshot["package_path"])
        if not package.is_file() or not verify_package(package,snapshot["package_sha256"]):
            raise DriverRollbackError("rollback package failed integrity verification")
        if activate_binding(snapshot) is not True:
            raise DriverRollbackError("native adapter did not confirm rollback activation")
        state["devices"][device_id]["current"]={k:snapshot[k] for k in ("device_id","driver_id","version","package_sha256","evidence","package_path","installed_at")}
        state["devices"][device_id]["updated_at"]=datetime.now(timezone.utc).isoformat()
        _atomic_json(self.state_path,state)
        return {"ok":True,"device_id":device_id,"restored_driver":snapshot["driver_id"],"restored_version":snapshot["version"],"evidence":snapshot["evidence"]}
