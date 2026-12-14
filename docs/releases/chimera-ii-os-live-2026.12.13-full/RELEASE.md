# Chimera II OS — 2026.12.13 full CI image candidate

Verified CI-built full image, **not a production release**. The ISO was mastered
by the `Build Chimera II Full ISO` workflow; all hashes below were re-checked on
the downloaded artifact, not copied from the build log.

## Artifact

| Field | Value |
| --- | --- |
| Distribution file | `chimera-ii-os.iso.zst` |
| Compressed bytes | 779,173,585 |
| Compressed SHA-256 | `1d67789e8230d3418f4f60a2009c058842cca138585fd827676e5552789526a2` |
| Decompressed file | `chimera-ii-os.iso` |
| Decompressed bytes | 2,074,578,944 |
| Decompressed SHA-256 | `40cf056bd04b6e09d3eb120bc8afcb00ff7003b83d58829c392b699946fbd5a2` |
| Firmware | BIOS + UEFI (El Torito, hybrid protective-MBR + GPT + APM, GRUB2) |
| Kernel | Freestanding Koronos ELF64 (no Linux kernel in the boot path) |
| Volume ID | `CHIMERA_II_OS` |

The raw ISO is distributed as Zstandard-compressed `.iso.zst` because it exceeds
GitHub's 2 GiB per-asset limit.

```sh
zstd -d chimera-ii-os.iso.zst -o chimera-ii-os.iso
sha256sum -c chimera-ii-os.iso.zst.sha256
sha256sum -c chimera-ii-os.iso.sha256
```

## Source and build

| Field | Value |
| --- | --- |
| Repository | `amerhwitat/ChimeraIIOS` |
| Branch | `native-net-e1000-virtio-gate-20261208` |
| Commit | `bc97648aa07e85829b3e0e9e59cc265d8da788b8` |
| Workflow run | [49075649484](https://github.com/amerhwitat/ChimeraIIOS/actions/runs/49075649484) |
| Job | `build` — success |
| Host | GitHub-hosted `ubuntu-24.04`, xorriso/GRUB mastering |
| Candidate release | [iso-bc97648aa07e](https://github.com/amerhwitat/ChimeraIIOS/releases/tag/iso-bc97648aa07e) (prerelease) |

## Evidence from this run

| Gate | Result | Evidence |
| --- | --- | --- |
| ISO composition (Rock Ridge + Joliet) | PASS | workflow step 7 |
| Embedded payload check | PASS | Koronos, Live, Recovery, Installer and offline Aurora artwork present |
| Boot record inspection | PASS | El Torito + protective MBR + GPT + APM |
| QEMU headless boot smoke test | PASS | reached x86 entry, long mode, Koronos handoff and post-init markers (ELBC) |
| Live target ring-3 probe | PASS | kernel-verified resident PID 1, CPL3 syscall, matching nonzero PID |
| Installer target ring-3 probe | PASS | same ordered kernel-ready → CPL3 → PID gate |
| Recovery target ring-3 probe | PASS | same ordered kernel-ready → CPL3 → PID gate |
| Independent artifact re-check | PASS | release assets re-downloaded; `zstd -t`, compressed and decompressed SHA-256 match, trace verifier `PASS` for all three targets |

Target-init probe hashes recorded by the build:

| Target | Target-init ELF SHA-256 | Manifest state |
| --- | --- | --- |
| Live | `a5fcfb66eae1063d5c14e6aa8f762342cdba33f64fec012925ba2a0d2f1eb1c7` | `production_ready=false`, `payload_kind=ring3-readiness-probe` |
| Installer | `80a2197404e68052cb17a863ea2c73da0b8d83512daa9e91e560c99bc7146611` | `production_ready=false`, `payload_kind=ring3-readiness-probe` |
| Recovery | `2028d5906fe954706367d9ae5d989fb548a461c688560989efce24e037332445` | `production_ready=false`, `payload_kind=ring3-readiness-probe` |

## Boot paths (read this before reporting a "stuck" live boot)

This image carries two different live tracks and they are not interchangeable:

1. **Koronos native track** (`Live Aurora / Koronos` and `Normal Boot` GRUB
   entries). This boots the freestanding Koronos ELF64 kernel and the
   `target-init-live.elf` ring-3 probe. That probe is deliberately a **text
   console REPL**; it prints `koronos:/#` and blocks waiting for console input.
   It has no framebuffer, compositor, or Aurora desktop, so it is expected to
   sit at the `koronos:/#` prompt. This is an acceptance probe, not a usable
   graphical session.
2. **Aurora graphical live track** (`live-image/build.sh`, workflow
   `Chimera II OS live ISO and fullscreen desktop validation`). This is a
   Debian/Ubuntu live rootfs with a real Linux kernel, Xorg/Openbox and the
   Aurora kiosk desktop (WebKit2GTK). It boots to a fullscreen graphical
   desktop and is the track to use when a GUI is required. It is Linux-based,
   not a native Koronos kernel/userspace release.

If a boot lands on `koronos:/#`, that is the native probe reaching its prompt,
not a hang in the Aurora desktop. Use the Aurora graphical live ISO for a GUI.

## Honest limits

- **Production acceptance remains blocked.** There is no signed
  `production-acceptance.json` and no six authenticated traces bound to one ISO
  by a release signer. CI reported
  `Production certification evidence is absent; release publication remains blocked.`
- The ring-3 probes prove ordered kernel-ready → CPL3 syscall → resident PID 1
  readiness. They are not full userspace, installed-disk or SMP acceptance.
- The QEMU smoke test exercises BIOS entry markers; no UEFI/OVMF, physical
  hardware, or installed-disk boot was run for this artifact.
- Live is a ring-3 text console. Aurora ships as an offline HTML shell, not a
  syscall-backed native compositor.
- The separate canonical comprehensive builder (13.7 GB Docker-rootfs image)
  did not complete; this candidate comes only from the validated `build` job.
- No physical hardware testing was performed.
