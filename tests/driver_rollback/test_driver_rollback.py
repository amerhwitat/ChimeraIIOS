import hashlib, json
from pathlib import Path
import pytest
from drivers.driver_rollback import DriverBinding, DriverRollbackError, DriverRollbackManager

def make_binding(path):
    payload=b"known-good-driver"
    path.write_bytes(payload)
    return DriverBinding("pci:0000:03:00.0","koronos-r8169","0.1",hashlib.sha256(payload).hexdigest(),"E4",str(path),"2026-12-01T00:00:00Z")

def test_snapshot_and_explicit_rollback(tmp_path):
    manager=DriverRollbackManager(tmp_path/"state.json",tmp_path/"snapshots")
    manager.record_known_good(make_binding(tmp_path/"driver.pkg"))
    result=manager.rollback("pci:0000:03:00.0",explicit_user_approval=True,
        verify_package=lambda p,h:hashlib.sha256(p.read_bytes()).hexdigest()==h,
        activate_binding=lambda r:r["driver_id"]=="koronos-r8169")
    assert result["restored_version"]=="0.1"

def test_approval_required(tmp_path):
    manager=DriverRollbackManager(tmp_path/"state.json",tmp_path/"snapshots")
    manager.record_known_good(make_binding(tmp_path/"driver.pkg"))
    with pytest.raises(DriverRollbackError,match="approval"):
        manager.rollback("pci:0000:03:00.0",explicit_user_approval=False,verify_package=lambda *_:True,activate_binding=lambda *_:True)

def test_hash_mismatch_never_activates(tmp_path):
    manager=DriverRollbackManager(tmp_path/"state.json",tmp_path/"snapshots")
    manager.record_known_good(make_binding(tmp_path/"driver.pkg")); called=[]
    with pytest.raises(DriverRollbackError,match="integrity"):
        manager.rollback("pci:0000:03:00.0",explicit_user_approval=True,verify_package=lambda *_:False,activate_binding=lambda *_:called.append(1))
    assert called==[]
