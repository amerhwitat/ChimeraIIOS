#include "chimera/bochs_vbe.h"

#if defined(__x86_64__) || defined(__i386__)

namespace {

inline void outw(uint16_t port, uint16_t value) {
    __asm__ volatile("outw %0, %1" : : "a"(value), "Nd"(port));
}

inline uint16_t inw(uint16_t port) {
    uint16_t value = 0;
    __asm__ volatile("inw %1, %0" : "=a"(value) : "Nd"(port));
    return value;
}

inline void outl(uint16_t port, uint32_t value) {
    __asm__ volatile("outl %0, %1" : : "a"(value), "Nd"(port));
}

inline uint32_t inl(uint16_t port) {
    uint32_t value = 0;
    __asm__ volatile("inl %1, %0" : "=a"(value) : "Nd"(port));
    return value;
}

uint32_t pci_read32(uint32_t bdf, uint8_t offset) {
    outl(0x0CF8u, 0x80000000u | bdf | (static_cast<uint32_t>(offset) & 0xFCu));
    return inl(0x0CFCu);
}

uint16_t vbe_read(uint8_t index) {
    outw(CHIMERA_VBE_IO_INDEX, index);
    return inw(CHIMERA_VBE_IO_DATA);
}

void vbe_write(uint8_t index, uint16_t value) {
    outw(CHIMERA_VBE_IO_INDEX, index);
    outw(CHIMERA_VBE_IO_DATA, value);
}

uint16_t vbe_id() {
    return vbe_read(CHIMERA_VBE_INDEX_ID);
}

/* Discover the Bochs VGA adapter (0x1234:0x1111) and its PCI BAR0 linear
 * framebuffer. The QEMU standard VGA spec requires reading BAR0; the legacy
 * 0xE0000000 address is only valid on ISA variants. */
bool find_adapter(uint32_t *out_bdf, uint64_t *out_lfb) {
    for (uint32_t bus = 0; bus < 4; ++bus) {
        for (uint32_t dev = 0; dev < 32; ++dev) {
            for (uint32_t fn = 0; fn < 8; ++fn) {
                const uint32_t bdf = (bus << 16) | (dev << 11) | (fn << 8);
                const uint32_t id = pci_read32(bdf, 0x00u);
                if (id != (CHIMERA_VBE_VENDOR | (CHIMERA_VBE_DEVICE << 16))) continue;
                const uint32_t bar0 = pci_read32(bdf, 0x10u);
                if ((bar0 & 1u) != 0u) return false; /* not a memory BAR */
                uint64_t address = bar0 & 0xFFFFFFF0ull;
                if ((bar0 & 8u) != 0u) {
                    const uint32_t bar1 = pci_read32(bdf, 0x14u);
                    address |= static_cast<uint64_t>(bar1) << 32;
                }
                if (address < 0x100000ull || address >= 0x100000000ull) return false;
                *out_bdf = bdf;
                *out_lfb = address;
                return true;
            }
        }
    }
    return false;
}

uint16_t cap_u16(uint8_t index) {
    vbe_write(CHIMERA_VBE_INDEX_ENABLE, CHIMERA_VBE_GETCAPS);
    const uint16_t value = vbe_read(index);
    vbe_write(CHIMERA_VBE_INDEX_ENABLE, CHIMERA_VBE_DISABLED);
    return value;
}

struct Mode {
    uint16_t width;
    uint16_t height;
};

constexpr Mode kPreferred[] = {
    {800, 600}, {1024, 768}, {640, 480}
};

/* Verify the programmed scanout surface by writing a known 32-bit pattern
 * at corners and center, reading it back, and clearing to the boot color. */
bool verify_pixels(uint64_t address, uint32_t width, uint32_t height, uint32_t pitch) {
    if (pitch % 4u != 0u) return false;
    const uint32_t stride = pitch / 4u;
    volatile uint32_t *fb = reinterpret_cast<volatile uint32_t *>(
        static_cast<uintptr_t>(address));
    const uint32_t xs[5] = {0u, width - 1u, 0u, width - 1u, width / 2u};
    const uint32_t ys[5] = {0u, 0u, height - 1u, height - 1u, height / 2u};
    const uint32_t pattern = 0xA55A1234u;
    for (uint32_t i = 0; i < 5u; ++i) {
        fb[static_cast<uint64_t>(ys[i]) * stride + xs[i]] = pattern;
    }
    for (uint32_t i = 0; i < 5u; ++i) {
        if (fb[static_cast<uint64_t>(ys[i]) * stride + xs[i]] != pattern) return false;
    }
    const uint32_t boot_bg = 0x27181000u; /* RGB 0x101827 in BGRX8 */
    for (uint32_t y = 0; y < height; ++y) {
        const uint64_t row = static_cast<uint64_t>(y) * stride;
        for (uint32_t x = 0; x < width; ++x) fb[row + x] = boot_bg;
    }
    return true;
}

} // namespace

extern "C" int chimera_bochs_vbe_probe(void) {
    const uint16_t id = vbe_id();
    return (id & CHIMERA_VBE_ID_MASK) == CHIMERA_VBE_ID_BASE ? 0 : -1;
}

extern "C" int chimera_bochs_vbe_set_mode(chimera_bochs_vbe_mode *out) {
    if (!out) return -1;
    uint32_t bdf = 0;
    uint64_t lfb = 0;
    if (!find_adapter(&bdf, &lfb)) return -2;
    const uint16_t id = vbe_id();
    if ((id & CHIMERA_VBE_ID_MASK) != CHIMERA_VBE_ID_BASE) return -3;

    const uint16_t max_x = cap_u16(CHIMERA_VBE_INDEX_XRES);
    const uint16_t max_y = cap_u16(CHIMERA_VBE_INDEX_YRES);
    const uint16_t max_bpp = cap_u16(CHIMERA_VBE_INDEX_BPP);
    const uint32_t vram_64k = vbe_read(CHIMERA_VBE_INDEX_VRAM_64K);
    if (max_x < 640u || max_y < 480u || max_bpp < 32u || vram_64k == 0u) return -4;
    const uint64_t vram_bytes = static_cast<uint64_t>(vram_64k) * 65536ull;
    if (vram_bytes > 0x40000000ull) return -4;

    for (const Mode &m : kPreferred) {
        if (m.width > max_x || m.height > max_y) continue;
        const uint32_t pitch = static_cast<uint32_t>(m.width) * 4u;
        const uint64_t frame_bytes = static_cast<uint64_t>(pitch) * m.height;
        if (frame_bytes > vram_bytes || lfb + frame_bytes >= 0x100000000ull) continue;

        vbe_write(CHIMERA_VBE_INDEX_ENABLE, CHIMERA_VBE_DISABLED);
        vbe_write(CHIMERA_VBE_INDEX_XRES, m.width);
        vbe_write(CHIMERA_VBE_INDEX_YRES, m.height);
        vbe_write(CHIMERA_VBE_INDEX_BPP, 32u);
        vbe_write(CHIMERA_VBE_INDEX_VIRT_W, m.width);
        vbe_write(CHIMERA_VBE_INDEX_VIRT_H, m.height);
        vbe_write(CHIMERA_VBE_INDEX_X_OFFSET, 0u);
        vbe_write(CHIMERA_VBE_INDEX_Y_OFFSET, 0u);
        vbe_write(CHIMERA_VBE_INDEX_ENABLE,
                  static_cast<uint16_t>(CHIMERA_VBE_ENABLED | CHIMERA_VBE_LFB_ENABLED));

        const uint16_t rb_x = vbe_read(CHIMERA_VBE_INDEX_XRES);
        const uint16_t rb_y = vbe_read(CHIMERA_VBE_INDEX_YRES);
        const uint16_t rb_bpp = vbe_read(CHIMERA_VBE_INDEX_BPP);
        const uint16_t rb_en = vbe_read(CHIMERA_VBE_INDEX_ENABLE);
        if (rb_x != m.width || rb_y != m.height || rb_bpp != 32u ||
            (rb_en & CHIMERA_VBE_ENABLED) == 0u) continue;
        if (!verify_pixels(lfb, m.width, m.height, pitch)) continue;

        out->id = id;
        out->bdf = bdf;
        out->width = m.width;
        out->height = m.height;
        out->bpp = 32u;
        out->pitch = pitch;
        out->vram_bytes = static_cast<uint32_t>(vram_bytes);
        out->address = lfb;
        return 0;
    }
    return -5;
}

#else

extern "C" int chimera_bochs_vbe_probe(void) { return -1; }
extern "C" int chimera_bochs_vbe_set_mode(chimera_bochs_vbe_mode *out) {
    (void)out;
    return -1;
}

#endif
