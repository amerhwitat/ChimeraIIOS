from pathlib import Path

from hardware.host_scanner import linux_network_inventory


def test_linux_nic_inventory_reports_exact_ids_and_bound_driver_without_mac(tmp_path):
    sys_class_net = tmp_path / "sys/class/net"
    pci_device = tmp_path / "sys/devices/pci0000:00/0000:00:1f.6"
    pci_driver = tmp_path / "sys/bus/pci/drivers/igc"
    module = tmp_path / "sys/module/igc"
    iface = sys_class_net / "enp0s31f6"
    for directory in (pci_device, pci_driver, module, iface):
        directory.mkdir(parents=True, exist_ok=True)

    (pci_device / "vendor").write_text("0x8086\n", encoding="utf-8")
    (pci_device / "device").write_text("0x15f3\n", encoding="utf-8")
    (pci_device / "subsystem_vendor").write_text("0x8086\n", encoding="utf-8")
    (pci_device / "subsystem_device").write_text("0x0000\n", encoding="utf-8")
    (pci_device / "class").write_text("0x020000\n", encoding="utf-8")
    (pci_device / "modalias").write_text("pci:v00008086d000015F3\n", encoding="utf-8")
    (iface / "device").symlink_to(pci_device)
    (pci_device / "driver").symlink_to(pci_driver)
    (pci_driver / "module").symlink_to(module)
    (iface / "operstate").write_text("up\n", encoding="utf-8")
    (iface / "mtu").write_text("1500\n", encoding="utf-8")
    (iface / "ifindex").write_text("2\n", encoding="utf-8")

    pci_devices = tmp_path / "sys/bus/pci/devices"
    pci_devices.mkdir(parents=True, exist_ok=True)
    rows = linux_network_inventory(sys_class_net, pci_devices)
    assert len(rows) == 1
    nic = rows[0]
    assert nic["interface"] == "enp0s31f6"
    assert nic["bus"] == "pci"
    assert nic["pci_address"] == "0000:00:1f.6"
    assert nic["vendor_id"] == "0x8086"
    assert nic["device_id"] == "0x15f3"
    assert nic["bound_driver"] == "igc"
    assert nic["bound_module"] == "igc"
    assert nic["operstate"] == "up"
    assert "address" not in nic
    assert "mac" not in nic

def test_linux_nic_inventory_detects_unbound_vmware_pci_controller(tmp_path):
    sys_class_net = tmp_path / "sys/class/net"
    pci_devices = tmp_path / "sys/bus/pci/devices"
    device = pci_devices / "0000:03:00.0"
    sys_class_net.mkdir(parents=True)
    device.mkdir(parents=True)
    (device / "vendor").write_text("0x15ad\\n", encoding="utf-8")
    (device / "device").write_text("0x07b0\\n", encoding="utf-8")
    (device / "class").write_text("0x020000\\n", encoding="utf-8")
    (device / "modalias").write_text("pci:v000015ADd000007B0\\n", encoding="utf-8")

    rows = linux_network_inventory(sys_class_net, pci_devices)
    assert len(rows) == 1
    nic = rows[0]
    assert nic["interface"] is None
    assert nic["pci_address"] == "0000:03:00.0"
    assert nic["vendor_id"] == "0x15ad"
    assert nic["device_id"] == "0x07b0"
    assert nic["binding_state"] == "unbound"
    assert "address" not in nic
