# Spit Fire UEFI loader

The x86_64 UEFI path is firmware -> EFI/BOOT/BOOTX64.EFI (Spit Fire) ->
EFI/CHIMERA/grubx64.efi (GRUB 2) -> Jasper/GRUB policy -> Koronos Multiboot2 kernel.

Spit Fire uses GNU-EFI and firmware boot-services LoadImage and StartImage to
start GRUB from the same boot volume. GRUB owns filesystem support, Secure Boot
integration, Multiboot2 loading and the final kernel handoff. Spit Fire does
not claim to load an ELF kernel directly or call ExitBootServices prematurely.

Build: `bash boot/spitfire/build-spitfire-uefi.sh build/boot-artifacts/uefi`

GNU-EFI is optional. If headers, linker script, CRT object and libraries are
missing, the builder retains the standalone GRUB BOOTX64.EFI path and reports
that fallback. The release manifest must identify the path actually packaged.
