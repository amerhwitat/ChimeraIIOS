#!/usr/bin/env bash

# --- Chimera II OS standard help ---
if [ "${1:-}" = "--help" ] || [ "${1:-}" = "-h" ]; then
  cat <<'CHIMERA_HELP'
Chimera II OS script: tests/boot/test-boot-artifact-regressions.sh

Usage:
  tests/boot/test-boot-artifact-regressions.sh [options] [arguments]

Options:
  -h, --help    Show this help and exit successfully.

Notes:
  This help entry is provided consistently across Chimera II OS shell tools.
  The script's existing command-line interface and environment variables remain unchanged.
CHIMERA_HELP
  exit 0
fi
set -euo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)"

grep -Eq '^global[[:space:]]+start([[:space:]]|$)' "$ROOT/boot/spitfire/sf1_longmode.asm"
grep -Eq '^ENTRY\(start\)' "$ROOT/boot/spitfire/spitfire.ld"
grep -Eq 'ignore-garbage|tr[[:space:]]+-d.*base64|base64\.b64decode' "$ROOT/tools/branding/stage-aurora-image.sh"
grep -Eq 'PNG|png|aurora-default\.png' "$ROOT/tools/branding/stage-aurora-image.sh"
# Firmware interface and graphics handoff contract: BIOS VBE and UEFI GOP
# are bootloader services; the kernel consumes a firmware-neutral Multiboot2 FB.
grep -Eq 'CHIMERA_BIOS_INT_VIDEO[[:space:]]+0x10u' "$ROOT/kernel/include/chimera/firmware_interrupt_map.h"
grep -Eq 'CHIMERA_UEFI_PROTOCOL_GOP' "$ROOT/kernel/include/chimera/firmware_interrupt_map.h"
grep -Eq 'CHIMERA_VBE_SET_MODE[[:space:]]+0x4F02u' "$ROOT/kernel/include/chimera/firmware_interrupt_map.h"
grep -Eq 'CHIMERA_IRQ_BASE 0x30u' "$ROOT/kernel/include/chimera/interrupt.h"
grep -Eq 'CHIMERA_SYSCALL_VECTOR 0x80u' "$ROOT/kernel/include/chimera/interrupt.h"
grep -Eq 'CHIMERA_BIOS_INT_DOS_COMPAT' "$ROOT/kernel/include/chimera/interrupt.h"
grep -Eq 'set gfxmode=1920x1080,1600x900,1440x900,1280x1024,1024x768,800x600,auto' "$ROOT/boot/iso/grub.cfg"
grep -Eq 'set gfxpayload=keep' "$ROOT/boot/iso/grub.cfg"
grep -Eq 'EFI_GRAPHICS_OUTPUT_PROTOCOL|GOP-backed mode' "$ROOT/kernel/include/chimera/FIRMWARE-INTERRUPT-MAP.md"
echo "boot artifact regressions: OK"
