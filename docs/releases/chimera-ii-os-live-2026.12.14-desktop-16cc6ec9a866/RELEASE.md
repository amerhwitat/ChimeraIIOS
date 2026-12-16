# Chimera II OS — Aurora graphical live ISO (2026.12.14)

Software-emulation verification record for the Linux-based Aurora live desktop
image. This is **not** a native Koronos production release and makes no
physical-hardware acceptance claim.

## Artifact

| Field | Value |
| --- | --- |
| Release | `chimera-ii-os-live-2026.12.14-desktop-16cc6ec9a866` |
| Asset | `chimera-ii-os-live-amd64.iso` |
| Bytes | 496,812,032 |
| SHA-256 | `1ab9b4e061025a03a39f039f2b20b58e132b5676bc7fdd9521baaab1ca0c6920` |
| Source commit | `16cc6ec9a866e170f02e76e27905d1126b254f41` |
| Firmware | BIOS + UEFI (GRUB2 hybrid ISO) |
| Kernel | Linux (Debian trixie live rootfs), not the Koronos microkernel |

The asset was re-downloaded and its SHA-256 recomputed locally; it matches the
published `chimera-ii-os-live-amd64.iso.sha256`.

## Graphical boot evidence

Booted with QEMU 10.2.50, `-machine q35`, BIOS, 2048 MiB, `-display none` plus
monitor `screendump`, and the default `Live desktop` GRUB entry selected with
Enter at t=15 s.

| t | Observation |
| --- | --- |
| 120 s | 1280x800 mode set, framebuffer still blank |
| 200 s | kiosk window mapped, page background only |
| 280 s | Aurora desktop fully painted (menu bar, panels, widget grid) |
| 340 s | identical frame — idle desktop, not a boot loop |

OCR of the t=280 s framebuffer (QEMU screendump, PPM converted to PNG without
pixel edits, attached to the release as
`aurora-desktop-qemu-bios-1280x800.png`):

```
Aurora  Files  Terminal  VoiceConne  Network  Applications  Settings  System
Panel  File  Edit  View  Media  Deck  App Center  Package Manager
Drivers & Hardware  ISA Explorer  Aurora Terminals  Go  Window  Help
Processor  Profiles  Wallpaper  Library  System KPIs
Desktop Feature Center offline  Local time 10:20
Command & ISA Catalog  Network & NIC
Dec 14, 2026, 10:20:43 AM  Weather  Choose location to request local forecast
```

Machine-readable copy: `GUI-BOOT-EVIDENCE.txt` (also attached to the release).

## Why a console boot can look "stuck"

The **native Koronos** track (`boot/iso/grub.cfg`, `Live Aurora / Koronos`
entry) boots the freestanding Koronos kernel plus `target-init-live.elf`. That
payload is deliberately a ring-3 **text** console probe: it prints
`koronos:/#` and waits for input, with no framebuffer, compositor or desktop.
Seeing `koronos:/#` is the probe reaching its prompt, not the Aurora desktop
hanging.

Use this Aurora live ISO when a graphical session is required. The two tracks
are built by different workflows and carry different acceptance claims.

## Honest limits

- Software emulation only (TCG). No physical hardware, GPU acceleration, audio,
  network, installed-disk, suspend/resume or two-peer testing.
- The Aurora kiosk needed about 280 s to paint under TCG; no timing claim is
  made for real hardware.
- This image runs a Linux kernel and a Debian live rootfs. The native Koronos
  kernel/userspace remains a separate track with its own acceptance gates.
- Third-party catalog entries bundled for offline discovery are **not** claims
  of installation or compatibility.
