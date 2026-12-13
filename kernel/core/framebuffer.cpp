#include "chimera/framebuffer.h"

namespace {
struct Fb {
    volatile uint32_t *pixels;
    uint32_t width, height, pitch_pixels;
    uint8_t red_pos, red_bits, green_pos, green_bits, blue_pos, blue_bits;
    bool ready;
} fb{};

static uint32_t channel(uint8_t value, uint8_t bits, uint8_t shift) {
    if (bits == 0 || bits > 8 || shift >= 32 || (uint32_t)bits + shift > 32) return 0;
    const uint32_t maximum = (1u << bits) - 1u;
    return (((uint32_t)value * maximum + 127u) / 255u) << shift;
}
static uint32_t rgb(uint8_t r, uint8_t g, uint8_t b) {
    return channel(r,fb.red_bits,fb.red_pos) |
           channel(g,fb.green_bits,fb.green_pos) |
           channel(b,fb.blue_bits,fb.blue_pos);
}
static void pixel(uint32_t x,uint32_t y,uint32_t color) {
    if (fb.ready && x<fb.width && y<fb.height)
        fb.pixels[(uint64_t)y*fb.pitch_pixels+x]=color;
}
static void rect(uint32_t x,uint32_t y,uint32_t w,uint32_t h,uint32_t color) {
    if (!fb.ready || x>=fb.width || y>=fb.height) return;
    if (w>fb.width-x) w=fb.width-x;
    if (h>fb.height-y) h=fb.height-y;
    for(uint32_t row=0;row<h;row++)
        for(uint32_t col=0;col<w;col++) pixel(x+col,y+row,color);
}
static uint32_t clamp(uint32_t v) { return v>255u?255u:v; }
static void paint_splash() {
    /* A native, dependency-free aurora-style loading surface. This is a real
       framebuffer render, not an Xorg/Wayland desktop readiness claim. */
    for(uint32_t y=0;y<fb.height;y++) {
        const uint32_t horizon=(y*255u)/(fb.height?fb.height:1u);
        const uint32_t base=rgb((uint8_t)(4u+horizon/24u),
                                (uint8_t)(8u+horizon/18u),
                                (uint8_t)(22u+horizon/5u));
        for(uint32_t x=0;x<fb.width;x++) {
            const uint32_t wave=((x*13u+y*7u+(x*y)/97u)%97u);
            const uint32_t glow=wave<5u?(5u-wave):0u;
            const uint32_t c=rgb((uint8_t)clamp(5u+glow*2u),
                                 (uint8_t)clamp(12u+glow*13u+horizon/20u),
                                 (uint8_t)clamp(30u+glow*23u+horizon/12u));
            pixel(x,y,glow?c:base);
        }
    }
    const uint32_t panel_w=fb.width>720u?560u:fb.width-48u;
    const uint32_t panel_h=fb.height>520u?180u:120u;
    const uint32_t px=(fb.width-panel_w)/2u, py=(fb.height-panel_h)/2u;
    rect(px,py,panel_w,panel_h,rgb(10,20,42));
    rect(px,py,panel_w,3u,rgb(20,180,210));
    /* Abstract Chimera mark: nested translucent-looking geometric bands. */
    const uint32_t cx=fb.width/2u, cy=py+panel_h/3u;
    for(uint32_t i=0;i<8u;i++) {
        const uint32_t w=120u-i*12u, h=24u+i*3u;
        rect(cx-w/2u,cy+i*3u,w,2u,rgb((uint8_t)(20u+i*8u),(uint8_t)(110u+i*12u),(uint8_t)(170u+i*9u)));
        if(h>2u) rect(cx-w/2u,cy+i*3u+h,w,1u,rgb(12,70,110));
    }
    rect(px+32u,py+panel_h-38u,panel_w-64u,8u,rgb(25,42,66));
}
}

extern "C" int koronos_framebuffer_init(uint64_t info) {
    fb={};
    if(!info || info>0xFFFFFFFFull-8u) return -1;
    const uint8_t *base=reinterpret_cast<const uint8_t*>(static_cast<uintptr_t>(info));
    const uint32_t total=*reinterpret_cast<const volatile uint32_t*>(base);
    if(total<16u || total>16u*1024u*1024u || info+total>0x100000000ull) return -2;
    for(uint32_t off=8u;off+8u<=total;) {
        const uint32_t type=*reinterpret_cast<const uint32_t*>(base+off);
        const uint32_t size=*reinterpret_cast<const uint32_t*>(base+off+4u);
        if(size<8u || size>total-off) return -3;
        if(type==8u) {
            if(size<38u) return -4;
            const uint64_t addr=*reinterpret_cast<const uint64_t*>(base+off+8u);
            const uint32_t pitch=*reinterpret_cast<const uint32_t*>(base+off+16u);
            const uint32_t width=*reinterpret_cast<const uint32_t*>(base+off+20u);
            const uint32_t height=*reinterpret_cast<const uint32_t*>(base+off+24u);
            const uint8_t bpp=base[off+28u], kind=base[off+29u];
            if(kind!=1u || bpp!=32u || width<640u || height<400u ||
               width>2048u || height>1536u || pitch<width*4u || (pitch&3u)) return -5;
            const uint64_t bytes=(uint64_t)pitch*height;
            if(addr==0 || addr>=0x100000000ull || bytes>0x100000000ull-addr) return -6;
            fb.pixels=reinterpret_cast<volatile uint32_t*>(static_cast<uintptr_t>(addr));
            fb.width=width; fb.height=height; fb.pitch_pixels=pitch/4u;
            fb.red_pos=base[off+32u]; fb.red_bits=base[off+33u];
            fb.green_pos=base[off+34u]; fb.green_bits=base[off+35u];
            fb.blue_pos=base[off+36u]; fb.blue_bits=base[off+37u];
            if(fb.red_bits==0 || fb.green_bits==0 || fb.blue_bits==0 ||
               fb.red_bits>8 || fb.green_bits>8 || fb.blue_bits>8 ||
               (uint32_t)fb.red_pos+fb.red_bits>32u ||
               (uint32_t)fb.green_pos+fb.green_bits>32u ||
               (uint32_t)fb.blue_pos+fb.blue_bits>32u) { fb={}; return -7; }
            fb.ready=true;
            paint_splash();
            return 0;
        }
        if(type==0u) break;
        const uint32_t next=(off+size+7u)&~7u;
        if(next<=off || next>total) break;
        off=next;
    }
    return -8;
}
extern "C" int koronos_framebuffer_ready(void) { return fb.ready?1:0; }
extern "C" void koronos_framebuffer_progress(uint32_t percent) {
    if(!fb.ready) return;
    if(percent>100u) percent=100u;
    const uint32_t panel_w=fb.width>720u?560u:fb.width-48u;
    const uint32_t panel_h=fb.height>520u?180u:120u;
    const uint32_t x=(fb.width-panel_w)/2u+32u;
    const uint32_t y=(fb.height-panel_h)/2u+panel_h-38u;
    const uint32_t w=panel_w-64u;
    rect(x,y,w,8u,rgb(25,42,66));
    const uint32_t filled=(w*percent)/100u;
    if(filled) rect(x,y,filled,8u,rgb(24,190,210));
    rect(x,y+12u,w,2u,rgb(12,30,50));
    const uint32_t marker=(w*percent)/100u;
    if(marker<w) rect(x+marker,y+10u,2u,6u,rgb(150,235,245));
}
