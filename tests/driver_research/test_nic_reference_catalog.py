import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def walk_strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, list):
        for item in value:
            yield from walk_strings(item)
    elif isinstance(value, dict):
        for item in value.values():
            yield from walk_strings(item)


def test_nic_reference_catalog_is_pinned_to_linux_v7_2_2():
    path = ROOT / "drivers/catalog/nic-reference-catalog.json"
    catalog = json.loads(path.read_text(encoding="utf-8"))
    assert catalog["reference_kernel"] == "Linux v7.2.2"
    assert catalog["reference_source_root"] == "https://elixir.bootlin.com/linux/v7.2.2/source"
    sources = list(walk_strings(catalog))
    linux_driver_sources = [value for value in sources if "elixir.bootlin.com/linux/v7.2.2/source/" in value]
    assert len(linux_driver_sources) >= 10
    assert not any("github.com/torvalds/linux/tree/master" in value for value in sources)

def test_vmware_vmxnet_profiles_are_reference_only():
    catalog = json.loads((ROOT / "drivers/catalog/nic-reference-catalog.json").read_text())
    profiles = {item["id"]: item for item in catalog["families"]}
    assert profiles["vmware-vmxnet3"]["pci"] == ["15ad:07b0"]
    assert profiles["vmware-vmxnet3"]["linux"] == "vmxnet3"
    assert profiles["vmware-legacy-vmxnet"]["pci"] == ["15ad:0720"]
    assert catalog["status"] == "reference-only-not-ported"
