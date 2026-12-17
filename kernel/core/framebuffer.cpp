#include <stdint.h>
#include <stddef.h>
#include "chimera/framebuffer.h"
#include "chimera/multiboot_modules.h"
#include "chimera/font8x8_basic.h"

/* The bootstrap identity map currently covers the first 4 GiB only. Never
 * dereference an unvalidated or out-of-map framebuffer address. */
namespace {
chimera_framebuffer_info info{};
volatile uint8_t *pixels = nullptr;
uint32_t bytes_per_pixel = 0;
uint32_t text_x = 24, text_y = 88;
uint32_t text_color = 0xE8F0FA, text_background = 0x172235;
static constexpr uint32_t TEXT_LEFT = 24, TEXT_TOP = 88, TEXT_MARGIN = 24, FONT_W = 8, FONT_H = 8;
static bool range_ok(uint64_t address, uint64_t length) {
    return address >= 0x100000ull && length != 0 &&
           address < 0x100000000ull && length <= 0x100000000ull - address;
}
static void put_pixel(uint32_t x, uint32_t y, uint32_t rgb) {
    if (!pixels || x >= info.width || y >= info.height) return;
    volatile uint8_t *p = pixels + (uint64_t)y * info.pitch + (uint64_t)x * bytes_per_pixel;
    const uint8_t channels[3] = {(uint8_t)(rgb >> 16), (uint8_t)(rgb >> 8), (uint8_t)rgb};
    const uint8_t positions[3] = {info.red_position, info.green_position, info.blue_position};
    const uint8_t sizes[3] = {info.red_mask_size, info.green_mask_size, info.blue_mask_size};
    uint32_t packed = 0;
    for (uint32_t c = 0; c < 3; ++c) {
        const uint32_t max_value = (1u << sizes[c]) - 1u;
        const uint32_t scaled = ((uint32_t)channels[c] * max_value + 127u) / 255u;
        packed |= scaled << positions[c];
    }
    for (uint32_t byte = 0; byte < bytes_per_pixel; ++byte)
        p[byte] = (uint8_t)(packed >> (byte * 8u));
}
static void fill(uint32_t x, uint32_t y, uint32_t w, uint32_t h, uint32_t color) {
    if (x >= info.width || y >= info.height) return;
    if (w > info.width - x) w = info.width - x;
    if (h > info.height - y) h = info.height - y;
    for (uint32_t yy = y; yy < y + h; ++yy)
        for (uint32_t xx = x; xx < x + w; ++xx) put_pixel(xx, yy, color);
}
}
extern "C" const chimera_framebuffer_info *chimera_framebuffer_get_info(void) {
    return info.valid ? &info : nullptr;
}
extern "C" int chimera_framebuffer_init(void) {
    const chimera_framebuffer_info *boot = chimera_multiboot_framebuffer();
    if (!boot || !boot->valid) return -1;
    const uint32_t bpp_bytes = (boot->bpp + 7u) / 8u;
    if ((boot->bpp != 16 && boot->bpp != 24 && boot->bpp != 32) ||
        boot->type != 1 || boot->red_mask_size == 0 || boot->green_mask_size == 0 ||
        boot->blue_mask_size == 0 || boot->red_mask_size > 8 ||
        boot->green_mask_size > 8 || boot->blue_mask_size > 8 || boot->red_position + boot->red_mask_size > boot->bpp ||
        boot->green_position + boot->green_mask_size > boot->bpp ||
        boot->blue_position + boot->blue_mask_size > boot->bpp ||
        boot->width < 320 || boot->height < 200 ||
        boot->width > 4096 || boot->height > 2160 ||
        boot->pitch < boot->width * bpp_bytes ||
        boot->pitch > 4096u * 4u) return -2;
    const uint64_t length = (uint64_t)boot->pitch * boot->height;
    if (!range_ok(boot->address, length)) return -3;
    info = *boot;
    bytes_per_pixel = bpp_bytes;
    pixels = reinterpret_cast<volatile uint8_t *>(static_cast<uintptr_t>(info.address));
    fill(0, 0, info.width, info.height, 0x101827);
    fill(0, 0, info.width, 56, 0x172b45);
    fill(24, 76, info.width > 48 ? info.width - 48 : 0, 3, 0x36b7a0);
    fill(24, 104, info.width > 48 ? info.width - 48 : 0, info.height > 128 ? info.height - 128 : 0, 0x172235);
    fill(40, 128, info.width > 80 ? info.width - 80 : 0, 2, 0x34506b);
    text_x = TEXT_LEFT; text_y = TEXT_TOP;
    write_text("CHIMERA II OS - NATIVE GRAPHICAL CONSOLE\\n");
    write_text("Framebuffer validated; VGA/serial fallback remains active.\\n");
    return 0;
}
extern "C" int chimera_framebuffer_present_boot_ui(const char *, const char *) {
    if (!pixels) return -1;
    /* Minimal graphical console surface. Text remains on the serial/VGA
       console until the glyph renderer and user-session compositor are ready. */
    fill(24, 76, info.width > 48 ? info.width - 48 : 0, 3, 0x36b7a0);
    fill(40, 160, info.width > 80 ? info.width - 80 : 0, 2, 0x4c6884);
    write_text(title ? title : "Chimera II OS");
    write_text(" - ");
    write_text(status ? status : "Live session");
    write_text("\\n");
    return 0;
}

extern "C" void chimera_framebuffer_console_write(const char *text) { write_text(text); }
