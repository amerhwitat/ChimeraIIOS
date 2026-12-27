/* Bochs VBE DISPI mode-set contract for QEMU/Bochs standard VGA.
 *
 * References (clean-room implementation):
 * - QEMU docs/specs/standard-vga.rst (I/O ports 0x01CE/0x01CF, PCI BAR0 LFB)
 * - QEMU include/hw/display/bochs-vbe.h (VBE_DISPI_INDEX_*, capability bits)
 * - Bochs VBE Extensions: read the linear framebuffer address from PCI BAR0
 *   of the Bochs VGA adapter (0x1234:0x1111); never hardcode 0xE0000000 on
 *   PCI machines.
 *
 * This is a real register-level mode-set for Bochs VBE adapters only. It is
 * not a GPU driver and does not by itself establish a compositor or graphical
 * session. If the adapter/capabilities/pixel check fail, the kernel retains
 * the bootloader framebuffer or the VGA text console.
 */
#pragma once
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif

#define CHIMERA_VBE_IO_INDEX        0x01CEu
#define CHIMERA_VBE_IO_DATA         0x01CFu

#define CHIMERA_VBE_INDEX_ID        0x00u
#define CHIMERA_VBE_INDEX_XRES      0x01u
#define CHIMERA_VBE_INDEX_YRES      0x02u
#define CHIMERA_VBE_INDEX_BPP       0x03u
#define CHIMERA_VBE_INDEX_ENABLE    0x04u
#define CHIMERA_VBE_INDEX_VIRT_W    0x06u
#define CHIMERA_VBE_INDEX_VIRT_H    0x07u
#define CHIMERA_VBE_INDEX_X_OFFSET  0x08u
#define CHIMERA_VBE_INDEX_Y_OFFSET  0x09u
#define CHIMERA_VBE_INDEX_VRAM_64K  0x0Au

#define CHIMERA_VBE_ID_BASE         0xB0C0u
#define CHIMERA_VBE_ID_MASK         0xFFF0u
#define CHIMERA_VBE_DISABLED        0x0000u
#define CHIMERA_VBE_GETCAPS         0x0002u
#define CHIMERA_VBE_ENABLED         0x0001u
#define CHIMERA_VBE_LFB_ENABLED     0x0040u

#define CHIMERA_VBE_VENDOR          0x1234u
#define CHIMERA_VBE_DEVICE          0x1111u

typedef struct {
    uint16_t id;
    uint32_t bdf;
    uint32_t width;
    uint32_t height;
    uint32_t bpp;
    uint32_t pitch;
    uint32_t vram_bytes;
    uint64_t address;
} chimera_bochs_vbe_mode;

/* Returns 0 when a Bochs VBE DISPI signature is readable, -1 otherwise. */
int chimera_bochs_vbe_probe(void);

/* Programs a verified linear RGB32 mode on Bochs VBE hardware and confirms
 * the register readback plus a real framebuffer pixel write/readback probe.
 * Returns 0 on success, negative on failure; *out is only written on success. */
int chimera_bochs_vbe_set_mode(chimera_bochs_vbe_mode *out);

#ifdef __cplusplus
}
#endif
