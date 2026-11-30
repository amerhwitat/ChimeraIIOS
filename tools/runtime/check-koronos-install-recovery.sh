#!/usr/bin/env bash
# x86_64 raw-sector install/recovery transaction-model self-test.
#
# Boots the real kernel four times against one persistent virtio-blk disk. It
# writes test journal/control/superblock-like records, injects corruption, and
# verifies rollback after reboot. It does NOT partition, format, mount a real
# filesystem, install a root tree, or certify a production installer/recovery.
#
# Usage: tools/runtime/check-koronos-install-recovery.sh [--help]

CHIMERA_HELP="Usage: $(basename "$0") [--help]

Builds and boots the native Koronos kernel four times against one persistent
virtio-blk disk image and verifies raw-sector journal/control/marker records,
transaction rollback, and post-reboot checks. This is not an OS installation,
filesystem mount, or production recovery test.

Options:
  --help    Show this help and exit.

Artifacts:
  build/koronos-install-recovery/{installer,installed,recovery,verify}.iso
  build/koronos-install-recovery/disk.raw
  build/koronos-install-recovery/debugcon-*.log
  build/koronos-install-recovery/result.txt
  build/koronos-install-recovery/iso.sha256
"

if [[ "${1:-}" == "--help" ]]; then
  printf '%s' "$CHIMERA_HELP"
  exit 0
fi

set -Eeuo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
OUT="$ROOT/build/koronos-install-recovery"
KERNEL="$ROOT/build/koronos/x86_64/koronos.elf"
DISK="$OUT/disk.raw"
RESULT="$OUT/result.txt"

fail() {
  echo "FAIL: $*" >&2
  exit 1
}

require() {
  command -v "$1" >/dev/null 2>&1 || fail "required tool not found: $1"
}

for tool in make nasm g++ ld grub-file grub-mkrescue qemu-system-x86_64 qemu-img timeout sha256sum; do
  require "$tool"
done

mkdir -p "$OUT/isoroot/boot/grub"
rm -rf "$OUT"/*.iso "$OUT"/*.log "$OUT"/iso.sha256 "$OUT/disk.raw" "$RESULT"
mkdir -p "$OUT/isoroot/boot/grub"

echo "== Building native Koronos kernel =="
make -C "$ROOT/kernel" -j2
[[ -f "$KERNEL" ]] || fail "kernel ELF not produced at $KERNEL"
grub-file --is-x86-multiboot2 "$KERNEL" || fail "kernel is not Multiboot2"
install -m 0644 "$KERNEL" "$OUT/isoroot/boot/koronos.elf"
for phase in installer installed recovery verify; do
  printf '%s\n' "koronos-install-stack mode=$phase" > "$OUT/isoroot/boot/$phase.mode"
done

build_iso() {
  local phase="$1"
  cat > "$OUT/isoroot/boot/grub/grub.cfg" <<GRUB
set timeout=0
set default=0
insmod serial
serial --unit=0 --speed=115200
terminal_input serial
terminal_output serial
menuentry "Koronos native install stack: $phase" {
  multiboot2 /boot/koronos.elf
  module2 /boot/$phase.mode "koronos-install-stack mode=$phase"
  boot
}
GRUB
  grub-mkrescue -o "$OUT/$phase.iso" "$OUT/isoroot"
  sha256sum "$OUT/$phase.iso" >> "$OUT/iso.sha256"
}

echo "== Building four Multiboot2 target-mode ISOs =="
build_iso installer
build_iso installed
build_iso recovery
build_iso verify

echo "== Creating persistent virtio-blk disk =="
qemu-img create -f raw "$DISK" 8M >/dev/null

boot_phase() {
  local phase="$1"
  local debuglog="$OUT/debugcon-$phase.log"
  local seriallog="$OUT/serial-$phase.log"
  local rc=0
  set +e
  timeout 180s qemu-system-x86_64 \
    -machine pc \
    -cpu max \
    -smp 2 \
    -m 256M \
    -cdrom "$OUT/$phase.iso" \
    -boot d \
    -drive "file=$DISK,if=virtio,format=raw" \
    -serial "file:$seriallog" \
    -debugcon "file:$debuglog" \
    -global isa-debugcon.iobase=0xe9 \
    -display none \
    -no-reboot >"$OUT/qemu-$phase.stdout" 2>"$OUT/qemu-$phase.stderr"
  rc=$?
  set -e
  echo "$rc" > "$OUT/qemu-$phase.rc"
  [[ "$rc" -eq 0 || "$rc" -eq 124 ]] || fail "$phase boot exited with $rc"
}

assert_token() {
  local file="$1"
  local token="$2"
  grep -aFq "$token" "$file" || fail "missing debugcon token in $file: $token"
}

echo "== Boot 1: write raw-sector test journal and root marker =="
boot_phase installer
IL="$OUT/debugcon-installer.log"
assert_token "$IL" "[PMT ] SELFTEST PASS"
assert_token "$IL" "[SMP ] SELFTEST PASS"
assert_token "$IL" "[NST ] SKIPPED: install target selected"
assert_token "$IL" "[INS ] mode_selected=1"
assert_token "$IL" "[INS ] JOURNAL SECTOR WRITE PASS"
assert_token "$IL" "[INS ] JOURNAL SECTOR COMMIT PASS"
assert_token "$IL" "[INS ] ROOT MARKER SECTOR WRITTEN"
assert_token "$IL" "[INS ] TEST PHASE next=installed"
assert_token "$IL" "[INS ] RAW-SECTOR MODEL SELFTEST PASS"
assert_token "$IL" "[INS ] REBOOTING FOR NEXT PHASE"

echo "== Boot 2: verify test sectors, then inject interrupted transaction =="
boot_phase installed
ID="$OUT/debugcon-installed.log"
assert_token "$ID" "[PMT ] SELFTEST PASS"
assert_token "$ID" "[SMP ] SELFTEST PASS"
assert_token "$ID" "[INS ] mode_selected=2"
assert_token "$ID" "[INS ] ROOT SUPERBLOCK SECTOR VALIDATED"
assert_token "$ID" "[INS ] ROOT_VFS_MOUNTED=0"
assert_token "$ID" "[INS ] ROOT DATA SECTOR MARKER PASS"
assert_token "$ID" "[INS ] INTERRUPTED TRANSACTION INJECTION PASS"
assert_token "$ID" "[INS ] TEST PHASE next=recovery"
assert_token "$ID" "[INS ] RAW-SECTOR MODEL SELFTEST PASS"
assert_token "$ID" "[INS ] REBOOTING FOR NEXT PHASE"

echo "== Boot 3: roll back test journal and repair test superblock sector =="
boot_phase recovery
RC="$OUT/debugcon-recovery.log"
assert_token "$RC" "[PMT ] SELFTEST PASS"
assert_token "$RC" "[SMP ] SELFTEST PASS"
assert_token "$RC" "[INS ] mode_selected=3"
assert_token "$RC" "[REC ] JOURNAL SECTOR ROLLBACK PASS"
assert_token "$RC" "[REC ] ROOT SUPERBLOCK SECTOR REPAIR PASS"
assert_token "$RC" "[REC ] ROOT SECTOR REPAIR VERIFIED (NOT FILESYSTEM REPAIR)"
assert_token "$RC" "[REC ] TEST PHASE next=verify"
assert_token "$RC" "[INS ] RAW-SECTOR MODEL SELFTEST PASS"
assert_token "$RC" "[INS ] REBOOTING FOR NEXT PHASE"

echo "== Boot 4: verify restored test-sector state =="
boot_phase verify
VF="$OUT/debugcon-verify.log"
assert_token "$VF" "[PMT ] SELFTEST PASS"
assert_token "$VF" "[SMP ] SELFTEST PASS"
assert_token "$VF" "[INS ] mode_selected=4"
assert_token "$VF" "[INS ] ROOT SECTOR VERIFY PASS"
assert_token "$VF" "[INS ] ROLLBACK VERIFY PASS"
assert_token "$VF" "[INS ] REPAIR VERIFY PASS"
assert_token "$VF" "[INS ] RAW-SECTOR MODEL SELFTEST PASS"
assert_token "$VF" "[INS ] raw-sector install/recovery transaction-model self-test passed"

{
  echo "PASS: Koronos x86_64 raw-sector install/recovery transaction-model self-test"
  echo "INSTALLER_QEMU_EXIT=$(cat "$OUT/qemu-installer.rc")"
  echo "INSTALLED_QEMU_EXIT=$(cat "$OUT/qemu-installed.rc")"
  echo "RECOVERY_QEMU_EXIT=$(cat "$OUT/qemu-recovery.rc")"
  echo "VERIFY_QEMU_EXIT=$(cat "$OUT/qemu-verify.rc")"
  echo "JOURNAL_WRITE=1"
  echo "JOURNAL_COMMIT=1"
  echo "TEST_PHASE_TRANSITIONS=1"
  echo "ROLLBACK=1"
  echo "ROOT_SUPERBLOCK_SECTOR_REPAIR=1"
  echo "FINAL_VERIFY=1"
} | tee "$RESULT"

echo "PASS: raw-sector transaction-model evidence written to $RESULT"
