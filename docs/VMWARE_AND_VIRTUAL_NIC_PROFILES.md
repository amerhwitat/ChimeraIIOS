# VMware and virtual NIC hardware profiles

This repository uses PCI-ID-based profiles so the OS can distinguish a VMware
paravirtual NIC from Intel-compatible emulated adapters and VirtIO devices.

| Virtual device | PCI vendor:device | Linux reference | Profile |
|---|---|---|---|
| VMware VMXNET3 | 15ad:07b0 | vmxnet3 | Preferred VMware profile |
| VMware legacy VMXNET | 15ad:0720 | vmxnet | Legacy VMware profile; verify guest/device generation |
| VMware E1000 emulation | 8086:100f | e1000 | Compatibility profile |
| VMware E1000E emulation | 8086:10d3 | e1000e | Compatibility profile |
| VirtIO-net legacy | 1af4:1000 | virtio_net | QEMU/KVM legacy profile |
| VirtIO-net modern | 1af4:1041 | virtio_net | QEMU/KVM modern profile |
| AMD PCnet emulation | 1022:2000 | pcnet32 | Legacy virtual hardware profile |

## Selection policy

1. Read PCI vendor/device/subsystem IDs and active driver from the OS device
   inventory.
2. Prefer an exact device profile over a vendor-family guess.
3. Treat the Linux driver name as a reference implementation, not a portable
   binary or ABI.
4. Verify VMware VMXNET3 descriptor rings, DMA mapping, interrupt/MSI-X setup,
   reset, link state and packet TX/RX against the Koronos HAL before marking it
   supported.
5. Retain the previous known-good driver and boot profile. Require explicit
   user approval for activation and offer rollback after failed health checks.

The inventory utility is read-only. It does not download drivers, bind kernel
modules, change virtual-machine settings or claim that a physical/virtual NIC
has passed packet tests. VMware device IDs and emulation modes should be
confirmed against the actual hypervisor configuration and PCI enumeration.
