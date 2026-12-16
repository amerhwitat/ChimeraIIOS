"""Contract tests for the boot-target-aware NIC definition and detection tool.

Every fixture is a synthetic sysfs tree written to a temporary directory. The
probe parses the same files the real kernel exposes, so these tests exercise
the actual detection code rather than a mock.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOOL = ROOT / "tools" / "network" / "nic_probe.py"
CONFIG = ROOT / "config" / "network" / "nic-boot-targets.json"

sys.path.insert(0, str(TOOL.parent))
import nic_probe as probe  # noqa: E402


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text + "\n", encoding="utf-8")


def add_dmi(root: Path, vendor: str = "", product: str = "", board: str = "", bios: str = "") -> None:
    dmi = root / "class" / "dmi" / "id"
    values = {
        "sys_vendor": vendor,
        "product_name": product,
        "board_vendor": board,
        "bios_vendor": bios,
    }
    for name, value in values.items():
        if value:
            _write(dmi / name, value)


def add_nic(
    root: Path,
    name: str,
    *,
    driver: str = "vmxnet3",
    vendor: str = "15ad",
    device: str = "07b0",
    bus: str = "pci",
    physical: bool = True,
    wireless: bool = False,
    operstate: str = "up",
    iface_type: int = 1,
    mac: str = "52:54:00:11:22:33",
) -> None:
    iface = root / "class" / "net" / name
    _write(iface / "address", mac)
    _write(iface / "operstate", operstate)
    _write(iface / "type", str(iface_type))
    _write(iface / "mtu", "1500")
    _write(iface / "speed", "10000")
    _write(iface / "carrier", "1" if operstate == "up" else "0")
    if wireless:
        (iface / "wireless").mkdir(parents=True, exist_ok=True)
    if not physical:
        return
    dev = iface / "device"
    dev.mkdir(parents=True, exist_ok=True)
    _write(dev / "subsystem", bus)
    if bus == "pci":
        _write(dev / "vendor", "0x" + vendor)
        _write(dev / "device", "0x" + device)
        _write(
            dev / "uevent",
            f"DRIVER={driver}\nPCI_ID={vendor.upper()}:{device.upper()}\n"
            f"PCI_SUBSYS_ID={vendor.upper()}:0000\nPCI_CLASS=20000\n",
        )
    elif bus == "vmbus":
        _write(dev / "uevent", f"DRIVER={driver}\nMODALIAS=vmbus:635161f83edfc546913ff2d2f965ed0e\n")
    else:
        _write(dev / "uevent", f"DRIVER={driver}\nMODALIAS={bus}:fixture\n")


def detect(tmp_path: Path, target: str, *, offline: bool = False, require_nic: bool = False):
    return probe.build_definition(
        target,
        config_path=CONFIG,
        base=tmp_path / "class" / "net",
        dmi_base=tmp_path / "class" / "dmi" / "id",
        offline=offline,
        require_nic=require_nic,
        host="nic-probe-fixture",
    )


def test_configuration_defines_every_boot_target():
    config = probe.load_config(CONFIG)
    assert config["schema"] == probe.CONFIG_SCHEMA
    assert sorted(config["targets"]) == sorted(probe.TARGETS)
    assert config["targets"]["recovery"]["writes_allowed"] is False
    assert config["targets"]["installer"]["requires_nic"] is True
    assert config["targets"]["installed"]["persist_config"] is True
    assert config["targets"]["live"]["persist_config"] is False


def test_vmware_vmxnet3_is_detected(tmp_path):
    add_dmi(tmp_path, vendor="VMware, Inc.", product="VMware Virtual Platform")
    add_nic(tmp_path, "ens192", driver="vmxnet3", vendor="15ad", device="07b0")

    definition = detect(tmp_path, "installer")

    assert definition["platform"]["hypervisor"] == "vmware"
    assert definition["vmware"]["host"] is True
    assert definition["vmware"]["adapters"] == ["vmxnet3"]
    assert definition["vmware"]["recommended"] == "vmxnet3"
    assert definition["status"] == "ready"
    nic = definition["nics"][0]
    assert nic["driver"] == "vmxnet3"
    assert nic["pci"]["id"] == "15ad:07b0"
    assert nic["virtual"] is True
    assert nic["install_usable"] is True
    assert nic["class"] == "vmware"


def test_vmware_e1000e_fallback_is_detected(tmp_path):
    add_dmi(tmp_path, vendor="VMware, Inc.", product="VMware Virtual Platform")
    add_nic(tmp_path, "ens160", driver="e1000e", vendor="8086", device="10d3")

    definition = detect(tmp_path, "installer")

    assert definition["platform"]["hypervisor"] == "vmware"
    assert definition["vmware"]["adapters"] == ["e1000e"]
    assert definition["vmware"]["recommended"] == "vmxnet3"
    assert definition["status"] == "degraded"
    assert definition["errors"] == []
    assert definition["nics"][0]["virtual"] is True
    assert any("vmware_no_vmxnet3" in warning for warning in definition["warnings"])


def test_vmware_is_inferred_from_pci_when_dmi_is_unavailable(tmp_path):
    add_nic(tmp_path, "ens192", driver="vmxnet3", vendor="15ad", device="07b0")

    definition = detect(tmp_path, "live")

    assert definition["platform"]["dmi_source"] == "unavailable"
    assert definition["platform"]["hypervisor"] == "vmware"
    assert definition["platform"]["inferred_from"] == "pci"


def test_qemu_virtio_net_is_detected(tmp_path):
    add_dmi(tmp_path, vendor="QEMU", product="Standard PC (Q35 + ICH9, 2009)")
    add_nic(tmp_path, "enp0s3", driver="virtio_net", vendor="1af4", device="1000")

    definition = detect(tmp_path, "live")

    assert definition["platform"]["hypervisor"] == "qemu"
    assert definition["vmware"]["host"] is False
    nic = definition["nics"][0]
    assert nic["driver"] == "virtio_net"
    assert nic["adapter"] == "virtio-net"
    assert nic["virtual"] is True
    assert nic["install_usable"] is True


def test_hyperv_vmbus_nic_is_detected(tmp_path):
    add_dmi(tmp_path, vendor="Microsoft Corporation", product="Virtual Machine")
    add_nic(tmp_path, "eth0", driver="hv_netvsc", bus="vmbus")

    definition = detect(tmp_path, "installed")

    assert definition["platform"]["hypervisor"] == "hyperv"
    nic = definition["nics"][0]
    assert nic["bus"] == "vmbus"
    assert nic["driver"] == "hv_netvsc"
    assert nic["virtual"] is True
    assert nic["install_usable"] is True


def test_bare_metal_intel_nic_is_not_marked_virtual(tmp_path):
    add_nic(tmp_path, "enp3s0", driver="e1000e", vendor="8086", device="10d3")

    definition = detect(tmp_path, "live")

    assert definition["platform"]["hypervisor"] == "bare_metal"
    nic = definition["nics"][0]
    assert nic["virtual"] is False
    assert nic["class"] == "physical"
    assert nic["install_usable"] is True
    assert nic["vmware_adapter"] is None


def test_wireless_interface_is_classified(tmp_path):
    add_nic(tmp_path, "wlp2s0", driver="iwlwifi", vendor="8086", device="2723", wireless=True)

    definition = detect(tmp_path, "live")

    assert definition["nics"][0]["wireless"] is True
    assert definition["nics"][0]["class"] == "wireless"


def test_installer_blocks_without_nic_unless_offline(tmp_path):
    add_nic(tmp_path, "lo", driver="unknown", physical=False, operstate="unknown", iface_type=772, mac="00:00:00:00:00:00")

    blocked = detect(tmp_path, "installer")
    assert blocked["status"] == "blocked"
    assert any("nic_missing" in error for error in blocked["errors"])

    offline = detect(tmp_path, "installer", offline=True)
    assert offline["status"] == "degraded"
    assert offline["errors"] == []
    assert any("offline_mode" in warning for warning in offline["warnings"])


def test_live_and_recovery_continue_degraded_without_nic(tmp_path):
    add_nic(tmp_path, "lo", physical=False, operstate="unknown", iface_type=772, mac="00:00:00:00:00:00")

    live = detect(tmp_path, "live")
    recovery = detect(tmp_path, "recovery")
    installed = detect(tmp_path, "installed")

    for definition in (live, recovery, installed):
        assert definition["status"] == "degraded"
        assert definition["errors"] == []
        assert any("nic_missing" in warning for warning in definition["warnings"])


def test_recovery_is_read_only_and_never_requests_dhcp(tmp_path):
    add_nic(tmp_path, "ens192", driver="vmxnet3")

    definition = detect(tmp_path, "recovery")

    assert definition["policy"]["auto_dhcp"] is False
    assert definition["policy"]["writes_allowed"] is False
    assert definition["policy"]["persist_config"] is False
    assert any("read-only" in item for item in definition["recommendations"])


def test_live_does_not_persist_and_installed_does(tmp_path):
    add_nic(tmp_path, "ens192", driver="vmxnet3")

    live = detect(tmp_path, "live")
    installed = detect(tmp_path, "installed")

    assert live["policy"]["persist_config"] is False
    assert live["policy"]["writes_allowed"] is False
    assert installed["policy"]["persist_config"] is True
    assert installed["policy"]["writes_allowed"] is True
    assert any("systemd-networkd" in item for item in installed["recommendations"])


def test_definition_never_claims_native_kernel_nic(tmp_path):
    add_nic(tmp_path, "ens192", driver="vmxnet3")

    definition = detect(tmp_path, "live")

    assert definition["native_kernel_nic"]["implemented"] is False
    assert definition["evidence"]["native_kernel_nic_implemented"] is False


def test_require_nic_flag_overrides_target_policy(tmp_path):
    add_nic(tmp_path, "lo", physical=False, operstate="unknown", iface_type=772, mac="00:00:00:00:00:00")

    definition = detect(tmp_path, "live", require_nic=True)

    assert definition["status"] == "blocked"
    assert any("nic_missing" in error for error in definition["errors"])


def test_probe_reads_the_real_host_sysfs():
    definition = probe.build_definition("live", config_path=CONFIG, host="real-host")

    assert definition["schema"] == probe.SCHEMA
    assert definition["target"] == "live"
    assert isinstance(definition["nics"], list)
    for nic in definition["nics"]:
        for key in ("name", "driver", "bus", "operstate", "install_usable", "virtual"):
            assert key in nic
    assert definition["native_kernel_nic"]["implemented"] is False


def test_probe_source_has_no_privileged_or_network_execution():
    source = TOOL.read_text(encoding="utf-8")
    for forbidden in ("import subprocess", "os.system(", "os.popen(", "subprocess.run(", "subprocess.Popen("):
        assert forbidden not in source
    # The probe must not mutate the system it inspects.
    for forbidden in ("write_bytes", "unlink(", "chmod(", "os.remove(", "shutil.rmtree"):
        assert forbidden not in source


def test_cli_exit_codes_and_artifact(tmp_path):
    empty = tmp_path / "empty-sys"
    (empty / "class" / "net").mkdir(parents=True)
    out = tmp_path / "definition.json"
    base_args = [
        sys.executable,
        str(TOOL),
        "probe",
        "--target",
        "installer",
        "--base",
        str(empty / "class" / "net"),
        "--dmi",
        str(empty / "class" / "dmi" / "id"),
        "--config",
        str(CONFIG),
        "--out",
        str(out),
        "--quiet",
    ]

    blocked = subprocess.run(base_args, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    assert blocked.returncode == 3, blocked.stdout
    record = json.loads(out.read_text(encoding="utf-8"))
    assert record["status"] == "blocked"

    offline = subprocess.run(base_args + ["--offline"], text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    assert offline.returncode == 0, offline.stdout
    assert json.loads(out.read_text(encoding="utf-8"))["offline"] is True


def test_validate_config_cli():
    result = subprocess.run(
        [sys.executable, str(TOOL), "validate-config", "--config", str(CONFIG)],
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    assert result.returncode == 0, result.stdout
    record = json.loads(result.stdout)
    assert record["valid"] is True
    assert sorted(record["targets"]) == sorted(probe.TARGETS)
