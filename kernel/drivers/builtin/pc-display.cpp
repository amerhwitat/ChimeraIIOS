#include "chimera/driver.h"
#include "chimera/device.h"
#include "chimera/display.h"

/* QEMU/Bochs standard VGA VBE DISPI mode-setting backend. */
namespace {
static inline void outw_(uint16_t port,uint16_t value){__asm__ volatile("outw %0,%1"::"a"(value),"Nd"(port));}
static inline uint16_t inw_(uint16_t port){uint16_t value;__asm__ volatile("inw %1,%0":"=a"(value):"Nd"(port));return value;}
static uint16_t vbe_read(uint16_t index){outw_(0x01CEu,index);return inw_(0x01CFu);}
static void vbe_write(uint16_t index,uint16_t value){outw_(0x01CEu,index);outw_(0x01CFu,value);}
static int bochs_vbe_probe(const void *raw){
 const auto *d=static_cast<const chimera_device*>(raw);
 if(!d||d->vendor_id!=0x1234u||d->device_id!=0x1111u||d->class_code!=0x03u)return -1;
 const uint32_t bar=chimera_pci_config_read32(d->bdf,0x10u);
 if(bar==0xFFFFFFFFu||(bar&1u)||((bar>>1u)&3u)!=0u)return -2;
 const uint64_t fb=bar&0xFFFFFFF0u;
 if(fb<0x100000u||fb>=0x100000000ull)return -3;
 const uint32_t cmd=chimera_pci_config_read32(d->bdf,0x04u);
 if(cmd==0xFFFFFFFFu||chimera_pci_config_write32(d->bdf,0x04u,(cmd&0xFFFFu)|2u))return -4;
 if(vbe_read(0u)<0xB0C0u)return -5;
 vbe_write(0u,0xB0C5u); if(vbe_read(0u)<0xB0C0u)return -6;
 vbe_write(4u,0u);vbe_write(1u,800u);vbe_write(2u,600u);vbe_write(3u,32u);
 vbe_write(6u,800u);vbe_write(4u,0x0041u);
 if(vbe_read(1u)!=800u||vbe_read(2u)!=600u||vbe_read(3u)!=32u||(vbe_read(4u)&0x41u)!=0x41u)return -7;
 return koronos_display_set_framebuffer(fb,800u,600u,3200u,32u,1u,16u,8u,8u,8u,0u,8u);
}

/* VMware SVGA II register interface. BAR0 is the legacy I/O register pair;
 * SVGA_REG_FB_START identifies the guest physical framebuffer aperture. */
static inline void outl_(uint16_t port,uint32_t value){__asm__ volatile("outl %0,%1"::"a"(value),"Nd"(port));}
static inline uint32_t inl_(uint16_t port){uint32_t value;__asm__ volatile("inl %1,%0":"=a"(value):"Nd"(port));return value;}
static uint32_t svga_read(uint16_t base,uint32_t reg){outl_(base,reg);return inl_(base+1u);}
static void svga_write(uint16_t base,uint32_t reg,uint32_t value){outl_(base,reg);outl_(base+1u,value);}
static int vmware_svga_probe(const void *raw){
 const auto *d=static_cast<const chimera_device*>(raw);
 if(!d||d->vendor_id!=0x15ADu||d->device_id!=0x0405u||d->class_code!=0x03u)return -1;
 const uint32_t io=chimera_pci_config_read32(d->bdf,0x10u);
 if(io==0xFFFFFFFFu||(io&1u)==0u)return -2;
 const uint16_t base=(uint16_t)(io&0xFFFCu);
 if(base<0x100u||base>0xFFFCu)return -3;
 const uint32_t command=chimera_pci_config_read32(d->bdf,0x04u);
 if(command==0xFFFFFFFFu||chimera_pci_config_write32(d->bdf,0x04u,(command&0xFFFFu)|0x0005u))return -4;
 svga_write(base,0u,0x90000002u);
 if(svga_read(base,0u)!=0x90000002u)return -5;
 svga_write(base,23u,1u); /* SVGA_GUEST_OS_OTHER */
 svga_write(base,1u,0u);
 svga_write(base,2u,800u);svga_write(base,3u,600u);svga_write(base,7u,32u);
 svga_write(base,1u,1u);
 svga_write(base,20u,1u);
 if(svga_read(base,2u)!=800u||svga_read(base,3u)!=600u||svga_read(base,7u)!=32u)return -6;
 const uint32_t fb_start=svga_read(base,13u),fb_offset=svga_read(base,14u);
 const uint32_t fb_size=svga_read(base,16u);
 const uint64_t fb=static_cast<uint64_t>(fb_start)+fb_offset;
 if(fb<0x100000u||fb>=0x100000000ull||fb_size<3200u*600u||fb+3200u*600u>0x100000000ull)return -7;
 return koronos_display_set_framebuffer(fb,800u,600u,3200u,32u,1u,16u,8u,8u,8u,0u,8u);
}
static chimera_driver_descriptor bochs_vbe{KORONOS_DRIVER_ABI,CHM_BUS_PCI,CHM_DRV_DISPLAY,0,0x1234u,0x1111u,0,"bochs-vbe-dispi","bochs-vbe","1",0x03u,0,0,0,"native",bochs_vbe_probe};
static chimera_driver_descriptor vmware_svga{KORONOS_DRIVER_ABI,CHM_BUS_PCI,CHM_DRV_DISPLAY,0,0x15ADu,0x0405u,0,"vmware-svga-ii","vmware-svga","2",0x03u,0,0,0,"native",vmware_svga_probe};
}
extern "C" void chimera_register_display_drivers(void){chimera_driver_register(&bochs_vbe);chimera_driver_register(&vmware_svga);}
