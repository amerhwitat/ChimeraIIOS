#include <stdint.h>
#include <stddef.h>
#include "chimera/framebuffer.h"
#include "chimera/multiboot_modules.h"

/* The bootstrap identity map currently covers the first 4 GiB only. Never
 * dereference an unvalidated or out-of-map framebuffer address. */
namespace {
chimera_framebuffer_info info{};
volatile uint8_t *pixels = nullptr;
uint32_t bytes_per_pixel = 0;
static bool range_ok(uint64_t address, uint64_t length) {
    return address >= 0x100000ull && length != 0 &&
           address < 0x100000000ull && length <= 0x100000000ull - address;
}
static void put_pixel(uint32_t x, uint32_t y, uint32_t rgb) {
    if (!pixels || x >= info.width || y >= info.height) return;
    volatile uint8_t *p = pixels + (uint64_t)y * info.pitch + (uint64_t)x * bytes_per_pixel;
    const uint8_t r = (uint8_t)(rgb >> 16), g = (uint8_t)(rgb >> 8), b = (uint8_t)rgb;
    if (info.bpp == 32) {
        p[0] = b; p[1] = g; p[2] = r; p[3] = 0;
    } else if (info.bpp == 24) {
        p[0] = b; p[1] = g; p[2] = r;
    } else if (info.bpp == 16) {
        const uint16_t c = (uint16_t)(((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3));
        *reinterpret_cast<volatile uint16_t *>(p) = c;
    }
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
        boot->type != 1 || boot->width < 320 || boot->height < 200 ||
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
    return 0;
}
extern "C" int chimera_framebuffer_present_boot_ui(const char *, const char *) {
    if (!pixels) return -1;
    /* Minimal graphical console surface. Text remains on the serial/VGA
       console until the glyph renderer and user-session compositor are ready. */
    fill(24, 76, info.width > 48 ? info.width - 48 : 0, 3, 0x36b7a0);
    fill(40, 160, info.width > 80 ? info.width - 80 : 0, 2, 0x4c6884);
    return 0;
}
