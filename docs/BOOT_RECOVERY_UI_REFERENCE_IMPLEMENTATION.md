# Koronos boot and recovery UI reference implementation

The GRUB 2 menu now uses a theme file matching the supplied reference layout: dark Aurora artwork, compact title/header, highlighted selected target, SVGA-first 1024x768 mode with 800x600 fallback, and an 8-second automatic boot timeout. The primary menu labels expose Live desktop, Installer, Recovery terminal and Diagnostics. Additional existing boot entries remain available below these primary targets.

The Jasper recovery menu uses a matching recovery theme. The recovery shell adds compact status/process/memory/device views and command aliases for ps, top, free, uname, df, nodes, echo, cat, kill, iconsize and rtl. Firmware flashing is deliberately disabled without a verified signed update/rollback backend. The desktop command does not claim a native compositor handoff.

Static source-contract tests run in the boot-matrix workflow. These tests do not prove that the final ISO renders the theme or that the recovery shell executes in a real VM. Native Koronos recovery remains a separate ring-3 target and is not yet a complete production terminal/compositor.
