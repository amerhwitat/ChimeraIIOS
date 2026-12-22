#pragma once
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
#define KORONOS_DISPLAY_ABI 1u
typedef struct koronos_display_info {
 uint64_t framebuffer_physical;
 uint32_t width,height,pitch,bpp,format;
 uint8_t red_position,red_mask,green_position,green_mask,blue_position,blue_mask;
 uint32_t ready;
} koronos_display_info;
int koronos_display_init(const void *multiboot2_info);
/* Register a mode-set linear RGB framebuffer supplied by a PCI display driver. */
int koronos_display_set_framebuffer(uint64_t physical, uint32_t width, uint32_t height,
                                    uint32_t pitch, uint32_t bpp, uint32_t format,
                                    uint8_t red_position, uint8_t red_mask,
                                    uint8_t green_position, uint8_t green_mask,
                                    uint8_t blue_position, uint8_t blue_mask);
const koronos_display_info *koronos_display_get_info(void);
int koronos_display_fill_rect(uint32_t x,uint32_t y,uint32_t width,uint32_t height,uint8_t red,uint8_t green,uint8_t blue);
#ifdef __cplusplus
}
#endif
