# Boot Input, Display, and Media Support Audit

Status: engineering inventory for the x86-64 ISO; not a production hardware-compatibility claim.

## Verified source-level capabilities

| Area | Current source evidence | Actual scope |
|---|---|---|
| Keyboard, PS/2 | `kernel/core/console_input.cpp` polls 8042 ports 0x64/0x60 and translates a subset of set-1 make codes | Basic polled console input; no full scan-code negotiation, key-up event API, USB HID or generic desktop input stack |
| Keyboard, serial | IRQ4 handler drains COM1 receive bytes into the console ring | Source path is wired, but end-to-end command input is not accepted: full-ISO run `46605547090` reached the prompt but `help` over COM1 produced no response. Current QEMU command acceptance uses PS/2 input; COM1 is retained for output. |
| Mouse, PS/2 | `kernel/core/ps2_mouse.cpp` and `kernel/include/chimera/ps2_mouse.h` parse standard three-byte packets; `tests/kernel/ps2_mouse_test.cpp` exercises packet parsing and is compiled with C++20 warnings-as-errors in the full-ISO workflow | Parser primitive only: sync, signed deltas, Y inversion, three buttons, overflow/malformed rejection. No 8042 controller/AUX initialization, command ACK/RESEND state machine, AUX-byte polling/IRQ12, device discovery, shared event queue, pointer API or compositor integration |
| Mouse, USB | No USB host-controller + HID mouse path is accepted | Not implemented / not accepted |
| VGA text | `kernel/core/koronos.cpp` writes text cells to physical 0xB8000 | 80x25 VGA-compatible text output; no general graphics framebuffer |
| VBE/GOP framebuffer | GRUB requests `gfxmode` and `gfxpayload=keep`; EFI GRUB loads `efi_gop` | Firmware/GRUB may display its menu at a selected mode. Koronos does not yet expose a verified GOP/VBE framebuffer console or mode-setting API |
| Bochs/Cirrus SVGA | GRUB config loads `video_bochs` and `video_cirrus`; kernel has a generic display descriptor in `kernel/drivers/builtin/pc-display.cpp` | GRUB module availability is not a Koronos SVGA driver. No verified Bochs DISPI/Cirrus register driver, framebuffer modes, acceleration or runtime acceptance |
| PCI/GPU | Generic PCI class descriptors are registered by `kernel/drivers/builtin/pci-generic.cpp` | Descriptors/catalog matching only; not vendor GPU initialization or DRM/KMS |
| VirtIO | `kernel/drivers/builtin/virtio.cpp` registers network and block descriptors | No accepted virtio-input or virtio-gpu implementation |
| Init.mp4 | Canonical asset exists at `desktop/aurora/assets/Init.mp4`; `desktop/aurora/aurora-init-splash.sh` attempts mpv then ffplay | Optional userspace splash after Aurora desktop startup; not a GRUB/Koronos boot-stage decoder or guaranteed playback |
| GUI boot targets | Main GRUB config conditionally exposes Linux live desktop entries when kernel, initrd and SquashFS are staged | Hosted Debian live desktop, not a native Koronos compositor/session |

## Important boot and input limitations

- PS/2 keyboard input is polling-based and deliberately leaves IRQ1 masked. It does not provide USB HID, Bluetooth HID, hot-plug enumeration, arbitrary layouts, complete modifier/lock state, function/navigation-key events, or a generic input event ABI.
- COM1 receive is not end-to-end accepted yet. Do not claim serial keyboard command support until a full-ISO UART input round trip passes independently of the PS/2 keyboard path.
- The PS/2 mouse parser is a tested byte-stream decoder, not a hardware driver. It cannot receive mouse bytes until a controller/AUX transport is implemented and wired to a consumer.
- The native console read path blocks while polling the keyboard and serial input ring. It is not a window-system input subsystem.
- The native display path is VGA text output. GRUB's VBE/GOP graphics do not prove that Koronos owns or can render to that framebuffer after handoff.
- Generic PCI descriptors and compatibility catalog entries must not be described as functional hardware drivers unless a matched device is initialized and an end-to-end operation is tested.
- The MP4 file is not a bootloader-native media format. GRUB does not decode it. The Aurora splash script starts mpv/ffplay only in a Linux/Aurora userspace with the corresponding player installed.

## Required implementation sequence

1. **Input discovery and transport**
   - Implement bounded 8042 controller self-test/configuration, disable ports during setup, flush stale output, enable AUX, reset/identify the mouse, negotiate packet format and enable streaming. Handle ACK/RESEND/timeouts and preserve keyboard bytes while routing AUX-tagged bytes.
   - Add a PS/2 controller state machine and IRQ12/polling transport with explicit ownership/locking; do not issue controller commands concurrently from unrelated contexts.
   - Add key-down/up and mouse motion/button records to one bounded timestamped event queue, with overflow accounting and consumer wakeup semantics.
   - Enumerate PCI, ACPI, USB xHCI/EHCI/UHCI and virtio input devices. Implement USB HID boot-protocol keyboard/mouse first, then report descriptors and hot-plug.
   - Add virtio-input only after queue/interrupt/DMA contracts exist. Normalize every source to the same input-event API.
2. **Display discovery and safe output**
   - Preserve VGA text as the guaranteed fallback.
   - Parse Multiboot2 framebuffer tags and UEFI GOP information with bounds, pitch, pixel-format and memory-map validation.
   - Add a linear framebuffer renderer and mode diagnostics before device-specific acceleration.
   - Implement Bochs DISPI and Cirrus GD54xx as separately identified emulated adapters; probe PCI IDs and register capabilities, never infer support from GRUB module names.
   - Add QEMU/Bochs tests for text fallback, framebuffer geometry, pixel writes, panic output and mode loss.
3. **Desktop graphics**
   - Add a native display server/compositor only after framebuffer ownership, memory mapping, normalized input events, timers, fonts, window surfaces and process lifecycle are usable.
   - Keep hosted Debian desktop entries labelled as a separate Linux live environment until a native Koronos compositor/session is built and accepted.
4. **Boot artwork and video**
   - Stage Init.mp4 with checksum and provenance. Launch only after a supported userspace media stack, display, audio policy and mpv/ffplay decoder are ready.
   - Treat media as optional; missing codecs, display or audio must never block Live, Recovery or Installer.
   - Verify actual playback with bounded QEMU recording/frame checks; file presence or a log line is not playback evidence.
5. **Target selection and recovery**
   - Keep explicit GRUB choices for GUI, native terminal, Installer and Recovery, with serial and text-console fallbacks.
   - Add independent QEMU tests for keyboard/mouse events, VGA text, VBE/GOP framebuffer, Bochs/Cirrus modes, Linux desktop, native console, Recovery and Installer.
   - Installer and Recovery must retain fail-closed storage behavior until disk/VFS postconditions are implemented.

## Reference and provenance rules

- Windows 2000 assembly notes are historical architecture material for interrupt/trap frames, dispatch and context ownership; reimplement concepts clean-room and do not copy proprietary code.
- Linux v7.2.2 is pinned at commit `52c36105f76e96b638152a42e735f2e7767ed946` as a reproducible GPL-2.0-only reference. Relevant areas include `drivers/input/serio/i8042.c`, `drivers/input/keyboard/atkbd.c`, `drivers/input/mouse/psmouse-base.c`, `drivers/hid/usbhid/`, `drivers/video/fbdev/vesafb.c`, `drivers/gpu/drm/`, and the TTY/scheduler paths documented in `docs/NATIVE_PTY_AND_ISA_STATUS.md`. This pin does not mean those Linux drivers are ported into Koronos.
- Preserve source/license provenance for every adapted driver. Do not import vendor binaries without redistribution rights, matching ABI, signature/hash verification and explicit install policy.

## Acceptance gates (must be evidence-backed)

- PS/2 keyboard: key-down/up, modifiers, line editing, repeat and recovery-console command round trip.
- Serial keyboard: command round trip independent of PS/2.
- PS/2 mouse: controller/AUX initialization, device ACK/ID, packet stream, normalized motion/button events, and QEMU/Bochs command or UI interaction.
- USB HID: enumerate, move/type, click, unplug/replug and deliver normalized events.
- VGA text: visible prompt and scroll under BIOS and UEFI.
- GOP/VBE framebuffer: validated geometry and rendered test pattern after Koronos takes ownership.
- Bochs/Cirrus SVGA: device ID match, register probe, framebuffer write/readback and reboot-safe fallback.
- Init.mp4: decoder starts, frames advance on selected display, bounded playback completes or times out without blocking boot; test separately from still artwork.
- Desktop: selected target reaches a usable native session and accepts pointer and keyboard input.
- Recovery/Installer: interactive keyboard path survives absent disks and never performs unverified writes; real install/rollback tests must verify persistent postconditions.

No item above is production-certified solely by this document.
