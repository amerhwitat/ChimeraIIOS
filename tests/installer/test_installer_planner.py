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
