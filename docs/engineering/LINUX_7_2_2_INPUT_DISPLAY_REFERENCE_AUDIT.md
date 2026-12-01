# Linux 7.2.2 input/display source-reference audit for Koronos

**Reference revision:** Linux v7.2.2, commit `52c36105f76e96b638152a42e735f2e7767ed946` (stable release commit dated 2026-08-28). The source was inspected at this exact revision. This is a clean-room design reference; do not copy Linux GPL implementation into Koronos.

## Scope and evidence boundary

This note records subsystem responsibilities and implementation invariants visible in the pinned upstream tree. It is not evidence that Koronos implements those subsystems. Existing Koronos support remains the partial polled PS/2 set-1 keyboard plus serial input described in `docs/BOOT_INPUT_DISPLAY_MEDIA_SUPPORT.md`.

## Input source map

| Upstream path | Responsibilities to study | Koronos work derived from the architecture |
|---|---|---|
| `drivers/input/serio/i8042.c` | 8042 controller discovery, command/status protocol, IRQ routing, AUX-vs-keyboard byte demultiplexing, reset/probe and suspend handling | Controller state machine; bounded status polling/timeouts; IRQ1/IRQ12; distinguish keyboard and mouse streams; controller self-test and device reset; avoid blocking console polling |
| `drivers/input/serio/libps2.c` | PS/2 command/ACK/RESEND sequencing, retries and response collection | Reusable command transaction engine with timeout, retry cap and serialized controller access |
| `drivers/input/serio/serio.c` | Bus/port abstraction and device/driver matching | Small Koronos input-bus abstraction; controller port lifecycle; attach/detach and device identity |
| `drivers/input/keyboard/atkbd.c` | AT/PS2 keyboard protocol negotiation, scan-set translation, key state and keymap handling | Full set-1/set-2 decoder, make/break state, E0/E1 prefixes, modifiers, repeat, layout-independent keycodes |
| `drivers/input/mouse/psmouse-base.c` | PS/2 mouse protocol negotiation, packet framing, resynchronization and device-specific extensions | Three/four-byte packet parser first; sign/overflow handling, buttons, wheel; malformed packet recovery and packet-rate tests |
| `drivers/hid/usbhid/hid-core.c` | HID report descriptor parsing, report routing, USB transport and lifecycle | USB host-controller/enumeration prerequisite, HID descriptor/report parser, endpoint polling/interrupt transfers and unplug cleanup |
| `drivers/hid/usbhid/usbkbd.c` | Boot-protocol keyboard reports and rollover handling | USB HID boot keyboard path; modifiers, six-key array, rollover/error handling |
| `drivers/hid/usbhid/usbmouse.c` | Boot-protocol mouse reports | USB HID boot mouse path; buttons, signed relative axes, wheel and report bounds |
| `drivers/virtio/virtio_input.c` | Virtio input device config, event queue and event translation | Later-stage virtio-input transport once virtio queues/DMA/interrupts are production-capable |

Linux separates controller transport, bus/device matching, protocol drivers and the common input event model. Koronos should preserve that separation rather than expand the existing console polling routine into a monolith.

## Required Koronos event contract

Use one normalized, timestamped event stream for all transports. At minimum:

- `KEY_DOWN`, `KEY_UP`, `KEY_REPEAT`, stable hardware-independent keycode, modifier snapshot and device ID.
- `POINTER_MOVE` with relative and/or absolute coordinates, `BUTTON_DOWN/UP`, `WHEEL`, device ID.
- Device add/remove, focus/capability metadata and monotonic timestamp.
- A bounded queue with explicit overflow accounting; interrupt handlers enqueue compact events and never render or execute shell commands.
- Consumer APIs for console line discipline and compositor/window focus; no direct device-to-shell path.

PS/2 keyboard acceptance must include make/break, E0/E1, Shift/Ctrl/Alt, Caps/Num/Scroll lock, extended navigation, function keys, malformed stream recovery and IRQ load. Mouse acceptance must include packet alignment recovery, signed X/Y, overflow, buttons, wheel and simultaneous keyboard/mouse traffic.

USB HID acceptance requires USB controller discovery, bus reset, address assignment, configuration/interface/endpoint parsing, interrupt-IN transfer scheduling, boot-protocol operation, unplug/replug and malformed-descriptor rejection. A HID parser without a functioning host controller is not a working USB keyboard.

## Display source map

| Upstream path | Responsibilities to study | Koronos work derived from the architecture |
|---|---|---|
| `drivers/video/fbdev/vesafb.c` | VBE framebuffer handoff, resource bounds, mode metadata and framebuffer registration | Validate bootloader-provided framebuffer base, size, pitch, width, height, bpp and channel masks; map only memory-map-approved ranges |
| `drivers/video/fbdev/efifb.c` | UEFI framebuffer handoff and EFI mode information | Parse Multiboot2 framebuffer tag or UEFI GOP data; validate pixel format and framebuffer bounds; retain VGA text fallback |
| `drivers/gpu/drm/tiny/bochs.c` | Bochs/QEMU PCI display discovery, BAR mapping, device registers, mode setup and scanout | Separate PCI identity/BAR validation from a real Bochs DISPI driver; implement documented register sequencing, mode limits, pitch and memory-size checks |
| `drivers/virtio/virtio_input.c` | Example of virtio transport lifecycle for input | Do not confuse virtio-input with virtio-gpu; each device needs its own feature negotiation and queue contract |

Framebuffer acceptance must verify pixels actually change on screen and survive repeated fills/blits, clipping, pitch padding, channel order, bounds, and mode dimensions. A GRUB graphical menu, EFI GOP handoff, generic PCI descriptor, or QEMU display window does not prove Koronos owns a renderer. Bochs/Cirrus support must identify the PCI device and program the device, not merely reserve a BAR.

## Staged implementation and tests

1. **Common input core:** event types, bounded queue, timestamps, device IDs and host unit tests.
2. **PS/2 controller:** IRQ-safe 8042 transaction layer, keyboard/mouse demultiplexing, IRQ1/IRQ12 and timeout tests.
3. **PS/2 keyboard and mouse:** full protocol decoders; QEMU tests for key state and mouse packet movement/buttons/wheel.
4. **USB host controller:** identify supported controller (e.g. xHCI or UHCI/EHCI), enumerate devices and transfer engine; then HID boot protocol. Do not claim USB HID before this layer passes.
5. **Framebuffer handoff:** Multiboot2 and UEFI GOP parsing, memory-map checks, pixel-format validation, software renderer and screenshot/hash test.
6. **Bochs/Cirrus:** independent device driver, register-level mode set and framebuffer tests; do not imply Cirrus support from Bochs success.
7. **Compositor:** only after process, memory mapping, input focus, framebuffer, timers and damage/flush interfaces exist.
8. **Media:** only after userspace media stack; validate decoded frame counter or frame hashes changing over time. A file copied to ISO or a player command launched is not playback evidence.

Every test should produce an immutable transcript/artifact tied to the exact ISO SHA and source commit. Separate host unit tests, QEMU device tests, graphical interactive tests and production acceptance.

## W2K-ASM architectural reference

The user's W2K-ASM Notepad PDF pages 254–255 were previously inspected for the conceptual dispatcher/context-switch sequence: select a ready thread, update per-processor ownership, preserve nonvolatile registers, switch context, restore the resumed frame, lower interrupt level and handle APC delivery. These concepts can inform Koronos scheduler invariants. The proprietary Windows assembly must not be copied. A passing preemption probe is not proof of a production scheduler or complete process lifecycle.

## Acceptance status

This source audit is reference material only. It does not add a PS/2 mouse driver, USB host controller/HID stack, GOP/VBE renderer, Bochs/Cirrus driver, compositor, or media decoder. Each remains a separate implementation and runtime acceptance gate.
