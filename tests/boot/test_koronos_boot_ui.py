#!/usr/bin/env python3
"""Static contract checks for the Koronos GRUB/recovery presentation."""
from pathlib import Path
root=Path(__file__).resolve().parents[2]
def need(path, terms):
    p=root/path
    if not p.is_file(): raise SystemExit(f"missing: {path}")
    s=p.read_text(encoding="utf-8",errors="replace")
    for term in terms:
        if term not in s: raise SystemExit(f"{path}: missing {term!r}")
    return s

# Octavian has a root ISO source and a vendored Chimera tree; validate the
# root ISO source because that is what boot/iso/build-iso.sh stages.
if (root/"boot/iso/grub.cfg").is_file() and (root/"boot/grub/themes/koronos/theme.txt").is_file():
    need("boot/iso/grub.cfg",["/boot/grub/themes/koronos/theme.txt","--id install","--id recovery","--id diagnostics","set timeout=8","set gfxmode=1024x768,800x600"])
    need("boot/grub/themes/koronos/theme.txt",["boot_menu","selected_item_color"])
    need("boot/grub/themes/koronos/recovery-theme.txt",["RECOVERY TARGET"])
    need("boot/jasper/recovery.cfg",["recovery-theme.txt","target-init-recovery.elf"])
elif (root/"vendor/chimera-ii-os/source/boot/iso/grub.cfg").is_file():
    need("vendor/chimera-ii-os/source/boot/iso/grub.cfg",["/boot/grub/themes/koronos/theme.txt","--id aurora-live","--id install","--id recovery","--id diagnostics","set timeout=8"])
    need("vendor/chimera-ii-os/source/boot/grub/themes/koronos/theme.txt",["boot_menu","selected_item_color"])
    need("vendor/chimera-ii-os/source/boot/jasper/recovery.cfg",["recovery-theme.txt","target-init-recovery.elf"])
    need("vendor/chimera-ii-os/source/tools/boot/chimera-recovery-console.sh",["process_view","memory_view","device_nodes","flash_disabled","desktop_handoff"])
elif (root/"boot/iso/grub.cfg").is_file():
    need("boot/iso/grub.cfg",["/boot/grub/themes/koronos/theme.txt","--id aurora-live","--id install","--id recovery","--id diagnostics","set timeout=8"])
    need("boot/grub/themes/koronos/theme.txt",["boot_menu","selected_item_color","1024x768"])
    need("boot/grub/themes/koronos/recovery-theme.txt",["RECOVERY TARGET"])
    need("boot/jasper/recovery.cfg",["recovery-theme.txt","target-init-recovery.elf"])
    need("tools/boot/chimera-recovery-console.sh",["process_view","memory_view","device_nodes","flash_disabled","desktop_handoff","iconsize","rtl","check_root","repair_root"])
else:
    need("config/includes.chroot/etc/default/grub.d/99-koronos-theme.cfg",["GRUB_TIMEOUT=8","GRUB_GFXMODE=1024x768,800x600","GRUB_THEME="])
    need("config/includes.binary/boot/grub/themes/koronos/theme.txt",["boot_menu","selected_item_color"])
    need("config/includes.chroot/usr/local/sbin/koronos-rescue-ui",["koronos_ps","koronos_top","koronos_nodes","koronos_flash","koronos_desktop"])
print("Koronos boot/recovery UI static contracts: PASS")
