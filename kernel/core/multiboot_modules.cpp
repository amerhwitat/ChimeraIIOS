#include "chimera/multiboot_modules.h"
namespace {
constexpr uint32_t MAX_MODULES=64;
chimera_boot_module modules[MAX_MODULES];
uint32_t module_count=0;
chimera_mb2_framebuffer framebuffer{};
static uint32_t read32(const uint8_t *p) {
 return (uint32_t)p[0] | ((uint32_t)p[1]<<8) | ((uint32_t)p[2]<<16) | ((uint32_t)p[3]<<24);
}
static uint64_t read64(const uint8_t *p) {
 return (uint64_t)read32(p) | ((uint64_t)read32(p+4)<<32);
}
static void copy_cmd(char* dst,const char* src){
 uint32_t i=0;
 if(!src){dst[0]=0;return;}
 for(;i<127&&src[i];++i) dst[i]=src[i];
 dst[i]=0;
}
static bool has(const char* s,const char* needle){
 if(!s||!needle)return false;
 for(uint32_t i=0;s[i];++i){
  uint32_t j=0;
  while(needle[j]&&s[i+j]==needle[j])++j;
  if(!needle[j])return true;
 }
 return false;
}
static uint32_t classify(const char* s){
 if(has(s,"chimera-user-init-elf")||has(s,"user-init.elf")||has(s,"chimera-init.elf"))return CHIMERA_MODULE_USER_INIT_ELF;
 if(has(s,"chimera-live-initramfs")||has(s,"live-initramfs")||has(s,"live-initramfs.img"))return CHIMERA_MODULE_LIVE_INITRAMFS;
 if(has(s,"chimera-recovery-initramfs")||has(s,"recovery-initramfs.img"))return CHIMERA_MODULE_RECOVERY_INITRAMFS;
 if(has(s,"chimera-recovery-manifest")||has(s,"recovery-manifest.json"))return CHIMERA_MODULE_RECOVERY_MANIFEST;
 if(has(s,"chimera-live-manifest")||has(s,"live-manifest.json"))return CHIMERA_MODULE_LIVE_MANIFEST;
 if(has(s,"chimera-installation-image")||has(s,"installation.img")||has(s,"install-image"))return CHIMERA_MODULE_INSTALL_IMAGE;
 if(has(s,"chimera-installation-manifest")||has(s,"installation-manifest.json")||has(s,"install-manifest"))return CHIMERA_MODULE_INSTALL_MANIFEST;
 if(has(s,"chimera-installer-contract")||has(s,"installer-contract.json")||has(s,"install-contract"))return CHIMERA_MODULE_INSTALL_CONTRACT;
 if(has(s,"chimera-install-phases")||has(s,"install-phases.json"))return CHIMERA_MODULE_INSTALL_PHASES;
 if(has(s,"chimera-installer-profiles")||has(s,"installer-profiles.json"))return CHIMERA_MODULE_INSTALL_PROFILES;
 if(has(s,"ai-knowledge-db")||has(s,"knowledge-db.json")||has(s,"knowledge_db.json"))return CHIMERA_MODULE_AI_KNOWLEDGE_DB;
 if(has(s,"octavian-desktop-sessions")||has(s,"desktop-sessions.json"))return CHIMERA_MODULE_DESKTOP_SESSIONS;
 return CHIMERA_MODULE_OTHER;
}
}
extern "C" __attribute__((used,noinline)) uint32_t chimera_multiboot_scan(uint64_t boot_info){
 module_count=0;
 framebuffer={};
 if(!boot_info)return 0;
 const uint8_t* base=(const uint8_t*)(uintptr_t)boot_info;
 uint32_t total=read32(base);
 if(total<16||total>16u*1024u*1024u)return 0;
 for(uint32_t off=8;off+8<=total;){
  const uint32_t type=read32(base+off);
  const uint32_t size=read32(base+off+4);
  if(size<8||off+size>total)break;
  if(type==3&&size>=16&&module_count<MAX_MODULES){
   const uint32_t start=read32(base+off+8);
   const uint32_t end=read32(base+off+12);
   chimera_boot_module&m=modules[module_count++];
   m.base=start;
   m.size=end>=start?(uint64_t)end-start:0;
   m.cmdline[0]=0;
   if(size>16)copy_cmd(m.cmdline,(const char*)(base+off+16));
   m.kind=classify(m.cmdline);
  } else if(type==8 && size>=38 && !framebuffer.valid) {
   framebuffer.address=read64(base+off+8);
   framebuffer.pitch=read32(base+off+16);
   framebuffer.width=read32(base+off+20);
   framebuffer.height=read32(base+off+24);
   framebuffer.bpp=base[off+28];
   framebuffer.type=base[off+29];
   framebuffer.red_position=base[off+32];
   framebuffer.red_mask_size=base[off+33];
   framebuffer.green_position=base[off+34];
   framebuffer.green_mask_size=base[off+35];
   framebuffer.blue_position=base[off+36];
   framebuffer.blue_mask_size=base[off+37];
   framebuffer.valid=(framebuffer.type==1 && framebuffer.width && framebuffer.height);
  }
  if(type==0) break;
  off=(off+size+7u)&~7u;
 }
 return module_count;
}
extern "C" uint32_t chimera_multiboot_module_count(void){return module_count;}
extern "C" const chimera_boot_module* chimera_multiboot_module(uint32_t index){return index<module_count?&modules[index]:0;}
extern "C" const chimera_boot_module* chimera_multiboot_find(uint32_t kind){
 for(uint32_t i=0;i<module_count;i++) if(modules[i].kind==kind)return &modules[i];
 return 0;
}
extern "C" const chimera_mb2_framebuffer* chimera_multiboot_framebuffer(void){
 return framebuffer.valid ? &framebuffer : 0;
}
