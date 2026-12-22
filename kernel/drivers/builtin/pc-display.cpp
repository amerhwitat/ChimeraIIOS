#include "chimera/driver.h"
#include "chimera/device.h"
#include "chimera/display.h"

/* QEMU/Bochs standard VGA VBE DISPI mode-setting backend.
 * This is a real PCI BAR + VBE mode-set path, not a firmware-framebuffer
 * probe. It intentionally supports only the Bochs-compatible 32-bit LFB. */
namespace {
static inline void outw_(uint16_t port,uint16_t value){
    __asm__ volatile("outw %0,%1"::"a"(value),"Nd"(port));
}
static inline uint16_t inw_(uint16_t port){
    uint16_t value;__asm__ volatile("inw %1,%0":"=a"(value):"Nd"(port));return value;
}
static uint16_t vbe_read(uint16_t index){
    outw_(0x01CEu,index);return inw_(0x01CFu);
}
static void vbe_write(uint16_t index,uint16_t value){
    outw_(0x01CEu,index);outw_(0x01CFu,value);
}
static int bochs_vbe_probe(const void *raw){
    const auto *device=static_cast<const chimera_device*>(raw);
    if(!device||device->vendor_id!=0x1234u||device->device_id!=0x1111u||
       device->class_code!=0x03u)return -1;
    const uint32_t bar0=chimera_pci_config_read32(device->bdf,0x10u);
    if(bar0==0xFFFFFFFFu||(bar0&1u)||((bar0>>1u)&3u)!=0u)return -2;
    const uint64_t framebuffer=static_cast<uint64_t>(bar0&0xFFFFFFF0u);
    if(framebuffer<0x100000u||framebuffer>=0x100000000ull)return -3;
    const uint32_t command=chimera_pci_config_read32(device->bdf,0x04u);
    if(command==0xFFFFFFFFu)return -4;
    if(chimera_pci_config_write32(device->bdf,0x04u,(command&0x0000FFFFu)|0x0002u)!=0)return -5;

    uint16_t id=vbe_read(0u);
    if(id<0xB0C0u)return -6;
    vbe_write(0u,0xB0C5u);
    if(vbe_read(0u)<0xB0C0u)return -7;

    /* Disable, program a conservative SVGA mode, then enable linear frame
       buffer output. The mode is deliberately fixed for deterministic boot. */
    vbe_write(4u,0u);
    vbe_write(1u,800u);
    vbe_write(2u,600u);
    vbe_write(3u,32u);
    vbe_write(6u,800u);
    vbe_write(7u,600u);
    vbe_write(8u,0u);
    vbe_write(9u,0u);
    vbe_write(4u,0x0041u);
    if(vbe_read(1u)!=800u||vbe_read(2u)!=600u||vbe_read(3u)!=32u||
       (vbe_read(4u)&0x0041u)!=0x0041u)return -8;

    return koronos_display_set_framebuffer(framebuffer,800u,600u,3200u,32u,1u,
                                            16u,8u,8u,8u,0u,8u);
}
static chimera_driver_descriptor bochs_vbe{
    KORONOS_DRIVER_ABI,CHM_BUS_PCI,CHM_DRV_DISPLAY,0,
    0x1234u,0x1111u,0,"bochs-vbe-dispi","bochs-vbe","1",
    0x03u,0x00u,0x00u,0,"native",bochs_vbe_probe
};
}
extern "C" void chimera_register_display_drivers(void){
    chimera_driver_register(&bochs_vbe);
}
