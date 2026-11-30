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
snapshot) on a Linux kernel. It does not boot the project's native Spit Fire/Koronos
microkernel: upstream documentation records that the kernel does not yet reach a
verified userspace handoff, so release of a native-kernel ISO remains blocked. Nothing
here claims otherwise — the boot menu, session and artwork are real, the microkernel is
not in the boot path.

## Environment knobs

| Variable | Meaning |
| --- | --- |
| `BUILD_ROOT` | build directory (default `live-image/.build`) |
| `OUT_DIR` | ISO output directory (default `$BUILD_ROOT/out`) |
| `JOBS` | squashfs/xz parallelism |
| `REBUILD_BASE=1` | recreate the base rootfs from scratch |


## Kernel and release provenance (2026-12-01)

This Linux live image is a separate deliverable from the native Koronos ISO:

- The build bootstraps a Debian Trixie amd64 root filesystem with `debootstrap`.
- It installs Debian's `linux-image-amd64`, `initramfs-tools`, `live-boot`, systemd, Xorg, Openbox, WebKit2GTK and the Aurora kiosk desktop from the configured Debian repositories.
- The live-image CI validates the fullscreen desktop at 1280x720 and 1920x1080, builds a hybrid BIOS/UEFI ISO, checks the embedded source/catalog bundle, and uploads the image as a CI artifact.
- The pinned upstream Linux v7.2.2 reference snapshot is commit `52c36105f76e96b638152a42e735f2e7767ed946`. It is maintained as a reproducible kernel/userspace architecture reference in the source-acquisition manifest; this builder does **not** currently compile that pinned source into the live image. The shipped Linux kernel is the Debian `linux-image-amd64` package.
- This Linux live image is not the native Koronos kernel. Do not use its successful boot or desktop tests as evidence of Koronos production acceptance.

To produce a Linux image whose kernel is itself built from the pinned v7.2.2 source, a separate reproducible kernel build/configuration and modules-install integration is still required; do not silently replace the Debian kernel package or claim the source pin was compiled.
