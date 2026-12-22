#include "chimera/driver.h"
#include "chimera/device.h"
#include "chimera/native_net.h"
#include "chimera/native_stack.h"

/* Real native driver bindings. These callbacks delegate to the freestanding
 * hardware implementations in native_net.cpp/native_stack.cpp and verify
 * that the initialized controller is the exact PCI function being probed. */
static int bind_native_net(const void *raw){
 const auto*d=static_cast<const chimera_device*>(raw);if(!d)return -1;
 if(koronos_native_net_init()!=0)return -2;
 const koronos_net_info*n=koronos_native_net_info();
 if(!n||!n->present||!n->implemented)return -3;
 const uint32_t bus=(d->bdf>>8u)&0xFFu,dev=(d->bdf>>3u)&0x1Fu,fn=d->bdf&7u;
 return n->pci_bus==bus&&n->pci_device==dev&&n->pci_function==fn?0:-4;
}
static int bind_native_virtio_block(const void *raw){
 const auto*d=static_cast<const chimera_device*>(raw);
 if(!d||d->vendor_id!=0x1AF4u||d->device_id!=0x1001u)return -1;
 if(koronos_native_block_init()!=0)return -2;
 return koronos_native_stack_block_sectors()>0u?0:-3;
}
static chimera_driver_descriptor e1000_82540{KORONOS_DRIVER_ABI,CHM_BUS_PCI,CHM_DRV_NET,0,0x8086u,0x100Eu,0,"intel-82540em","native-e1000","1",0x02u,0,0,0,"native",bind_native_net};
static chimera_driver_descriptor e1000_82545{KORONOS_DRIVER_ABI,CHM_BUS_PCI,CHM_DRV_NET,0,0x8086u,0x100Fu,0,"intel-82545em","native-e1000","1",0x02u,0,0,0,"native",bind_native_net};
static chimera_driver_descriptor e1000_82574{KORONOS_DRIVER_ABI,CHM_BUS_PCI,CHM_DRV_NET,0,0x8086u,0x10D3u,0,"intel-82574l","native-e1000","1",0x02u,0,0,0,"native",bind_native_net};
static chimera_driver_descriptor virtio_net_legacy{KORONOS_DRIVER_ABI,CHM_BUS_PCI,CHM_DRV_NET,0,0x1AF4u,0x1000u,0,"virtio-net-legacy","native-virtio","1",0x02u,0,0,0,"native",bind_native_net};
static chimera_driver_descriptor virtio_blk_legacy{KORONOS_DRIVER_ABI,CHM_BUS_PCI,CHM_DRV_STORAGE,0,0x1AF4u,0x1001u,0,"virtio-blk-legacy-acceptance","native-virtio","1",0x01u,0,0,0,"acceptance-only",bind_native_virtio_block};

/* Inventory-only class descriptors are retained for devices with no native
 * driver implementation. They have no probe callback and cannot bind. */
static chimera_driver_descriptor pci_storage{KORONOS_DRIVER_ABI,CHM_BUS_PCI,CHM_DRV_STORAGE,0,0xFFFF,0xFFFF,0,"pci-storage-inventory","kernel","1",1,0,0,0,"inventory-only",0};
static chimera_driver_descriptor pci_network{KORONOS_DRIVER_ABI,CHM_BUS_PCI,CHM_DRV_NET,0,0xFFFF,0xFFFF,0,"pci-network-inventory","kernel","1",2,0,0,0,"inventory-only",0};
static chimera_driver_descriptor pci_display{KORONOS_DRIVER_ABI,CHM_BUS_PCI,CHM_DRV_DISPLAY,0,0xFFFF,0xFFFF,0,"pci-display-inventory","kernel","1",3,0,0,0,"inventory-only",0};
static chimera_driver_descriptor pci_platform{KORONOS_DRIVER_ABI,CHM_BUS_PCI,CHM_DRV_PLATFORM,0,0xFFFF,0xFFFF,0,"pci-platform-inventory","acpi/smbios","1",6,0,0,0,"inventory-only",0};
static chimera_driver_descriptor pci_gpu{KORONOS_DRIVER_ABI,CHM_BUS_PCI,CHM_DRV_GPU,0,0xFFFF,0xFFFF,0,"pci-gpu-inventory","kernel","1",3,0,0,0,"inventory-only",0};
extern "C" void chimera_register_pci_generic_drivers(){
 chimera_driver_register(&e1000_82540);chimera_driver_register(&e1000_82545);
 chimera_driver_register(&e1000_82574);chimera_driver_register(&virtio_net_legacy);
 chimera_driver_register(&virtio_blk_legacy);
 chimera_driver_register(&pci_storage);chimera_driver_register(&pci_network);
 chimera_driver_register(&pci_display);chimera_driver_register(&pci_gpu);
 chimera_driver_register(&pci_platform);
}
