# Attached requirements — implementation and acceptance map

Status: scaffold and acceptance contract only. A checked item is not complete until its runtime evidence is attached to the exact commit and target image.

## Boot, graphics and artwork
- [ ] Prefer 800x600 SVGA when the adapter exposes it; probe supported modes and fall back without blocking boot.
- [ ] Keep verbose serial and on-screen boot logs, including selected target, graphics mode, fallback reason and init stage.
- [ ] Package the existing Init.mp4 only where a capable runtime decoder exists.
- [ ] Generate deterministic, ordered PNG frames from Init.mp4 and play them sequentially when firmware or the early SVGA path cannot decode video.
- [ ] Preserve high-resolution wallpaper assets with provenance/licensing metadata; expose a profile-specific wallpaper picker.
- [ ] Capture screenshots from the real native session; browser previews and framebuffer boot banners are not desktop acceptance.

## Desktop interaction and accessibility
- [ ] Provide vertical and horizontal scrolling for windows, menus and desktop workspaces whose content exceeds the viewport.
- [ ] Define single-, double- and triple-click behavior with a configurable timing threshold and keyboard alternatives.
- [ ] Validate large, medium and small icon assets at actual device-pixel ratios; preserve aspect ratio and provide deterministic scaling.
- [ ] Support icon resizing, Ctrl+mouse-wheel, drag/drop within the desktop, and drag/drop shortcuts from windows.
- [ ] Keep taskbar, window controls, opacity, visibility and display-resolution controls accessible and keyboard operable.
- [ ] Verify Arabic UTF-8 input, shaping, BiDi ordering, mixed-direction text and RTL layout end-to-end; locale labels alone do not satisfy this gate.

## Native session and boot-target acceptance
- [ ] Independently test Live, Recovery, Installer and Installed-on-HDD.
- [ ] Require real PID 1, compositor, input and display-service readiness handshakes; preserve a responsive text/serial recovery path.
- [ ] Verify PCI enumeration and actual driver binding, NIC packet TX/RX, display initialization and mode-setting, disposable block-device read/write and persistence after reboot.
- [ ] Run the matrix separately on QEMU and VMware, preserve exact ISO SHA-256, hypervisor/device configuration, serial logs and screenshots.
- [ ] Do not infer native support from a hosted desktop, firmware framebuffer, manifest entry, source grep or harness syntax check.

## Mobile maintenance — authorized servicing only
- [ ] Identify connected devices and report only fields actually exposed by ADB/fastboot/OEM interfaces.
- [ ] Verify model/variant, current OS/build, partition layout and firmware compatibility before presenting an operation.
- [ ] Provide read-only inventory, backup/export, checksum verification, signed-image validation, OEM-supported unlock guidance and recovery instructions.
- [ ] Require explicit per-device confirmation before destructive writes; preserve logs and verify post-flash boot state.
- [ ] Keep FRP, OEM authorization, bootloader lock and Verified Boot protections intact. Never bypass account, enrollment, carrier or OEM authorization controls.
- [ ] Treat contact/app preservation as a best-effort backup/restore workflow; never promise that firmware flashing retains user data.

## Build and release evidence
- [ ] Build the repository's supported ISO target from this exact PR head; attach ISO, SHA-256, build log and boot report.
- [ ] Run the relevant GUI/unit/integration tests and the actual hypervisor runtime matrix.
- [ ] Keep scaffolding, hosted behavior, native implementation and runtime-verified behavior as distinct status values.
- [ ] Do not publish a download link unless the artifact exists for this exact commit and is downloadable.

This document is a work breakdown and fail-closed acceptance contract, not a claim that the listed features have been implemented.
