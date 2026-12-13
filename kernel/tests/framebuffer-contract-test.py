#!/usr/bin/env python3
"""Static contract test for the native Multiboot2 framebuffer bootstrap."""
from pathlib import Path

ROOT = next(parent for parent in Path(__file__).resolve().parents
            if (parent / "kernel/build-koronos.sh").is_file())
entry = (ROOT / "kernel/arch/x86_64/entry.asm").read_text(encoding="utf-8")
renderer = (ROOT / "kernel/core/framebuffer.cpp").read_text(encoding="utf-8")
header = (ROOT / "kernel/include/chimera/framebuffer.h").read_text(encoding="utf-8")
kernel = (ROOT / "kernel/core/koronos.cpp").read_text(encoding="utf-8")
builder = (ROOT / "kernel/build-koronos.sh").read_text(encoding="utf-8")
kbuild = (ROOT / "kernel/core/Kbuild").read_text(encoding="utf-8")

required = {
    "Multiboot2 framebuffer request": "dw 5" in entry and "dd 800" in entry and "dd 600" in entry and "dd 32" in entry,
    "Multiboot2 end tag retained": "dd 8\nmb2_header_end:" in entry,
    "RGB framebuffer tag parsing": "if(type==8u)" in renderer and "kind!=1u || bpp!=32u" in renderer,
    "4 GiB identity-map bound": "0x100000000ull-addr" in renderer,
    "pitch and dimension validation": "pitch<width*4u" in renderer and "width>2048u" in renderer,
    "channel-mask validation": "fb.red_bits>8" in renderer and "fb.blue_bits>8" in renderer,
    "native splash and title rendering": "paint_splash();" in renderer and "CHIMERA II OS" in renderer,
    "native phase-label rendering": "draw_text(x,y-24u,label" in renderer,
    "kernel progress integration": "koronos_framebuffer_init(ctx->boot_info)" in kernel and "koronos_framebuffer_progress(percent, label)" in kernel,
    "manual builder includes renderer": "sources=(koronos framebuffer " in builder,
    "Kbuild links renderer": "obj-y += framebuffer.o" in kbuild,
    "public framebuffer API": "koronos_framebuffer_init" in header and "koronos_framebuffer_ready" in header and "const char *label" in header,
    "kernel includes framebuffer API": '#include "chimera/framebuffer.h"' in kernel,
}
failed = [name for name, ok in required.items() if not ok]
for name, ok in required.items():
    print(("PASS" if ok else "FAIL") + ": " + name)
if failed:
    raise SystemExit("framebuffer contract failed: " + ", ".join(failed))
print("FRAMEBUFFER_CONTRACT_OK")
