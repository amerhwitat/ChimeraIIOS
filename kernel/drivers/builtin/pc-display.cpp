#include "chimera/driver.h"
#include "chimera/device.h"
#include "chimera/display.h"
#include "chimera/bochs_vbe.h"

/*
 * Firmware/Bochs-VBE fallback for PCI VGA-compatible display controllers.
 * This does not program arbitrary GPUs: it binds Bochs VBE only when the
 * DISPI signature is readable and a validated linear framebuffer is active.
 * Other display-class PCI devices bind only when boot-provided framebuffer
 * info exists. The text console remains the fallback.
 */
static int probe_firmware_framebuffer(const void *opaque) {
    const auto *device = static_cast<const chimera_device *>(opaque);
    if (!device || device->bus != CHM_BUS_PCI || device->class_code != 0x03u)
        return -1;
    if (device->subclass != 0x00u && device->subclass != 0x80u)
        return -1;
    const koronos_display_info *fb = koronos_display_get_info();
    if (!fb || !fb->ready || !fb->framebuffer_physical || fb->width < 320u ||
        fb->height < 200u || fb->bpp != 32u)
        return -1;
    return 0;
}

static int probe_bochs_vbe(const void *opaque) {
    const auto *device = static_cast<const chimera_device *>(opaque);
    if (!device || device->bus != CHM_BUS_PCI || device->class_code != 0x03u)
        return -1;
    if (device->vendor_id != CHIMERA_VBE_VENDOR ||
        device->device_id != CHIMERA_VBE_DEVICE)
        return -1;
    if (chimera_bochs_vbe_probe() != 0) return -1;
    const koronos_display_info *fb = koronos_display_get_info();
    if (!fb || !fb->ready || fb->bpp != 32u || fb->width < 320u || fb->height < 200u)
        return -1;
    return 0;
}

static const chimera_driver_descriptor bochs{
    KORONOS_DRIVER_ABI, CHM_BUS_PCI, CHM_DRV_DISPLAY, 0,
    CHIMERA_VBE_VENDOR, CHIMERA_VBE_DEVICE, 0,
    "bochs-vbe-dispi", "kernel", "1",
    0x03, 0, 0, 0, "builtin", probe_bochs_vbe
};

static const chimera_driver_descriptor vga{
    KORONOS_DRIVER_ABI, CHM_BUS_PCI, CHM_DRV_DISPLAY, 0,
    0xFFFF, 0xFFFF, 0, "firmware-framebuffer-vga", "bootloader-framebuffer", "1",
    0x03, 0, 0, 0, "builtin", probe_firmware_framebuffer
};

extern "C" void chimera_register_display_drivers(){
    chimera_driver_register(&bochs);
    chimera_driver_register(&vga);
}
