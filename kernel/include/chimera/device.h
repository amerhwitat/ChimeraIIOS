#pragma once
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
#define CHIMERA_DEVICE_MAX 256u
typedef enum chimera_device_class : uint32_t { CHM_DEV_UNKNOWN=0, CHM_DEV_STORAGE=1, CHM_DEV_NETWORK=2, CHM_DEV_MOTHERBOARD=3, CHM_DEV_DISPLAY=4, CHM_DEV_GPU=5, CHM_DEV_USB=6, CHM_DEV_OTHER=7 } chimera_device_class;
typedef struct chimera_device {
 uint32_t bus, domain, bdf, class_code, subclass, prog_if, revision;
 uint16_t vendor_id, device_id, subsystem_vendor, subsystem_device;
 uint32_t flags;
 chimera_device_class device_class;
 char name[64];
} chimera_device;
typedef struct chimera_device_inventory { uint32_t count; chimera_device devices[CHIMERA_DEVICE_MAX]; } chimera_device_inventory;

typedef enum chimera_nic_family : uint32_t {
 CHM_NIC_UNKNOWN=0, CHM_NIC_VMWARE_VMXNET3=1, CHM_NIC_VMWARE_E1000=2,
 CHM_NIC_VMWARE_E1000E=3, CHM_NIC_VMWARE_PCNET=4,
 CHM_NIC_VIRTIO_NET=5, CHM_NIC_GENERIC_PCI_ETHERNET=6
} chimera_nic_family;
typedef enum chimera_nic_driver_state : uint32_t {
 CHM_NIC_DRIVER_UNSUPPORTED=0, CHM_NIC_DRIVER_INVENTORY_ONLY=1,
 CHM_NIC_DRIVER_BOUND=2, CHM_NIC_DRIVER_ACTIVE=3
} chimera_nic_driver_state;
typedef struct chimera_nic_identity {
 uint16_t vendor_id, device_id;
 chimera_nic_family family;
 chimera_nic_driver_state driver_state;
 const char *name;
} chimera_nic_identity;
typedef struct chimera_nic_inventory {
 uint32_t count;
 chimera_nic_identity devices[CHIMERA_DEVICE_MAX];
} chimera_nic_inventory;
int chimera_nic_identify(const chimera_device *device, chimera_nic_identity *out);
int chimera_hardware_enumerate_nics(chimera_nic_inventory *out);
int chimera_hardware_enumerate_devices(chimera_device_inventory *out);
const chimera_device_inventory *chimera_hardware_inventory(void);
int chimera_hardware_device_class(uint8_t base_class, uint8_t subclass);
#ifdef __cplusplus
}
#endif
