# ChimeraIIOS: VMware and QEMU NIC, display and storage driver coverage

## Runtime boundary

Only Koronos-native drivers can be bound. Linux .ko modules, Xorg DDX and Linux DRM modules cannot be loaded into this kernel.

Existing VirtIO descriptors are inventory-only and lack probe callbacks. The VMware helper configures a VMXNET3 virtual NIC but does not implement its guest driver.

## Device matrix

| Class | Device | Guest driver | PCI ID | Hypervisor | Status |
|---|---|---|---|---|---|
| nic | VMware VMXNET3 | vmxnet3 | 15ad:07b0 | VMware | inventory_only |
| nic | Intel 82545EM | e1000 | 8086:100f | QEMU/VMware | not_implemented |
| nic | Intel 82574L | e1000e | 8086:10d3 | QEMU/VMware | not_implemented |
| nic | VirtIO network modern | virtio_net | 1af4:1041 | QEMU | inventory_only |
| nic | VirtIO network legacy | virtio_net | 1af4:1000 | QEMU | inventory_only |
| display | VMware SVGA II | vmwgfx | 15ad:0405 | VMware | not_implemented |
| display | VirtIO GPU | virtio_gpu | 1af4:1050 | QEMU | not_implemented |
| display | QXL | qxl | 1b36:0100 | QEMU | not_implemented |
| display | Standard VGA | bochs_drm | 1234:1111 | QEMU | firmware_framebuffer_fallback_only |
| storage | VMware PVSCSI | vmw_pvscsi | 15ad:07c0 | VMware | not_implemented |
| storage | VirtIO block modern | virtio_blk | 1af4:1042 | QEMU | inventory_only |
| storage | VirtIO block legacy | virtio_blk | 1af4:1001 | QEMU | inventory_only |
| storage | VirtIO SCSI | virtio_scsi | 1af4:1048 | QEMU | not_implemented |
| storage | QEMU NVMe | nvme | 1b36:0010 | QEMU | not_implemented |
| storage | Intel AHCI | ahci | 8086:2922 | QEMU/VMware | not_implemented |
| storage | LSI Logic SCSI | mptspi | 1000:0030 | VMware | not_implemented |

## QEMU test profiles

- NIC: e1000, e1000e, virtio-net-pci.
- Display: std VGA, virtio-vga/virtio-gpu-pci, QXL.
- Storage: virtio-blk-pci, virtio-scsi-pci, NVMe, AHCI, LSI.
- Use disposable qcow2 disks and isolated user-mode networking in CI.

## VMware test profiles

- NIC: vmxnet3, e1000e, e1000.
- Display: VMware SVGA II/vmwgfx with firmware framebuffer fallback.
- Storage: PVSCSI and LSI Logic SCSI; include SATA/AHCI only when configured.

## Required acceptance evidence

1. Boot each model and record exact PCI IDs, bound module/driver, kernel/build and hypervisor version.
2. NIC: DHCP, ARP, DNS, TX/RX, reset and link transitions.
3. Display: Live/Installer/Recovery console, mode changes, resize and driver/module identity.
4. Storage: enumerate a disposable disk, read/write, flush, reboot persistence and rollback. Never silently format or repartition user disks.
5. Attach logs, VM configuration and ISO SHA256. Package presence, source descriptors and VM configuration are not runtime acceptance.

## Safety and compatibility

- Never load Linux modules into freestanding Koronos.
- Validate PCI BARs, DMA width, queue sizes, interrupts and reset behavior before enabling bus mastering.
- Keep legacy and modern VirtIO PCI transports separate.
- Device recognition is not packet I/O; firmware framebuffer is not accelerated VMware SVGA.
- Failed optional drivers must fall back safely. Do not bind descriptors without real probe/remove callbacks.
