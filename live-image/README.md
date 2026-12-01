# Live image builder

Builds a bootable, hybrid BIOS/UEFI x86_64 live ISO for this project: a Debian-based
live system whose session renders the project's own HTML desktop fullscreen (WebKit2GTK
kiosk) with the supplied artwork wired into every page's background picker.

```sh
sudo ./live-image/build.sh chimera      # -> live-image/.build/out/chimera-ii-os-live-amd64.iso
```

The script bootstraps its own base rootfs with `debootstrap`, so no Docker or
cross-toolchain is required.

## What ends up in the image

| Path | Contents |
| --- | --- |
| `/opt/aurora/desktop` | the repository's HTML desktop, patched with the wallpaper overlay |
| `/opt/aurora/wallpapers` | shipped artwork (`index.json` is the manifest) |
| `/opt/aurora/repo` | verbatim source snapshot (provenance) |
| `/usr/share/backgrounds/<edition>` | the same artwork for the openbox session |
| `/usr/local/bin/aurora-kiosk.py` | fullscreen WebKit2GTK shell |
| `/usr/local/bin/aurora-session` | session entry point (kiosk or `session=classic`) |

GRUB menu: Live desktop, Classic X session (openbox + xterm), Safe graphics
(`nomodeset`), Verbose boot, Reboot, Power off.

Console access: `Ctrl+Alt+F2`, user `live`, password `live`, passwordless `sudo`.

## Requirements (build host)

`debootstrap xorriso squashfs-tools grub-pc-bin grub-efi-amd64-bin mtools dosfstools imagemagick python3`

Run as root (the script re-executes itself with `sudo` if needed).

## Honest scope

This image packages the project's **userland** (HTML desktop, catalogs, artwork, source
snapshot) on a Linux kernel. The full-ISO CI now builds this image and, when
`CHIMERA_LINUX_LIVE_ISO` is set, embeds its kernel, initrd and `filesystem.squashfs` into
the main Chimera ISO. GRUB then offers Aurora, Jasper, Gates and Classic X GUI entries;
the graphical desktop is the default when those payloads are present. The native
Koronos Live Terminal, Installer and Recovery remain separate selectable boot targets.
This hosted GUI still uses Debian Trixie and Debian's `linux-image-amd64`; it does not
claim that the native Koronos microkernel runs the Wayland compositor or desktop.

## Environment knobs

| Variable | Meaning |
| --- | --- |
| `BUILD_ROOT` | build directory (default `live-image/.build`) |
| `OUT_DIR` | ISO output directory (default `$BUILD_ROOT/out`) |
| `JOBS` | squashfs/xz parallelism |
| `REBUILD_BASE=1` | recreate the base rootfs from scratch |


## Kernel and release provenance (2026-12-01)

This Linux live image is built as a separate source artifact and embedded into the full ISO as a hosted desktop payload; it remains a separate Linux runtime from native Koronos:

- The build bootstraps a Debian Trixie amd64 root filesystem with `debootstrap`.
- It installs Debian's `linux-image-amd64`, `initramfs-tools`, `live-boot`, systemd, Xorg, Openbox, WebKit2GTK and the Aurora kiosk desktop from the configured Debian repositories.
- The live-image CI validates the fullscreen desktop at 1280x720 and 1920x1080, builds a hybrid BIOS/UEFI ISO, checks the embedded source/catalog bundle, and uploads the image as a CI artifact.
- The pinned upstream Linux v7.2.2 reference snapshot is commit `52c36105f76e96b638152a42e735f2e7767ed946`. It is maintained as a reproducible kernel/userspace architecture reference in the source-acquisition manifest; this builder does **not** currently compile that pinned source into the live image. The shipped Linux kernel is the Debian `linux-image-amd64` package.
- This Linux live image is not the native Koronos kernel. Do not use its successful boot or desktop tests as evidence of Koronos production acceptance.

To produce a Linux image whose kernel is itself built from the pinned v7.2.2 source, a separate reproducible kernel build/configuration and modules-install integration is still required; do not silently replace the Debian kernel package or claim the source pin was compiled.
