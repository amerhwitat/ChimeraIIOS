#include "chimera/display.h"
#include <cassert>
#include <cstdint>
#include <cstring>
static uint32_t framebuffer[800u*600u];
extern "C" int koronos_physmap_validate_range(uint64_t physical,uint64_t length){
 return (physical==0x100000u&&length<=sizeof(framebuffer))?0:-1;
}
extern "C" void* koronos_phys_to_virt(uint64_t physical,uint64_t length){
 if(physical!=0x100000u||length>sizeof(framebuffer)) return nullptr;
 return framebuffer;
}
static void w32(uint8_t*p,uint32_t v){p[0]=v&255u;p[1]=(v>>8)&255u;p[2]=(v>>16)&255u;p[3]=(v>>24)&255u;}
static void w64(uint8_t*p,uint64_t v){w32(p,static_cast<uint32_t>(v));w32(p+4,static_cast<uint32_t>(v>>32));}
int main(){
 uint8_t info[56]{};w32(info,56);w32(info+8,8);w32(info+12,38);w64(info+16,0x100000u);w32(info+24,3200);w32(info+28,800);w32(info+32,600);info[36]=32;info[37]=1;info[40]=16;info[41]=8;info[42]=8;info[43]=8;info[44]=0;info[45]=8;w32(info+48,0);w32(info+52,8);
 assert(koronos_display_init(info)==0);const auto*d=koronos_display_get_info();assert(d&&d->width==800&&d->height==600&&d->ready);
 assert(koronos_display_fill_rect(1,2,2,1,255,0,0)==0);assert(framebuffer[2u*800u+1u]==0x00FF0000u);assert(framebuffer[2u*800u+2u]==0x00FF0000u);
 assert(koronos_display_fill_rect(799,599,10,10,0,255,0)==0);assert(framebuffer[599u*800u+799u]==0x0000FF00u);
 assert(koronos_display_fill_rect(800,600,1,1,1,1,1)==0);
 assert(koronos_display_set_framebuffer(0x100000u,800u,600u,3200u,32u,1u,16u,8u,8u,8u,0u,8u)==0);
 d=koronos_display_get_info();assert(d&&d->ready&&d->width==800&&d->height==600);
 assert(koronos_display_fill_rect(4,4,1,1,0,0,255)==0);assert(framebuffer[4u*800u+4u]==0x000000FFu);
 assert(koronos_display_set_framebuffer(0x100000u,800u,600u,3200u,24u,1u,16u,8u,8u,8u,0u,8u)==-1);
 assert(koronos_display_get_info()==nullptr);
 assert(koronos_display_init(nullptr)==-1);assert(koronos_display_get_info()==nullptr);
 return 0;
}
