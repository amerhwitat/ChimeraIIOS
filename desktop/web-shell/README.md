# Koronos Desktop Web Preview

This directory contains a browser-hosted desktop-shell preview for the Koronos visual profile.

## Open

Serve the repository root with any static HTTP server and open `/desktop/web-shell/`. The page is intentionally static and does not require a build step.

## Implemented in this preview

- Koronos identity, launcher, desktop shortcuts and taskbar.
- Movable application windows with minimize and close controls.
- Launcher and taskbar window switching.
- Persistent drag-and-drop: launcher applications can be copied onto the desktop, and desktop shortcuts can be reordered. Window dragging and responsive narrow-screen layout are also supported.
- Window opacity, shortcut zoom, interface direction and selectable CSS wallpaper gradients.
- Clock gadget and keyboard zoom shortcuts (Ctrl + mouse wheel, Ctrl + plus/minus).
- System Manager panels for telemetry, process management, environment variables and configuration status.

## Native integration boundary

This is **not** a native Koronos compositor, process manager, terminal, browser, file manager, VoiceConnect transport or hardware control service. The corresponding panels deliberately report when their native service is unavailable. Process termination, environment edits, registry/configuration writes, device-driver replacement and network operations are not simulated or exposed as if they succeeded.

The shell needs authenticated adapters for:
- Window/compositor and input services.
- Process enumeration and lifecycle operations.
- Read-only and privileged environment/configuration access.
- Terminal, filesystem, browser and VoiceConnect services.
- Hardware telemetry and device/driver management.

## Accessibility and internationalization

The document uses UTF-8, semantic controls, accessible labels, keyboard zoom and automatic text direction. Full Arabic shaping, Unicode Bidirectional Algorithm processing, script-aware font fallback and RTL compositor support are not implemented by this web preview.

## Validation

The repository workflow runs Node's JavaScript syntax check for `shell.js` and checks that the HTML references the stylesheet and script. This is a source sanity check, not browser or native-boot acceptance.
