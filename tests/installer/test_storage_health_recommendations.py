import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MODULE = ROOT / "tools/installer/storage_operations.py"
if not MODULE.is_file():
    MODULE = ROOT / "vendor/chimera-ii-os/source/tools/installer/storage_operations.py"
spec = importlib.util.spec_from_file_location("storage_operations_health_test", MODULE)
storage = importlib.util.module_from_spec(spec)
spec.loader.exec_module(storage)

def test_disk_recommendations_are_read_only_and_health_gated(monkeypatch):
    monkeypatch.setattr(storage, "disks", lambda: [
        {"path":"/dev/nvme0n1","model":"Fast SSD","serial":"A1","tran":"nvme","rota":0},
        {"path":"/dev/sda","model":"Bulk HDD","serial":"B2","tran":"sata","rota":1},
        {"path":"/dev/sdb","model":"Unknown","serial":"C3","tran":"usb","rota":None},
    ])
    statuses = {"/dev/nvme0n1":{"status":"passed","reason":"ok"},
                "/dev/sda":{"status":"failing","reason":"failed"},
                "/dev/sdb":{"status":"unknown","reason":"unavailable"}}
    monkeypatch.setattr(storage, "smart_health", lambda path: statuses[path])
    result = storage.recommend_disks()
    assert result[0]["medium"] == "NVMe SSD"
    assert "preferred system-disk candidate" in result[0]["recommendation"]
    assert "avoid for installation" in result[1]["recommendation"]
    assert "manual health inspection required" in result[2]["recommendation"]
    assert all("recommendation" in item for item in result)

def test_smart_health_command_is_read_only(monkeypatch):
    commands = []
    class Completed:
        stdout = '{"smart_status":{"passed":true}}'
        stderr = ""
        returncode = 0
    monkeypatch.setattr(storage.shutil, "which", lambda name: "/usr/sbin/smartctl")
    monkeypatch.setattr(storage, "run", lambda args: (commands.append(args) or Completed()))
    result = storage.smart_health("/dev/testdisk")
    assert result["status"] == "passed"
    assert commands == [["smartctl", "-H", "-j", "/dev/testdisk"]]
