#pragma once
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
/* COM1 bytes arrive through IRQ4; PS/2 set-1 keyboard input is polled by the
 * consumer so a graphical VM keyboard works even when IRQ1 is not routed. */
#define KORONOS_CONSOLE_INPUT_CAPACITY 4096u
void koronos_console_start(void);
void koronos_console_stop(void);
void koronos_console_input_push(uint8_t byte);
void koronos_console_input_irq(void);
int koronos_console_input_pop(void);
int koronos_console_input_get(void);
uint32_t koronos_console_input_available(void);
uint32_t koronos_console_input_dropped(void);
int64_t koronos_console_read_user(uint64_t address, uint64_t length);
void koronos_console_write_bytes(const uint8_t *bytes, uint64_t length);
#ifdef __cplusplus
}
#endif
