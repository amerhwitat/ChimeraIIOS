# Desktop reference implementation and provenance guide

This guide separates upstream architectural research from code reuse. ChimeraIIOS owns its shell implementation. Do not copy proprietary Windows/macOS source, artwork, icons, fonts, trademarks, or binary resources. Do not assume a screenshot or visual theme grants redistribution rights.

## Open-source desktop source trees

| Desktop | Upstream source | Useful subsystems |
|---|---|---|
| GNOME | https://github.com/GNOME/gnome-shell | Overview, app launch/search, notifications, shell extensions, workspace integration |
| KDE Plasma | https://github.com/KDE/plasma-workspace and https://github.com/KDE/plasma-desktop | Panels, task manager, widgets/applets, notification manager, settings modules |
| KDE KWin | https://github.com/KDE/kwin | Wayland compositor, effects, window management, display handling |
| Cinnamon | https://github.com/linuxmint/cinnamon | Traditional panel/menu, desklets, applets, window management |
| MATE | https://github.com/mate-desktop | Traditional panel, menu, session and desktop services |
| Xfce | https://gitlab.xfce.org/xfce/xfce4-panel | Panel plugins and tasklist |
| LXQt | https://github.com/lxqt/lxqt-panel | Lightweight panel, task manager and launchers |
| ReactOS | https://github.com/reactos/reactos | Open-source Windows-compatible OS architecture; not Microsoft Windows source |
| Wine | https://gitlab.winehq.org/wine/wine | Win32 API compatibility and application execution, not Windows shell source |

Project licences vary by component and version. Audit each file, dependency, artwork and binary separately before integration. Debian's desktop overview is useful for understanding complete desktop bundles and their component boundaries: https://wiki.debian.org/DesktopEnvironment.

## Proprietary desktop families

### Windows 95 / 98 / 2000 / Vista / 7 / 8 / 10 / 11 / 12

Microsoft Windows shell and historical source code are proprietary and not a permissible source for copying into ChimeraIIOS. Use documented public APIs, independently written compatibility layers, clean-room specifications, and properly licensed reference materials. ReactOS and Wine are separate open-source projects; their source can be studied under their own licences, but neither is the Windows source tree. Windows 12 is not a released desktop product specification in this project; the profile is a clearly labelled concept preset.

### macOS / OS X

Aqua/Finder/Dock implementation and most macOS desktop code are proprietary. Apple's open-source Darwin components do not provide the complete Aqua desktop. Use public documentation and original design work; do not copy Apple assets or source.

## Feature decomposition for ChimeraIIOS

The implementation should be service-oriented rather than a single imitation shell:

1. Shell/compositor: windows, workspaces, taskbars/docks, input, display hotplug and transactional modesets.
2. Desktop portals: open/save dialogs, URI handlers, screenshot/screen-share permissions, notifications and clipboard.
3. Session services: login/lock/logout, startup applications, power, user sessions and policy.
4. System services: process/service manager, metrics, update/rollback, backup, storage, device management.
5. Device services: network, audio, display, USB, Bluetooth, printers, cameras and power/thermal sensors.
6. Applications: browser, terminal/shell, files, settings, package manager, accessibility and communication.

Each UI control must call a real provider, show provider identity and freshness, enforce user permissions, and display "unavailable" when the native service is absent. Browser-only preview values must never be presented as host OS telemetry.

## Current Chimera implementation status

See `desktop/compatibility/feature-parity-catalog.json` and the Desktop Feature Center. Visual profile presets are not full implementations of Windows, macOS or GNOME/Plasma/Xfce. Native process control, device metrics, display modesetting, workspaces, notifications, clipboard history, power, update, backup and identity services remain separate native release gates.

## Browser policy

The browser launcher catalogue is in `desktop/browsers/registry.json`. Firefox is the preferred default candidate. Launch only an installed, verified binary through the privileged native bridge; do not invoke a shell with untrusted text. Keep browser sandboxing, profile storage, certificate trust, updates and download permissions as independent security requirements.

## Clean-room and provenance

- Record upstream URL, exact commit/tag, file path, licence, copyright notices and any local modifications for every source consulted.
- Prefer interface/behaviour notes and independently authored tests over copying implementation.
- Preserve GPL/LGPL/BSD notices and source-offer obligations if any upstream component is intentionally incorporated.
- Never import proprietary Microsoft/Apple source, binaries, icons, wallpapers, fonts or leaked code.
- Use the W2K-ASM reference only for general system-service dispatch, trap-frame and context-switch invariants; implement those concepts independently in Koronos.
