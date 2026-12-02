# Shared six-profile desktop preview

Open `/desktop/web-shell/` from a static server. The selector provides six named visual profiles matching the supplied reference: ChimeraIIOS, OctavianOS, Aurora, Koronos, Nova and Mobile OS.

## Included preview behavior

- Per-profile identity, icon, accent and responsive layout.
- Vertical left/right taskbar profiles and a compact mobile dock.
- Application launcher, desktop shortcuts and taskbar window switching.
- Movable/resizable application windows with minimize and close controls.
- Drag-and-drop shortcuts, persisted shortcut ordering and launcher-to-desktop copying.
- Opacity, icon zoom, interface direction and wallpaper-gradient controls.
- Clock gadget, keyboard zoom and UTF-8/automatic text direction metadata.

## Native integration status

This is a browser preview, not a native compositor or production desktop. The preview does not provide native GPU/3D rendering, process management, filesystem access, a shell, browser package, VoiceConnect P2P, hardware telemetry, device drivers, Arabic shaping or full Unicode BiDi processing. System Manager panels identify unavailable native services instead of simulating successful operations.

Production integration requires authenticated compositor, process, filesystem, terminal, network, VoiceConnect, telemetry and device-management service adapters. The profile switcher does not imply Windows/macOS/Linux feature parity.

## Validation

`shell.js` is checked for JavaScript syntax. `test.mjs` checks the six profile identifiers, profile persistence, shortcut collection selectors and responsive profile taskbars with Node's built-in test runner. GitHub Actions runs those source-level checks; a green source check is not native boot acceptance.
