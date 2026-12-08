#include "chimera/device.h"
#include <stddef.h>
static chimera_device_inventory g_inv;
#if defined(__x86_64__) || defined(__i386__)
static inline void outl(uint16_t p,uint32_t v){__asm__ volatile("outl %0,%1"::"a"(v),"Nd"(p));}
static inline uint32_t inl(uint16_t p){uint32_t v;__asm__ volatile("inl %1,%0":"=a"(v):"Nd"(p));return v;}
static uint32_t pci_read(uint8_t bus,uint8_t dev,uint8_t fn,uint8_t off){
 uint32_t a=0x80000000u|((uint32_t)bus<<16)|((uint32_t)dev<<11)|((uint32_t)fn<<8)|(off&0xfcu); outl(0xCF8,a); return inl(0xCFC);
}
#endif
static chimera_device_class classify(uint8_t base,uint8_t sub){if(base==1)return CHM_DEV_STORAGE;if(base==2)return CHM_DEV_NETWORK;if(base==3)return sub==0x00?CHM_DEV_DISPLAY:CHM_DEV_GPU;if(base==6)return CHM_DEV_MOTHERBOARD; if(base==0x0C&&sub==3)return CHM_DEV_USB;return CHM_DEV_OTHER;}
extern "C" int chimera_hardware_device_class(uint8_t base,uint8_t sub){return (int)classify(base,sub);}
extern "C" int chimera_hardware_enumerate_devices(chimera_device_inventory *out){
 if(!out)return -1;
 for(size_t i=0;i<sizeof(*out);++i)((uint8_t*)out)[i]=0;
#if defined(__x86_64__) || defined(__i386__)
 for(uint32_t bus=0;bus<256&&out->count<CHIMERA_DEVICE_MAX;++bus) for(uint32_t dev=0;dev<32&&out->count<CHIMERA_DEVICE_MAX;++dev) for(uint32_t fn=0;fn<8&&out->count<CHIMERA_DEVICE_MAX;++fn){
   uint32_t id=pci_read(bus,dev,fn,0); if(id==0xffffffffu||id==0u) continue;
   uint32_t classreg=pci_read(bus,dev,fn,8); uint32_t hdr=pci_read(bus,dev,fn,0x0c);
   chimera_device &d=out->devices[out->count++]; d.bus=1;d.bdf=(bus<<8)|(dev<<3)|fn;d.vendor_id=(uint16_t)(id&0xffff);d.device_id=(uint16_t)(id>>16);
   d.revision=classreg&0xff; d.prog_if=(classreg>>8)&0xff; d.subclass=(classreg>>16)&0xff; d.class_code=(classreg>>24)&0xff; d.flags=hdr;
   d.device_class=classify((uint8_t)d.class_code,(uint8_t)d.subclass);
   d.name[0]='P';d.name[1]='C';d.name[2]='I';d.name[3]=0;
 }
#else
 out->count=0;
#endif
 g_inv=*out; return (int)out->count;
}
extern "C" const chimera_device_inventory *chimera_hardware_inventory(void){return &g_inv;}

/* NIC identity is deliberately separate from driver binding. Recognizing a
 * VMware/QEMU PCI ID proves hardware presence only; no packet I/O is claimed
 * until a descriptor-ring driver has completed probe and activation. */
extern "C" int chimera_nic_identify(const chimera_device *device, chimera_nic_identity *out) {
    if (!device || !out) return -1;
    out->vendor_id = device->vendor_id;
    out->device_id = device->device_id;
    out->family = CHM_NIC_UNKNOWN;
    out->driver_state = CHM_NIC_DRIVER_UNSUPPORTED;
    out->name = "unrecognized PCI network device";
    if (device->class_code != 0x02u && device->device_class != CHM_DEV_NETWORK) return 0;

    if (device->vendor_id == 0x15ADu && device->device_id == 0x07B0u) {
        out->family = CHM_NIC_VMWARE_VMXNET3;
        out->driver_state = CHM_NIC_DRIVER_INVENTORY_ONLY;
        out->name = "VMware VMXNET3";
    } else if (device->vendor_id == 0x8086u && device->device_id == 0x100Fu) {
        out->family = CHM_NIC_VMWARE_E1000;
        out->driver_state = CHM_NIC_DRIVER_INVENTORY_ONLY;
        out->name = "Intel 82545EM / VMware E1000";
    } else if (device->vendor_id == 0x8086u && device->device_id == 0x100Eu) {
        out->family = CHM_NIC_VMWARE_E1000;
        out->driver_state = CHM_NIC_DRIVER_INVENTORY_ONLY;
        out->name = "Intel 82540EM / VMware E1000";
    } else if (device->vendor_id == 0x8086u && device->device_id == 0x10D3u) {
        out->family = CHM_NIC_VMWARE_E1000E;
        out->driver_state = CHM_NIC_DRIVER_INVENTORY_ONLY;
        out->name = "Intel 82574L / E1000E";
    } else if (device->vendor_id == 0x1022u && device->device_id == 0x2000u) {
        out->family = CHM_NIC_VMWARE_PCNET;
        out->driver_state = CHM_NIC_DRIVER_INVENTORY_ONLY;
        out->name = "AMD PCnet / VMware legacy NIC";
    } else if (device->vendor_id == 0x1AF4u &&
               (device->device_id == 0x1000u || device->device_id == 0x1041u)) {
        out->family = CHM_NIC_VIRTIO_NET;
        out->driver_state = CHM_NIC_DRIVER_INVENTORY_ONLY;
        out->name = "VirtIO network adapter";
    } else if (device->class_code == 0x02u || device->device_class == CHM_DEV_NETWORK) {
        out->family = CHM_NIC_GENERIC_PCI_ETHERNET;
        out->driver_state = CHM_NIC_DRIVER_UNSUPPORTED;
        out->name = "unbound PCI Ethernet adapter";
    }
    return 1;
}

extern "C" int chimera_hardware_enumerate_nics(chimera_nic_inventory *out) {
    if (!out) return -1;
    for (size_t i = 0; i < sizeof(*out); ++i) ((uint8_t*)out)[i] = 0;
    chimera_device_inventory devices{};
    const int count = chimera_hardware_enumerate_devices(&devices);
    if (count < 0) return count;
    for (uint32_t i = 0; i < devices.count && out->count < CHIMERA_DEVICE_MAX; ++i) {
        chimera_nic_identity nic{};
        const int recognized = chimera_nic_identify(&devices.devices[i], &nic);
        if (recognized < 0) return recognized;
        if (recognized == 1 && nic.family != CHM_NIC_UNKNOWN)
            out->devices[out->count++] = nic;
    }
    return (int)out->count;
}
