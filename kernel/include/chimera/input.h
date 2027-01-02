#pragma once
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
#define KORONOS_INPUT_ABI 1u
#define KORONOS_INPUT_QUEUE_CAPACITY 256u
enum { KORONOS_INPUT_KEY=1u, KORONOS_INPUT_POINTER=2u };
enum { KORONOS_MOD_SHIFT=1u, KORONOS_MOD_CTRL=2u, KORONOS_MOD_ALT=4u, KORONOS_MOD_CAPS=8u };
typedef struct koronos_input_event {
 uint32_t type,code;
 int32_t x,y;
 uint32_t buttons,modifiers;
 uint8_t pressed,reserved[3];
} koronos_input_event;
int koronos_input_init(void);
int koronos_input_ps2_keyboard_set1(uint8_t scan_code);
int koronos_input_ps2_mouse_byte(uint8_t byte);
int koronos_input_poll(koronos_input_event *event);
uint32_t koronos_input_dropped(void);
#ifdef __cplusplus
}
#endif
