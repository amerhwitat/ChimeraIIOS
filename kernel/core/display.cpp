#include "chimera/display.h"
#include "chimera/physmap.h"
namespace {
static koronos_display_info info{};
static volatile uint32_t *pixels=nullptr;
static uint32_t read32(const uint8_t*p){return static_cast<uint32_t>(p[0])|(static_cast<uint32_t>(p[1])<<8)|(static_cast<uint32_t>(p[2])<<16)|(static_cast<uint32_t>(p[3])<<24);}
static uint64_t read64(const uint8_t*p){return static_cast<uint64_t>(read32(p))|(static_cast<uint64_t>(read32(p+4))<<32);}
static uint32_t component(uint8_t value,uint8_t position,uint8_t bits){if(bits==0||bits>8||position>=32||position+bits>32)return 0;const uint32_t max=(1u<<bits)-1u;return ((static_cast<uint32_t>(value)*max+127u)/255u)<<position;}
}
extern "C" int koronos_display_init(const void*multiboot2_info){
 info={};pixels=nullptr;if(!multiboot2_info)return -1;
 const auto*base=static_cast<const uint8_t*>(multiboot2_info);const uint32_t total=read32(base);
 if(total<16u||total>16u*1024u*1024u)return -2;
 uint32_t offset=8;bool found=false;
 while(offset+8u<=total){const uint32_t type=read32(base+offset),size=read32(base+offset+4u);if(size<8u||size>total-offset)return -3;
  if(type==8u){if(size<38u)return -4;const uint8_t*t=base+offset;info.framebuffer_physical=read64(t+8);info.pitch=read32(t+16);info.width=read32(t+20);info.height=read32(t+24);info.bpp=t[28];info.format=t[29];info.red_position=t[32];info.red_mask=t[33];info.green_position=t[34];info.green_mask=t[35];info.blue_position=t[36];info.blue_mask=t[37];found=true;break;}
  if(type==0u) break;
  offset=(offset+size+7u)&~7u;
 }
 if(!found) return -5;
 if(info.format!=1u||info.bpp!=32u||!info.width||!info.height||info.width>8192u||info.height>8192u)return -6;
 const uint64_t row_bytes=static_cast<uint64_t>(info.width)*4u,total_bytes=static_cast<uint64_t>(info.pitch)*info.height;
 if(info.pitch<row_bytes||(info.pitch%4u)!=0||!total_bytes||total_bytes>0xFFFFFFFFull)return -7;
 if(info.red_mask==0||info.green_mask==0||info.blue_mask==0||
    info.red_position+info.red_mask>32u||info.green_position+info.green_mask>32u||info.blue_position+info.blue_mask>32u)return -8;
 pixels=static_cast<volatile uint32_t*>(koronos_phys_to_virt(info.framebuffer_physical,total_bytes));
 if(!pixels) return -9;
 info.ready=1;
 return 0;
}
extern "C" const koronos_display_info*koronos_display_get_info(void){return info.ready?&info:nullptr;}
extern "C" int koronos_display_fill_rect(uint32_t x,uint32_t y,uint32_t width,uint32_t height,uint8_t r,uint8_t g,uint8_t b){
 if(!info.ready||!pixels) return -1;
 if(x>=info.width||y>=info.height||!width||!height) return 0;
 if(width>info.width-x)width=info.width-x;
 if(height>info.height-y)height=info.height-y;
 const uint32_t color=component(r,info.red_position,info.red_mask)|component(g,info.green_position,info.green_mask)|component(b,info.blue_position,info.blue_mask);
 const uint32_t stride=info.pitch/4u;
 for(uint32_t row=0;row<height;++row)for(uint32_t col=0;col<width;++col)pixels[(y+row)*stride+x+col]=color;
 return 0;
}

extern "C" int koronos_display_present_xrgb8888(const uint32_t*source,uint32_t source_pitch_pixels){
 if(!info.ready||!pixels)return -1;
 if(!source||source_pitch_pixels<info.width)return -2;
 const uint64_t source_bytes=static_cast<uint64_t>(source_pitch_pixels)*info.height*sizeof(uint32_t);
 if(source_bytes>0xFFFFFFFFull)return -3;
 const uint32_t stride=info.pitch/4u;
 for(uint32_t y=0;y<info.height;++y){
  const uint32_t*row=source+static_cast<uint64_t>(y)*source_pitch_pixels;
  for(uint32_t x=0;x<info.width;++x){
   const uint32_t color=row[x];
   const uint8_t r=static_cast<uint8_t>((color>>16)&0xffu);
   const uint8_t g=static_cast<uint8_t>((color>>8)&0xffu);
   const uint8_t b=static_cast<uint8_t>(color&0xffu);
   pixels[static_cast<uint64_t>(y)*stride+x]=
    component(r,info.red_position,info.red_mask)|
    component(g,info.green_position,info.green_mask)|
    component(b,info.blue_position,info.blue_mask);
  }
 }
 return 0;
}
