#include "chimera/driver.h"

/* Virtio PCI devices are enumerated on the PCI transport. The descriptor bus
 * therefore remains CHM_BUS_PCI; virtio is the device protocol. These records
 * are intentionally inventory-only until a real virtqueue network/block
 * probe callback is implemented. The registry refuses to bind descriptors
 * without callbacks. */
static const chimera_driver_descriptor virtio_net_legacy{
    KORONOS_DRIVER_ABI, CHM_BUS_PCI, CHM_DRV_NET, 0,
    0x1AF4, 0x1000, 0, "virtio-net-legacy", "virtio", "1",
    0, 0, 0, 0, "upstream-reference-only", 0
};
static const chimera_driver_descriptor virtio_net_modern{
    KORONOS_DRIVER_ABI, CHM_BUS_PCI, CHM_DRV_NET, 0,
    0x1AF4, 0x1041, 0, "virtio-net-modern", "virtio", "1",
    0, 0, 0, 0, "upstream-reference-only", 0
};
static const chimera_driver_descriptor virtio_blk_legacy{
    KORONOS_DRIVER_ABI, CHM_BUS_PCI, CHM_DRV_STORAGE, 0,
    0x1AF4, 0x1001, 0, "virtio-blk-legacy", "virtio", "1",
    0, 0, 0, 0, "upstream-reference-only", 0
};
static const chimera_driver_descriptor virtio_blk_modern{
    KORONOS_DRIVER_ABI, CHM_BUS_PCI, CHM_DRV_STORAGE, 0,
    0x1AF4, 0x1042, 0, "virtio-blk-modern", "virtio", "1",
    0, 0, 0, 0, "upstream-reference-only", 0
};

extern "C" void chimera_register_virtio_drivers() {
    chimera_driver_register(&virtio_net_legacy);
    chimera_driver_register(&virtio_net_modern);
    chimera_driver_register(&virtio_blk_legacy);
    chimera_driver_register(&virtio_blk_modern);
}
