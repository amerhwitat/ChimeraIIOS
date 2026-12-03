import hashlib
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from drivers.driver_rollback import DriverBinding, DriverRollbackError, DriverRollbackManager

def make_binding(path: Path, version="0.1", payload=b"known-good-driver"):
    path.write_bytes(payload)
    return DriverBinding("pci:0000:03:00.0","koronos-r8169",version,
        hashlib.sha256(payload).hexdigest(),"E4",str(path),"2026-12-01T00:00:00Z")

class DriverRollbackTests(unittest.TestCase):
    def test_snapshot_and_explicit_rollback(self):
        with TemporaryDirectory() as td:
            root=Path(td); manager=DriverRollbackManager(root/"state.json",root/"snapshots")
            manager.record_known_good(make_binding(root/"driver.pkg"))
            result=manager.rollback("pci:0000:03:00.0",explicit_user_approval=True,
                verify_package=lambda p,h:hashlib.sha256(p.read_bytes()).hexdigest()==h,
                activate_binding=lambda r:r["driver_id"]=="koronos-r8169")
            self.assertEqual(result["restored_version"],"0.1")

    def test_approval_required(self):
        with TemporaryDirectory() as td:
            root=Path(td); manager=DriverRollbackManager(root/"state.json",root/"snapshots")
            manager.record_known_good(make_binding(root/"driver.pkg"))
            with self.assertRaisesRegex(DriverRollbackError,"approval"):
                manager.rollback("pci:0000:03:00.0",explicit_user_approval=False,
                    verify_package=lambda *_:True,activate_binding=lambda *_:True)

    def test_hash_mismatch_never_activates(self):
        with TemporaryDirectory() as td:
            root=Path(td); manager=DriverRollbackManager(root/"state.json",root/"snapshots")
            manager.record_known_good(make_binding(root/"driver.pkg")); called=[]
            with self.assertRaisesRegex(DriverRollbackError,"integrity"):
                manager.rollback("pci:0000:03:00.0",explicit_user_approval=True,
                    verify_package=lambda *_:False,activate_binding=lambda *_:called.append(1))
            self.assertEqual(called,[])

    def test_select_older_known_good_snapshot(self):
        with TemporaryDirectory() as td:
            root=Path(td); manager=DriverRollbackManager(root/"state.json",root/"snapshots")
            old_path=root/"driver-0.1.pkg"
            old_snapshot=manager.record_known_good(make_binding(old_path))
            new_payload=b"new-driver-version"; new_path=root/"driver-0.2.pkg"
            new_path.write_bytes(new_payload)
            new_binding=DriverBinding("pci:0000:03:00.0","koronos-r8169","0.2",
                hashlib.sha256(new_payload).hexdigest(),"E4",str(new_path),"2026-12-02T00:00:00Z")
            manager.record_known_good(new_binding)
            self.assertEqual(len(manager.list_snapshots("pci:0000:03:00.0")),2)
            result=manager.rollback("pci:0000:03:00.0",explicit_user_approval=True,
                snapshot_id=old_snapshot.name,
                verify_package=lambda p,h:hashlib.sha256(p.read_bytes()).hexdigest()==h,
                activate_binding=lambda r:r["version"]=="0.1")
            self.assertEqual(result["restored_version"],"0.1")

if __name__=="__main__":
    unittest.main()
