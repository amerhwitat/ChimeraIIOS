import json, subprocess, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
SCRIPT=ROOT/'installer/chimera_installer.py'
def test_planner_emits_schema(tmp_path):
    out=tmp_path/'plan.json'
    subprocess.run([sys.executable,str(SCRIPT),'--edition','desktop','--output',str(out)],check=True)
    data=json.loads(out.read_text())
    assert data['schema']=='CHIMERA-INSTALL-PLAN-1'
    assert data['selection']['edition']=='desktop'
    assert data['selection']['disk_policy'].startswith('never')


def test_macos_diskutil_parser_preserves_partition_and_volume_identity():
    import plistlib
    from importlib.util import spec_from_file_location, module_from_spec
    spec = spec_from_file_location("chimera_installer", SCRIPT)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    payload = plistlib.dumps({
        "AllDisksAndPartitions": [{
            "DeviceIdentifier": "disk0", "DeviceNode": "/dev/disk0",
            "Size": 1000, "Content": "GUID_partition_scheme",
            "Partitions": [{
                "DeviceIdentifier": "disk0s1", "DeviceNode": "/dev/disk0s1",
                "Size": 100, "Content": "EFI", "VolumeName": "EFI",
                "VolumeUUID": "volume-uuid", "PartitionUUID": "partition-uuid"
            }]
        }]
    })
    disks = module.parse_macos_diskutil_plist(payload)
    assert disks[0]["device"] == "disk0"
    assert disks[0]["partitions"][0]["device"] == "disk0s1"
    assert disks[0]["partitions"][0]["volume_uuid"] == "volume-uuid"
    assert disks[0]["partitions"][0]["partition_uuid"] == "partition-uuid"


def test_macos_diskutil_parser_rejects_invalid_plist():
    from importlib.util import spec_from_file_location, module_from_spec
    spec = spec_from_file_location("chimera_installer", SCRIPT)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.parse_macos_diskutil_plist(b"not-a-plist") == []



def test_network_setup_is_ipv4_first_and_ipv6_is_opt_in():
    from importlib.util import spec_from_file_location, module_from_spec
    spec = spec_from_file_location("chimera_installer", SCRIPT)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    inventory = {"network_devices": [{"name": "enp0s3", "driver": "e1000"}]}
    default = module.network_setup_plan(inventory)
    assert default["ipv4"] == {"enabled": True, "method": "dhcp", "fallback": "manual"}
    assert default["ipv6"]["enabled"] is False
    assert default["selected_adapter"] is None
    assert default["adapter_selection_required"] is True
    opted_in = module.network_setup_plan(inventory, enable_ipv6=True)
    assert opted_in["ipv6"]["enabled"] is True
    assert opted_in["ipv4"]["enabled"] is True
    assert "proposal-only" in opted_in["apply_policy"]


def test_storage_candidates_rank_fast_media_and_protect_existing_system_disk():
    from importlib.util import spec_from_file_location, module_from_spec
    spec = spec_from_file_location("chimera_installer_storage", SCRIPT)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    candidates = module.build_storage_candidates([
        {"name": "sda", "path": "/dev/sda", "model": "Rotational Disk", "tran": "sata",
         "rota": "1", "mountpoints": ["/"]},
        {"name": "sdb", "path": "/dev/sdb", "model": "SATA SSD", "tran": "sata",
         "rota": "0", "size": 500_000_000_000},
        {"name": "nvme0n1", "path": "/dev/nvme0n1", "model": "NVMe SSD", "tran": "nvme",
         "rota": "0", "size": 1_000_000_000_000},
    ], "linux")
    assert [item["medium"] for item in candidates] == ["nvme", "ssd", "hdd"]
    protected = next(item for item in candidates if item["device"] == "/dev/sda")
    assert protected["is_system"] is True
    assert protected["safe_to_overwrite"] is False
    assert "never overwrite" in protected["recommendation"]


def test_mounted_data_disk_is_not_marked_safe_to_overwrite():
    from importlib.util import spec_from_file_location, module_from_spec
    spec = spec_from_file_location("chimera_installer_storage_mounted", SCRIPT)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    candidates = module.build_storage_candidates([
        {"name": "sdc", "path": "/dev/sdc", "model": "Data SSD", "tran": "sata",
         "rota": "0", "mountpoints": ["/srv/data"]}
    ], "linux")
    assert candidates[0]["is_mounted"] is True
    assert candidates[0]["safe_to_overwrite"] is False
    assert "mounted data disk" in candidates[0]["recommendation"]
