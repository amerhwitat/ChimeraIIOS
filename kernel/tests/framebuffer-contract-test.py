#!/usr/bin/env python3
"""Static contract test for the native Multiboot2 framebuffer/session console."""
from pathlib import Path

ROOT = next(parent for parent in Path(__file__).resolve().parents
            if (parent / "kernel/build-koronos.sh").is_file())
entry = (ROOT / "kernel/arch/x86_64/entry.asm").read_text(encoding="utf-8")
renderer = (ROOT / "kernel/core/framebuffer.cpp").read_text(encoding="utf-8")
header = (ROOT / "kernel/include/chimera/framebuffer.h").read_text(encoding="utf-8")
kernel = (ROOT / "kernel/core/koronos.cpp").read_text(encoding="utf-8")
target = (ROOT / "kernel/core/target_launch.cpp").read_text(encoding="utf-8")
builder = (ROOT / "kernel/build-koronos.sh").read_text(encoding="utf-8")
kbuild = (ROOT / "kernel/core/Kbuild").read_text(encoding="utf-8")
modules_h = (ROOT / "kernel/include/chimera/multiboot_modules.h").read_text(encoding="utf-8")
modules_cpp = (ROOT / "kernel/core/multiboot_modules.cpp").read_text(encoding="utf-8")
media_builder = (ROOT / "tools/generate-aurora-media.sh").read_text(encoding="utf-8")
iso_builder = (ROOT / "boot/iso/build-iso.sh").read_text(encoding="utf-8")
grub = (ROOT / "boot/iso/grub.cfg").read_text(encoding="utf-8")
root_iso_builder = (ROOT / "build-chimera-iso.sh").read_text(encoding="utf-8")
artwork_manifest = (ROOT / "boot/boot-artwork-manifest.json").read_text(encoding="utf-8")

required = {
    "Multiboot2 framebuffer request": "dw 5" in entry and "dd 800" in entry and "dd 600" in entry and "dd 32" in entry,
    "Multiboot2 end tag retained": "dd 8\nmb2_header_end:" in entry,
    "RGB framebuffer tag parsing": "if(type==8u)" in renderer and "kind!=1u || bpp!=32u" in renderer,
    "4 GiB identity-map bound": "0x100000000ull-addr" in renderer,
    "pitch and dimension validation": "pitch<width*4u" in renderer and "width>2048u" in renderer,
    "channel-mask validation": "fb.red_bits>8" in renderer and "fb.blue_bits>8" in renderer,
    "native splash and title rendering": "paint_splash();" in renderer and "CHIMERA II OS" in renderer,
    "native phase-label rendering": "draw_text(x,y-24u,label" in renderer,
    "framebuffer terminal glyphs and scroll": "draw_glyph" in renderer and "console_scroll" in renderer,
    "kernel progress integration": "koronos_framebuffer_init(ctx->boot_info)" in kernel and "koronos_framebuffer_progress(percent, label)" in kernel,
    "ring-3 console output routed to framebuffer": "koronos_framebuffer_console_write(bytes, length)" in kernel,
    "live console activated only after PID1 readiness": "koronos_framebuffer_console_begin()" in target and "ready_seen=1" in target,
    "manual builder includes renderer": "sources=(koronos framebuffer " in builder,
    "Kbuild links renderer": "obj-y += framebuffer.o" in kbuild,
    "public framebuffer API": all(name in header for name in ("koronos_framebuffer_init","koronos_framebuffer_ready","koronos_framebuffer_console_begin","koronos_framebuffer_console_write")),
    "kernel includes framebuffer API": '#include "chimera/framebuffer.h"' in kernel,
    "bounded Init.frames RGB24 parser": "CHMIFR1" in renderer and "frame_bytes!=source_frame_bytes" in renderer and "module_size!=header_bytes" in renderer,
    "kernel plays boot visual module after Multiboot2 scan": "CHIMERA_MODULE_BOOT_FRAMES" in kernel and "koronos_framebuffer_play_sequence(init_frames->base, init_frames->size)" in kernel,
    "boot visual module kind classified": "CHIMERA_MODULE_BOOT_FRAMES=13" in modules_h and "return CHIMERA_MODULE_BOOT_FRAMES" in modules_cpp,
    "Init.mp4 is converted and packaged as RGB24 frames": "Init.frames.rgb" in media_builder and "package-init-frame-sequence.py" in media_builder,
    "ISO stages native Init.frames module": 'Init.frames' in iso_builder and 'VISUAL_OUT/Init.frames' in iso_builder,
    "all GRUB Koronos entries pass Init.frames": "module2 /boot/visual/Init.frames chimera-boot-frames" in grub,
    "desktop and installer rootfs receive Init.frames": "ROOTFS_DIR/usr/share/chimera/aurora/assets/Init.frames" in root_iso_builder and "ROOTFS_DIR/usr/share/chimera/installer/assets/Init.frames" in root_iso_builder,
    "every native boot namespace receives Init.frames": "ISO_DIR/boot/$stage/Init.frames" in root_iso_builder and "DIST/iso/boot/$stage/Init.frames" in iso_builder,
    "boot artwork manifest records all frame targets": all(f"/boot/{stage}/Init.frames" in artwork_manifest for stage in ("spitfire","jasper","grub","koronos")) and "/usr/share/chimera/aurora/assets/Init.frames" in artwork_manifest and "/usr/share/chimera/installer/assets/Init.frames" in artwork_manifest,
}
failed = [name for name, ok in required.items() if not ok]
for name, ok in required.items():
    print(("PASS" if ok else "FAIL") + ": " + name)
if failed:
    raise SystemExit("framebuffer/session console contract failed: " + ", ".join(failed))
print("FRAMEBUFFER_SESSION_CONSOLE_OK")
