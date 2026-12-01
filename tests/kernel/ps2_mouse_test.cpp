#include "chimera/ps2_mouse.h"
#include <cassert>
#include <cstdint>
int main() {
    koronos_ps2_mouse_parser p{}; koronos_mouse_event e{};
    koronos_ps2_mouse_reset(&p);
    assert(koronos_ps2_mouse_feed(&p,0x00,&e)==0);
    assert(p.malformed==1);
    assert(koronos_ps2_mouse_feed(&p,0x09,&e)==0);
    assert(koronos_ps2_mouse_feed(&p,0x05,&e)==0);
    assert(koronos_ps2_mouse_feed(&p,0xFD,&e)==1);
    assert(e.dx==5 && e.dy==3 && e.buttons==1);
    assert(koronos_ps2_mouse_feed(&p,0x38,&e)==0);
    assert(koronos_ps2_mouse_feed(&p,0xFE,&e)==0);
    assert(koronos_ps2_mouse_feed(&p,0x02,&e)==1);
    assert(e.dx==-2 && e.dy==-2 && e.buttons==0);
    assert(koronos_ps2_mouse_feed(&p,0xC8,&e)==0);
    assert(koronos_ps2_mouse_feed(&p,0x00,&e)==0);
    assert(koronos_ps2_mouse_feed(&p,0x00,&e)==0);
    assert(p.overflow==1);
    return 0;
}
