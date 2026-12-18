#pragma once
#include <stdint.h>
#include "chimera/multiboot_modules.h"
#ifdef __cplusplus
extern "C" {
#endif
typedef chimera_mb2_framebuffer chimera_framebuffer_info;
const chimera_framebuffer_info *chimera_framebuffer_get_info(void);
int chimera_framebuffer_init(void);
int chimera_framebuffer_present_boot_ui(const char *title, const char *status);
void chimera_framebuffer_console_write(const char *text);
#ifdef __cplusplus
}
#endif
