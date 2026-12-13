#pragma once
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
/* Multiboot2 RGB framebuffer adapter. Only a validated, identity-mapped 32-bpp
 * RGB framebuffer is exposed; unsupported firmware modes fail closed. */
int koronos_framebuffer_init(uint64_t multiboot_info);
int koronos_framebuffer_ready(void);
void koronos_framebuffer_progress(uint32_t percent, const char *label);
#ifdef __cplusplus
}
#endif
