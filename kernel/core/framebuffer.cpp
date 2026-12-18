#include <stdint.h>
#include <stddef.h>
#include "chimera/framebuffer.h"
#include "chimera/multiboot_modules.h"
#include "chimera/font8x8_basic.h"

/* Linear framebuffer backend. The bootstrap map is identity-mapped only below
 * 4 GiB; this driver refuses addresses it cannot safely access. */
namespace {
chimera_framebuffer_info info{};
volatile uint8_t *pixels = nullptr;
uint32_t bytes_per_pixel = 0;
uint32_t text_x = 24, text_y = 88;
static constexpr uint32_t LEFT=24, TOP=88, MARGIN=24, FW=8, FH=8;
static constexpr uint32_t FG=0xE8F0FA, BG=0x172235;

static bool range_ok(uint64_t address, uint64_t length) {
    return address >= 0x100000ull && length != 0 &&
           address < 0x100000000ull && length <= 0x100000000ull - address;
}
static bool channel_masks_overlap(const chimera_framebuffer_info& fb) {
    const uint32_t red = ((1u << fb.red_mask_size) - 1u) << fb.red_position;
    const uint32_t green = ((1u << fb.green_mask_size) - 1u) << fb.green_position;
    const uint32_t blue = ((1u << fb.blue_mask_size) - 1u) << fb.blue_position;
    return (red & green) != 0u || (red & blue) != 0u || (green & blue) != 0u;
}
static void put_pixel(uint32_t x, uint32_t y, uint32_t rgb) {
    if (!pixels || x >= info.width || y >= info.height) return;
    volatile uint8_t *p = pixels + (uint64_t)y * info.pitch + (uint64_t)x * bytes_per_pixel;
    const uint8_t channels[3]={(uint8_t)(rgb>>16),(uint8_t)(rgb>>8),(uint8_t)rgb};
    const uint8_t positions[3]={info.red_position,info.green_position,info.blue_position};
    const uint8_t sizes[3]={info.red_mask_size,info.green_mask_size,info.blue_mask_size};
    uint32_t packed=0;
    for(uint32_t c=0;c<3;++c){
        const uint32_t max_value=(1u<<sizes[c])-1u;
        packed|=(((uint32_t)channels[c]*max_value+127u)/255u)<<positions[c];
    }
    for(uint32_t b=0;b<bytes_per_pixel;++b)p[b]=(uint8_t)(packed>>(b*8u));
}
static void fill(uint32_t x,uint32_t y,uint32_t w,uint32_t h,uint32_t color){
    if(x>=info.width||y>=info.height)return;
    if(w>info.width-x)w=info.width-x;
    if(h>info.height-y)h=info.height-y;
    for(uint32_t yy=y;yy<y+h;++yy)
        for(uint32_t xx=x;xx<x+w;++xx)put_pixel(xx,yy,color);
}
static void scroll_text(){
    if(!pixels||info.width<=LEFT+MARGIN||info.height<=TOP+MARGIN+FH)return;
    const uint32_t rows=info.height-TOP-MARGIN;
    for(uint32_t y=0;y+FH<rows;++y){
        volatile uint8_t *dst=pixels+(uint64_t)(TOP+y)*info.pitch+(uint64_t)LEFT*bytes_per_pixel;
        volatile uint8_t *src=pixels+(uint64_t)(TOP+y+FH)*info.pitch+(uint64_t)LEFT*bytes_per_pixel;
        const uint64_t bytes=(uint64_t)(info.width-LEFT-MARGIN)*bytes_per_pixel;
        for(uint64_t b=0;b<bytes;++b)dst[b]=src[b];
    }
    fill(LEFT,info.height-MARGIN-FH,info.width-LEFT-MARGIN,FH,BG);
    text_y=info.height-MARGIN-FH;
}
static void newline(){
    text_x=LEFT;text_y+=FH;
    if(text_y+FH>info.height-MARGIN)scroll_text();
}
static void glyph(uint8_t ch){
    if(ch>=128)ch='?';
    if(text_x+FW>info.width-MARGIN)newline();
    if(text_y+FH>info.height-MARGIN)scroll_text();
    const uint8_t *bits=chimera_font8x8_basic[ch];
    for(uint32_t row=0;row<FH;++row)
        for(uint32_t col=0;col<FW;++col)
            put_pixel(text_x+col,text_y+row,(bits[row]&(1u<<col))?FG:BG);
    text_x+=FW;
}
static void write_text(const char *text){
    if(!pixels||!text)return;
    while(*text){
        const uint8_t ch=(uint8_t)*text++;
        if(ch=='\r'){text_x=LEFT;continue;}
        if(ch=='\n'){newline();continue;}
        if(ch=='\t'){
            const uint32_t stop=LEFT+(((text_x-LEFT)/(FW*4u))+1u)*(FW*4u);
            while(text_x<stop)glyph(' ');
            continue;
        }
        if(ch==8u||ch==127u){
            if(text_x>=LEFT+FW)text_x-=FW;
            fill(text_x,text_y,FW,FH,BG);
            continue;
        }
        if(ch>=0x20u)glyph(ch);
    }
}
}
extern "C" const chimera_framebuffer_info *chimera_framebuffer_get_info(void){
    return info.valid?&info:nullptr;
}
extern "C" int chimera_framebuffer_init(void){
    const chimera_framebuffer_info *boot=chimera_multiboot_framebuffer();
    if(!boot||!boot->valid)return -1;
    const uint32_t bpp_bytes=(boot->bpp+7u)/8u;
    if((boot->bpp != 16 && boot->bpp != 24 && boot->bpp != 32)||boot->type != 1||
       !boot->red_mask_size||!boot->green_mask_size||!boot->blue_mask_size||
       boot->red_mask_size>8||boot->green_mask_size>8||boot->blue_mask_size>8||
       boot->red_position+boot->red_mask_size>boot->bpp||
       boot->green_position+boot->green_mask_size>boot->bpp||
       boot->blue_position+boot->blue_mask_size>boot->bpp||
       channel_masks_overlap(*boot)||
       boot->width < 320 || boot->height < 200 || boot->width > 4096 || boot->height > 2160 ||
       boot->pitch < boot->width * bpp_bytes || boot->pitch > 4096u*4u)return -2;
    const uint64_t length=(uint64_t)boot->pitch*boot->height;
    if (!range_ok(boot->address, length)) return -3;
    info=*boot;bytes_per_pixel=bpp_bytes;
    pixels=reinterpret_cast<volatile uint8_t*>(static_cast<uintptr_t>(info.address));
    fill(0,0,info.width,info.height,0x101827);
    fill(0,0,info.width,56,0x172b45);
    fill(LEFT,76,info.width-2*LEFT,3,0x36b7a0);
    fill(LEFT,104,info.width-2*LEFT,info.height>128?info.height-128:0,BG);
    text_x=LEFT;text_y=TOP;
    write_text("CHIMERA II OS - NATIVE GRAPHICAL CONSOLE\n");
    write_text("Framebuffer validated; VGA/serial fallback remains active.\n");
    return 0;
}
extern "C" int chimera_framebuffer_present_boot_ui(const char *title,const char *status){
    if(!pixels)return -1;
    fill(LEFT,76,info.width-2*LEFT,3,0x36b7a0);
    text_x=LEFT;text_y=TOP+24;
    write_text(title?title:"Chimera II OS");
    write_text(" - ");
    write_text(status?status:"Live session");
    write_text("\n");
    return 0;
}
extern "C" void chimera_framebuffer_console_write(const char *text){write_text(text);}
