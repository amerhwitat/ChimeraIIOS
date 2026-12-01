#pragma once
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
typedef struct koronos_mouse_event {
    int16_t dx;
    int16_t dy;
    uint8_t buttons; /* bit 0 left, bit 1 right, bit 2 middle */
} koronos_mouse_event;
typedef struct koronos_ps2_mouse_parser {
    uint8_t packet[3];
    uint8_t used;
    uint32_t malformed;
    uint32_t overflow;
} koronos_ps2_mouse_parser;
void koronos_ps2_mouse_reset(koronos_ps2_mouse_parser *parser);
int koronos_ps2_mouse_feed(koronos_ps2_mouse_parser *parser, uint8_t byte,
                           koronos_mouse_event *event);
#ifdef __cplusplus
}
#endif
