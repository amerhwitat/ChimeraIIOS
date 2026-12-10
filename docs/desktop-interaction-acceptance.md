# Desktop interaction and display acceptance contract

This is a shared implementation/acceptance contract for Aurora, Marine, FreeXP, FreeWin11, and the legacy Windows-inspired profiles. It is not a claim that every native desktop target currently passes.

## Boot and display

- Prefer 800x600 SVGA at boot; try higher firmware-supported modes only after SVGA is established.
- Keep verbose kernel/service diagnostics available on serial and in the recovery console.
- Stage Init.mp4 for runtime playback. GRUB/firmware paths that cannot decode MP4 use the generated contiguous 800x600 PNG sequence.
- If graphics initialization fails, continue through serial/text mode without blocking Live, Installer, or Recovery.

## Window and desktop behavior

- Every window and desktop surface whose content exceeds the viewport exposes vertical and/or horizontal scrollbars as needed.
- Scrollbars must not cover window controls, taskbars, or resize handles.
- Single click selects/activates controls; double click opens desktop icons and shortcuts; triple click selects a logical text line or performs the documented control-specific action. Timing thresholds must be configurable and keyboard activation remains available.
- Desktop icon click timing is configurable through `aurora.doubleClickMs` (150–1000 ms; default 280 ms) and click-position tolerance through `aurora.doubleClickDistancePx` (2–16 px; default 6 px). These are user preferences; they do not alter native input-driver timing.
- Desktop icons and shortcuts support drag/drop within the desktop and from application windows, with persistent position metadata.
- Ctrl+mouse-wheel and keyboard accessibility controls change icon size.
- Large and small icon views use distinct, validated raster/vector sizes; scaling must preserve aspect ratio, alpha, and crisp edges. Application/options icons must map to the correct action and accessible label.
- Window opacity and visibility changes must remain reversible and must not make controls inaccessible.
- Arabic/English text must use UTF-8, shaping and BiDi before RTL is marked accepted.

## Mobile maintenance GUI safety

- Device discovery is read-only by default and reports serial, product/model, OS version and boot mode when available.
- Firmware is accepted only when the device product matches, SHA-256 matches, and detached signature verifies against an OEM public key fingerprint explicitly pinned by the operator.
- Flash is enabled only for a device already unlocked through the OEM's official procedure. No OEM authorization, bootloader, Verified Boot or FRP bypass is implemented.
- Exclude bootloader, vbmeta, FRP, persist, modem, userdata and arbitrary partitions from the generic flash allowlist.
- Explain data-loss risk; use supported OEM OTA/data migration for contact and app preservation. Raw partition flashing is not promised to retain app-private data.

## Evidence gates

For each desktop profile and each OS, capture:
1. Boot mode, actual framebuffer resolution and serial log.
2. A real desktop screenshot, not a browser preview.
3. Window overflow tests in both axes.
4. Single/double/triple click and keyboard activation tests.
5. Large/small/resized icon pixel-size and mapping tests.
6. Drag/drop and persisted shortcut-position tests.
7. RTL shaping/BiDi test with mixed Arabic, Latin, punctuation and numerals.
8. Reboot persistence and recovery fallback.

LinuxKoronos remains a Linux-hosted process adapter. This contract does not turn it into a freestanding Koronos kernel or native compositor.

## Windows 2000 shell reference notes

The supplied W2K-ASM PDF was reviewed as a behavioral reference, not copied as source code. Its VFLAT.ASM notes list multiple SVGA/VGA modes including 800x600; its shell drag/drop notes describe taskbar hover-to-switch and Start-button shortcut creation. Implement these behaviors with original Koronos code and documented interfaces; do not import proprietary Windows implementation code.
