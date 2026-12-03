# Windows NT/2000 desktop and kernel behavior: clean-room implementation map

This document translates observed Windows 2000 behavior and public interface
semantics into independently implemented features. It is not a source-code
port of proprietary Windows binaries or source. Keep provenance and licenses
for every imported dependency; do not copy code from the W2K reference PDF.

## Desktop shell feature backlog

| Area | User-visible behavior | Required implementation boundary |
|---|---|---|
| Taskbar | Start menu, running-app buttons, notification area, clock, quick launch | Shell-owned window/task model; keyboard accessible |
| Window manager | Move, resize, minimize, maximize, restore, close, z-order, focus | Compositor/window-server protocol |
| Desktop | Shortcuts, context menu, arrange/sort, drag/drop, properties | Stable shortcut IDs and MIME-safe drag payloads |
| Explorer | Tree/list/details views, address/navigation, file operations | VFS-backed file manager; transactional operations |
| Context menus | Open, create shortcut, rename, properties, eject/unmount | Capability-checked service actions |
| Display | Resolution, refresh, scaling, multiple displays | DRM/KMS or native display HAL; apply/revert transaction |
| Accessibility | High contrast, keyboard navigation, focus cues, font scaling | Theme and input service contracts |
| System tools | Task/process manager, device manager, event log, services | Privileged broker with audit trail |
| Shell integration | File associations, launch targets, environment | Per-user config database and policy |

## Window and desktop interaction requirements

- Single click selects; double click activates; triple click is reserved for
  text selection or a documented application gesture, never a second launch.
- Dragging a window title moves it; edge/corner drags resize it.
- Dragging an application/file item to the desktop creates a shortcut only
  when the source advertises a safe shortcut operation.
- Ctrl+mouse-wheel and documented keyboard shortcuts adjust icon scale.
- Horizontal and vertical scrollbars appear only when content exceeds the
  viewport; wheel routing follows pointer/focus conventions.
- Opacity and visibility are theme/window properties, with readable minimum
  contrast and reduced-transparency accessibility mode.
- Taskbars may be horizontal or vertical and persist placement per profile.
- Desktop gadgets are sandboxed widgets; location/weather require consent and
  network permission. No geolocation is inferred silently.

## W2K kernel concepts in the reference PDF

The context-switch discussion (PDF pages 256–261) informs a separate kernel
engineering track: dispatcher locks, DPC checks, time accounting, kernel
stack switching, TSS ESP0, TEB, CR3 address-space changes, LDT/I/O map state,
FPU ownership and APC delivery. These are architecture concepts, not a
complete implementation. Do not mark process isolation or preemptive
multitasking complete until ring-3 address spaces, per-process kernel stacks,
interrupt-safe scheduling, FPU/SIMD save/restore, SMP ownership and lifecycle
tests pass.

## Acceptance tests

1. Window drag/resize/focus/minimize/restore/close across two displays.
2. Desktop shortcut create/copy/move and drag-out from file manager.
3. Vertical and horizontal taskbar persistence across reboot.
4. Icon scaling via Ctrl+wheel and keyboard.
5. Context-menu unmount/eject only for optical mountpoints under /media.
6. Display-mode apply/revert after timeout to avoid black-screen lockout.
7. Process-tree termination with PID-reuse protection and protected PID 1.
8. Arabic shaping/BiDi plus mixed LTR path/command rendering.
9. Accessibility contrast and keyboard-only operation.
