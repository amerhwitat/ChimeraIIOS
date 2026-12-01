#include "chimera/ps2_mouse.h"
extern "C" void koronos_ps2_mouse_reset(koronos_ps2_mouse_parser *p) {
    if (!p) return;
    p->packet[0]=p->packet[1]=p->packet[2]=0;
    p->used=0; p->malformed=0; p->overflow=0;
}
extern "C" int koronos_ps2_mouse_feed(koronos_ps2_mouse_parser *p, uint8_t b,
                                        koronos_mouse_event *event) {
    if (!p || !event) return -1;
    if (p->used==0) {
        /* Bit 3 is always one in a standard PS/2 first packet byte. It gives
           packet resynchronization after dropped bytes or controller noise. */
        if ((b & 0x08u)==0u) { ++p->malformed; return 0; }
        p->packet[0]=b; p->used=1; return 0;
    }
    p->packet[p->used++]=b;
    if (p->used<3u) return 0;
    p->used=0;
    const uint8_t flags=p->packet[0];
    if ((flags & 0xC0u)!=0u) { ++p->overflow; return 0; }
    const int16_t raw_x=(int16_t)(int8_t)p->packet[1];
    const int16_t raw_y=(int16_t)(int8_t)p->packet[2];
    /* Sign bits are part of the packet contract. Reject inconsistent packets
       rather than allowing corrupt deltas to move a pointer unpredictably. */
    if (((flags & 0x10u)!=0u)!=(raw_x<0) ||
        ((flags & 0x20u)!=0u)!=(raw_y<0)) {
        ++p->malformed; return 0;
    }
    event->dx=raw_x;
    event->dy=(int16_t)-raw_y; /* PS/2 positive Y points upward */
    event->buttons=(uint8_t)(flags & 0x07u);
    return 1;
}
