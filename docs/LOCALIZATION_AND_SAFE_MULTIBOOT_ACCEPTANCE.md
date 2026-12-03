# Arabic/English localization and safe multi-boot installer acceptance

This contract is shared by the ChimeraIIOS, OctavianOS and LinuxKoronos integration branches. The JSON catalogs are the initial UI string source; they do not by themselves prove that every UI has been localized.

## Localization requirements
- English and Arabic are selectable in installer and desktop GUI at first launch and at any time from Settings/taskbar.
- Apply correct RTL layout for Arabic, including mirrored navigation, alignment, bidirectional text isolation for paths, MAC addresses, IP addresses, UUIDs and command output.
- Keep numbers and technical identifiers readable; do not reverse filesystem paths or shell commands.
- Provide Arabic and English keyboard layouts with a taskbar input indicator and a documented shortcut. Switching input layout must not implicitly change display language.
- Package only redistributable fonts with recorded upstream source, version and license. Preferred families: Noto Sans Arabic, Noto Naskh Arabic, Amiri, Noto Sans, Noto Serif and DejaVu Sans. Include fontconfig fallback and Arabic shaping/bidi support (HarfBuzz/FriBidi where the selected UI stack supports them).
- Every installer/desktop string must have a translation or an explicit English fallback. Verify glyph coverage and shaping in boot menu, installer, recovery terminal and each desktop.

## Installer workflow
1. Firmware and hardware inventory; identify disks, controllers, NICs and boot mode.
2. Network screen first: choose NIC; DHCP, static IPv4/IPv6, DNS, hostname, Wi-Fi when supported, or explicit offline mode; verify link and connectivity.
3. Installation source and repository validation.
4. Edition, language, keyboard and accessibility.
5. Enumerate physical disks with model, serial, capacity, transport, HDD/SSD/NVMe type, SMART health when available, partition table, filesystem, mount/boot flags, encryption and existing OS/boot-manager detection.
6. Offer install-to-free-space/alongside, manual partitioning, single-OS, dual-boot and multi-boot. Preserve existing EFI System Partitions and boot entries by default. Never overwrite an existing boot manager without explicit user selection and confirmation.
7. Partition create/delete/resize operations are previewed first. Formatting is available only for filesystems whose tools and drivers are present and tested. Candidate formats: FAT16/FAT32 (vfat), exFAT, ext4, Btrfs, XFS, NTFS3, swap; LVM2 and LUKS are volume/encryption layers, not filesystems. VFS is a kernel abstraction, not a disk filesystem. Do not advertise QFS unless a concrete implementation and formatter are integrated and tested.
8. Recommend target disks using capacity, SMART health and performance evidence; recommendation is advisory only.
9. Select bootloader target and preserve chainload/UEFI entries for detected operating systems.
10. Present a final review window listing every disk, partition, operation, filesystem, mountpoint, bootloader change, package selection and data-loss warning.
11. Require explicit Confirm to begin; Cancel must leave disks unchanged. Persist an operation journal and support rollback where technically possible. Power loss recovery must be tested.
12. Install, verify filesystems/boot entries, reboot into the selected OS or multi-boot menu, and retain a recovery path.

## Safety invariants
- Inventory and dry-run are read-only.
- No destructive operation is allowed before final confirmation.
- Resolve device paths by stable identity (WWN/serial/UUID) and revalidate immediately before each operation.
- Reject ambiguous or stale device selections.
- Never format an EFI System Partition or an existing OS partition implicitly.
- If a requested filesystem, LVM, encryption, RAID or bootloader backend is unavailable, disable that option and explain why.
- Test dual-boot preservation with UEFI/GPT and BIOS/MBR fixtures before production claims.

## Acceptance gates
- Arabic/English switching works without reboot in installer and desktops.
- RTL/LTR switching preserves paths, IPs, MACs, UUIDs and command output.
- Arabic and English keyboard switching is visible and testable.
- Disk inventory correctly reports multiple disks and partition/filesystem metadata.
- Create/delete/format are tested against disposable virtual disks only.
- Confirm executes the reviewed plan; Cancel executes zero writes.
- Existing Linux/Windows EFI boot entries remain bootable after alongside and multi-boot tests.
- No production installer claim until VM boot, installation, reboot and rollback evidence is attached.

## Implementation status (2026-12-03)

The following implementation work is now present in the integration branches:

- Aurora and Koronos web-preview runtimes expose English/Arabic switching and RTL direction; technical code, paths, URLs and identifiers are isolated as LTR content. Automated locale/RTL contract tests passed on the tested revisions. A fresh interactive desktop screenshot and Arabic shaping/rendering QA are still required.
- ChimeraIIOS and OctavianOS live-image build scripts install redistributable Noto, Amiri, Scheherazade and supporting font packages. LinuxKoronos's hosted Debian live-image workflow now declares the same font stack and stages locale/font catalogs; its current ISO still needs to complete payload verification.
- The hosted Linux storage adapter provides read-only SMART/media recommendations. Installer writes require an exact confirmation tied to a disk serial or WWN; devices without a stable identifier are refused.
- This does not complete transactional rollback, backup/restore, existing-OS/EFI multi-boot preservation, encryption/RAID, or native Koronos storage support. These remain disabled/unqualified until disposable-disk tests and recovery evidence exist.

Do not interpret catalog presence, source-level tests, or a hosted Linux adapter as native Koronos production acceptance.
