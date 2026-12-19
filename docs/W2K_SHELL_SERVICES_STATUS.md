# W2K shell-services implementation status

This document records what is implemented by the follow-on shell-services change and, importantly, what the current architecture does not yet support.

## Shared portable services

- ChangeBroker: bounded event queues keyed by an opaque session identifier. A client can poll only its session queue. This is an in-process service; it is not yet a cross-process IPC daemon or durable event journal.
- QueryProvider / FilesystemQueryProvider: case-insensitive, bounded recursive name search over the read-only filesystem namespace. Traversal is depth- and result-limited and uses the provider's symlink/traversal protections.
- evaluate_drop: rejects cross-session, missing, symlink, and invalid-target drops; distinguishes an explicit desktop shortcut from a writable move.
- TaskbarHoverActivator: dwell-time state machine; the GTK Start target uses a 500 ms hover dwell.
- choose_display_mode: selects a preferred mode, then 800x600, then the smallest available mode. It is a tested policy helper, not a physical mode-setting driver.

## Desktop integration

### ChimeraIIOS and OctavianOS

The GTK4 host shell now:
- Searches names recursively in the user's home directory.
- Watches the home directory with GIO file monitoring and records events in a per-process session queue.
- Opens the Start menu after a 500 ms hover dwell where the Start/taskbar UI is present.
- Supports dragging app cards to a shortcut drop area. It validates the offer and creates a non-overwriting .desktop shortcut in an existing, non-symlink Desktop directory under the user's home. If the safe Desktop target is unavailable or the shortcut already exists, it keeps a session-only shortcut instead.
- Chooses an 800x600 application-window size when the current monitor is smaller than the preferred 1280x800 workspace.

These GTK shells are Linux-hosted user-space applications. They are not the freestanding Koronos compositor and do not claim native window-server acceptance.

### LinuxKoronos

The koronos-fs command now supports bounded --query searches and the Tk host console exposes a search field. LinuxKoronos remains an ordinary Linux-hosted process adapter; it has no freestanding kernel, compositor, or native taskbar target. The shared policy services are tested, but the Tk console does not claim to implement a native desktop drag/drop compositor.

## Native kernel VFS (ChimeraIIOS)

The freestanding x86-64 kernel now has a small koronos_vfs_* facade over the validated newc initramfs namespace:
- mount the boot initramfs through the VFS facade;
- lookup, stat and read regular files;
- enumerate directory entries with bounded index-based readdir;
- retain the existing separately bounded RAM-backed /tmp.

The live/installer/recovery target launch path mounts through this facade. Host tests exercise lookup, stat, read, directory enumeration, symlink/path validation, and tmpfs separation.

This is an initramfs-backed VFS foundation, not a persistent disk filesystem. The current block-device code's superblock/marker path is a self-test; QFS inode/extents/allocation/journaling and production block-backed VFS mounts remain unimplemented. No ext4/NTFS/Btrfs support is claimed.

## Display/compositor boundary

The Multiboot2 header now requests an 800x600x32 RGB framebuffer. The kernel parses and validates the bootloader's actual framebuffer tag, maps it through the verified physical map, and exposes a clipped fill-rectangle API. If the bootloader cannot honor the request, the backend reports the actual supported RGB mode; it does not attempt unsafe VGA/VxD programming. The GTK host shell also retains an 800x600 window-size fallback. The supplied W2K VFLAT/VxD code is not used.

The freestanding kernel still lacks input-to-window routing, compositor surface protocol, focus/z-order manager, and a ring-3 desktop client ABI. The framebuffer backend is a low-level display surface, not a native compositor. These components require a separate kernel graphics/input/window-server implementation and hardware/VM acceptance; this change does not pretend otherwise.

## Validation

CI compiles the portable service tests with C++17 warnings-as-errors. The ChimeraIIOS kernel build now links the VFS facade and the initramfs host test compiles and exercises it. The PR's checks must pass before merge. ISO boot acceptance remains a separate BIOS/UEFI matrix and must be reported independently.
