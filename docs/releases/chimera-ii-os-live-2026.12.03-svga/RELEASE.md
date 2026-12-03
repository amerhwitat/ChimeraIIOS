# Chimera II OS — 2026.12.03 SVGA desktop-slice candidate

Verified candidate image, not a production release. Live is an interactive
ring-3 text console; it does not yet provide a native Koronos compositor.

## Artifact

| Field | Value |
| --- | --- |
| File | `chimera-ii-os.iso` |
| Bytes | 1,079,154,688 |
| SHA-256 | `77e77ad19d40edf7be017797eea95a540b40f4216c9b806dc925c398932bfc8a` |
| Firmware | BIOS + UEFI (El Torito, hybrid GPT/APM, Multiboot2) |
| Kernel | Freestanding Koronos ELF64 (no Linux kernel in the boot path) |
| Menu timeout | 300 s (120 s in sub-menus) |

## What changed in this candidate

- Boot menu now prefers an 800x600 SVGA graphical terminal, loads a staged
  GRUB unicode font, and keeps serial output plus a VGA text-console fallback.
- `Init.mp4` has a 12-frame 800x600 fallback sequence staged at
  `/boot/visual/init-frames` for firmware that cannot play the video.
- All boot gates wait for the `CHIMERA_MENU_READY` marker before injecting
  menu keys, so the artwork/intro phase cannot consume or queue them.
- Aurora web desktop: single/double/triple-click icon semantics, Large /
  Medium / Small icon views (Ctrl+Shift+1/2/3), vertical/horizontal scrollbars
  for overflowing windows and desktops, selectable vertical taskbar.

## Retained runtime evidence (all bound to the SHA-256 above)

| Gate | Result | Evidence |
| --- | --- | --- |
| CTest suite | 61/61 PASS | build log in evidence bundle |
| Live console regression | PASS | prompt, `help`, `echo second`, 5 s idle at 6.0% host CPU, `pid 1` |
| Six-case matrix | 6/6 PASS | BIOS+UEFI x Live/Installer/Recovery serial traces |
| Native install-stack chain | 4/4 PASS | installer -> installed -> recovery -> verify on one virtio-blk disk |
| Screenshots | PASS | 800x600 SVGA menu, 720x400 Live console + help |

## Honest limits

- Production acceptance remains **blocked**: there is no signed
  `production-acceptance.json` and no six authenticated traces bound to one
  ISO by a release signer.
- Live is a text console; desktops ship as the Aurora HTML shell, not as a
  syscall-backed native compositor.
- The classic `Install` menu entry is a contract-checked environment. Disk
  writes are demonstrated by the native install-stack entries (indexes 12-15).
- UEFI results come from OVMF QEMU, not from physical hardware.
