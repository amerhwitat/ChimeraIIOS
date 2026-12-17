# Native graphical Live session — acceptance status (2026-12-17)

## Current implementation boundary

The framebuffer patch on this branch:
- requests an RGB framebuffer with a Multiboot2 header tag;
- parses Multiboot2 framebuffer tag type 8 into retained metadata;
- validates RGB mode, dimensions, pitch, channel masks and the current 4-GiB identity-map window;
- paints a primitive boot surface after the physical map check;
- preserves VGA/serial as a fallback.

It still does **not** implement a compositor/window manager, a native display/session daemon, a keyboard event path for a graphical session, or an Aurora process launch after PID 1 readiness. The PS/2 path is text-console input only; it is not a GUI event protocol.

## Evidence from QEMU firmware acceptance run 50085116459

The six existing cases (Live, Installer, Recovery × BIOS/UEFI) passed the kernel/PID1 handoff check. They were run headlessly with `-display none`, so they are not graphical-output or keyboard-input tests.

Observed Live traces:
- BIOS: `[GFX ] FRAMEBUFFER unavailable; retaining VGA/serial console`.
- UEFI: `[GFX ] FRAMEBUFFER graphical boot surface initialized`.
- Both: `LIVE: ring-3 text console active (no graphical session)`.

## Required implementation sequence

1. **Boot contract:** retain a copied, validated framebuffer descriptor; reserve/map the full framebuffer range before use; ensure the mapping remains valid after address-space switches; reject unsupported pixel formats and overflow safely.
2. **Rendering backend:** implement clipped pixel/rectangle operations, a bitmap/PSF font renderer, terminal cells, cursor, scrollback and redraw; keep VGA/serial output mirrored until graphical readiness is acknowledged.
3. **Input:** initialize a supported QEMU keyboard path (PS/2 first, virtio-input when present), decode scancodes, maintain modifiers, and deliver bounded events to the display service.
4. **Display/session service:** add a supervised native service with explicit STARTING/READY/FAILED states, bounded startup timeout, restart policy and health checks. Do not equate PID 1 readiness with display readiness.
5. **Aurora integration:** only launch Aurora after the display service and input backend both acknowledge readiness. On any failure, restore the text console and keep PID 1 available.
6. **QEMU acceptance:** use a graphical QEMU backend under Xvfb (or an equivalent virtual display), capture a screenshot and assert non-background pixels; inject keyboard input through QMP and assert the event reaches the session; force service startup failure and assert text fallback; run BIOS and UEFI separately. Preserve serial, debugcon, QMP and screenshots.

## CI/release gate

PR #435 must remain unmerged as a completed graphical-session fix until the above runtime features and tests pass. The current headless six-case boot matrix is useful firmware/PID1 smoke evidence only. A passing kernel compile or ISO creation is not sufficient evidence for Aurora desktop readiness.
