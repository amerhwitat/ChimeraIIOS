# x86 BIOS / UEFI firmware and interrupt map

This contract is shared by the ChimeraIIOS and OctavianOS Koronos kernel trees.
It distinguishes firmware service identifiers from protected-mode IDT vectors.
BIOS INT services are real-mode interfaces; the kernel must not execute them
after switching to x86-64 long mode.

## Legacy BIOS real-mode service map

| Vector | Service | Typical role |
|---|---|---|
| INT 10h | Video BIOS | VBE controller/mode query and linear framebuffer mode set |
| INT 11h | Equipment list | Legacy hardware inventory |
| INT 12h | Conventional memory | Legacy memory size |
| INT 13h | Disk BIOS | Boot-time block reads |
| INT 14h | Serial BIOS | Legacy serial setup/I/O |
| INT 15h | System services | E820 memory map, A20 and platform services |
| INT 16h | Keyboard BIOS | Boot-menu keyboard input |
| INT 17h | Printer BIOS | Legacy printer service |
| INT 19h | Bootstrap loader | Firmware boot strap |
| INT 1Ah | RTC / PCI BIOS | Clock and legacy PCI BIOS services |
| INT 21h | DOS compatibility | Guest/compatibility ABI only |
| INT 2Eh | Windows compatibility | Guest/compatibility ABI only |

For graphics, the bootloader may use VBE 4F00h (controller info), 4F01h
(mode info), and 4F02h (set mode with the linear-framebuffer bit). The OS
kernel consumes the resulting framebuffer descriptor; it does not call VBE.

## UEFI equivalent map

UEFI has no corresponding BIOS interrupt vector table. Relevant boot-time
interfaces are EFI_GRAPHICS_OUTPUT_PROTOCOL (GOP), EFI_SIMPLE_TEXT_OUTPUT_PROTOCOL,
EFI_LOADED_IMAGE_PROTOCOL, EFI_SIMPLE_FILE_SYSTEM_PROTOCOL, and Boot Services
GetMemoryMap and ExitBootServices. GOP enumerates/query/sets display modes and
provides framebuffer base/size. After ExitBootServices, the kernel must not call
UEFI Boot Services; it uses data copied into its boot handoff.

## Kernel IDT map (x86-64)

| Vector range | Owner |
|---|---|
| 0x00-0x1F | CPU exceptions |
| 0x20-0x2F | Reserved legacy range; not used for remapped PIC IRQs |
| 0x30-0x3F | 8259 PIC IRQ0-IRQ15 after remap |
| 0x80 | DPL3 system-call gate (INT 0x80) |
| 0xF0 | Supervisor scheduler yield/preemption software gate |
| Other vectors | Reserved for explicitly registered kernel/device use |

PIC mapping is IRQn -> 0x30+n: IRQ0 timer=0x30, IRQ1 keyboard=0x31,
IRQ4 COM1=0x34. APIC deployments need a non-conflicting vector allocation
and their own EOI policy; BIOS vectors are not live IDT handlers.

## Graphical boot contract

The ISO bootloader requests a highest-first mode list: 1920x1080, 1600x900,
1440x900, 1280x1024, 1024x768, 800x600, then firmware native/automatic.
gfxpayload=keep preserves the selected mode through the Multiboot2 handoff.
The kernel validates dimensions, pitch, pixel format/masks, and the complete
framebuffer address range before drawing. If no valid linear framebuffer is
supplied, boot continues on serial/VGA text.

The Multiboot2 framebuffer tag is the normalized handoff consumed by Koronos.
BIOS boot normally receives a VBE-backed mode selected by GRUB; UEFI boot
normally receives a GOP-backed mode selected by GRUB. The descriptor is
firmware-neutral.

## Integration rules

1. Do not execute BIOS INT 10h/13h/15h/16h from the long-mode kernel.
2. Do not call UEFI Boot Services after ExitBootServices.
3. Never conflate BIOS service vectors with IDT hardware IRQ vectors.
4. Keep BIOS and UEFI boot tests on the same requested resolution ladder.
5. Keep serial and VGA fallback available when GOP/VBE mode setting fails.
