#pragma once
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif

/* Kernel-owned console input path.
 *
 * Bytes arrive from the PS/2 keyboard (IRQ1) and COM1 RX (IRQ4), then enter a single bounded ring
 * buffer. User mode consumes them through read(0). The ring is the only
 * producer/consumer handoff, so a device driver never copies into user memory
 * directly.
 */

#define KORONOS_CONSOLE_INPUT_CAPACITY 4096u

/* Program UART RX, enable the PS/2 keyboard port, and unmask IRQ0+IRQ1+IRQ4. */
/* Returns input-source flags: bit 0 PS/2 ready, bit 1 COM1 ready. */
int koronos_console_start(void);

/* Mask console IRQs and disable UART RX interrupts. */
void koronos_console_stop(void);

/* Producer side (interrupt context). Drops bytes when the ring is full. */
void koronos_console_input_push(uint8_t byte);
void koronos_console_input_irq(void);
void koronos_keyboard_input_irq(void);

/* Consumer side. pop() returns -1 when empty; get() blocks with STI/HLT. */
int koronos_console_input_pop(void);
int koronos_console_input_get(void);
uint32_t koronos_console_input_available(void);
uint32_t koronos_console_input_dropped(void);

/* Copy one line (up to length bytes) into a validated user buffer. */
int64_t koronos_console_read_user(uint64_t address, uint64_t length);

/* Kernel console byte sink used by the user write syscall (VGA + COM1). */
void koronos_console_write_bytes(const uint8_t *bytes, uint64_t length);

#ifdef __cplusplus
}
#endif
