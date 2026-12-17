#pragma once
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
typedef struct {
    uint64_t address;
    uint32_t pitch;
    uint32_t width;
    uint32_t height;
    uint8_t bpp;
    uint8_t type;
    uint8_t red_position, red_mask_size;
    uint8_t green_position, green_mask_size;
    uint8_t blue_position, blue_mask_size;
    uint8_t valid;
} chimera_framebuffer_info;
const chimera_framebuffer_info *chimera_framebuffer_get_info(void);
int chimera_framebuffer_init(void);
int chimera_framebuffer_present_boot_ui(const char *title, const char *status);
#ifdef __cplusplus
}
#endif
