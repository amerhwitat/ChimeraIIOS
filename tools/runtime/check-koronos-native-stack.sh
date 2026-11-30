#!/usr/bin/env bash
# Native x86_64 virtio-blk sector-persistence + supervisor-model test.
#
# Boots the real kernel with a persistent virtio-blk disk. On the first boot
# it writes a test superblock/data marker through real block I/O and resets;
# on the second it validates the marker after reboot. A synchronous in-kernel
# model checks parent/child exit/reap bookkeeping. This is NOT a VFS mount,
# scheduled child process, or production PID 1 acceptance test.
#
# Usage: tools/runtime/check-koronos-native-stack.sh [--help]

CHIMERA_HELP="Usage: $(basename "$0") [--help]

Builds and boots the native Koronos ELF64 kernel twice against one persistent
virtio-blk disk image and verifies sector I/O and reboot persistence plus a
synchronous in-kernel supervisor-model check. It does not test a VFS or PID 1.

Options:
  --help    Show this help and exit.

Artifacts:
  build/koronos-native-stack/koronos-native-stack-gate.iso
  build/koronos-native-stack/disk.raw
  build/koronos-native-stack/debugcon-write.log
  build/koronos-native-stack/debugcon-read.log
  build/koronos-native-stack/result.txt
  build/koronos-native-stack/iso.sha256
"

if [[ "${1:-}" == "--help" ]]; then
  printf '%s' "$CHIMERA_HELP"
  exit 0
fi

set -Eeuo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
OUT="$ROOT/build/koronos-native-stack"
ISO="$OUT/koronos-native-stack-gate.iso"
DISK="$OUT/disk.raw"
KERNEL="$ROOT/build/koronos/x86_64/koronos.elf"
WRITE_LOG="$OUT/debugcon-write.log"
READ_LOG="$OUT/debugcon-read.log"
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
rm -f "$ISO" "$DISK" "$WRITE_LOG" "$READ_LOG" "$RESULT" "$OUT/iso.sha256" \
      "$OUT/serial-write.log" "$OUT/serial-read.log"

echo "== Building native Koronos kernel =="
make -C "$ROOT/kernel" -j2
[[ -f "$KERNEL" ]] || fail "kernel ELF not produced at $KERNEL"
grub-file --is-x86-multiboot2 "$KERNEL" || fail "kernel is not Multiboot2"

install -m 0644 "$KERNEL" "$OUT/isoroot/boot/koronos.elf"
cat > "$OUT/isoroot/boot/grub/grub.cfg" <<'GRUB'
set timeout=0
set default=0
insmod serial
serial --unit=0 --speed=115200
terminal_input serial
terminal_output serial
menuentry "Koronos native virtio-blk persistence model test" {
  multiboot2 /boot/koronos.elf
  boot
}
GRUB

echo "== Building Multiboot2 native-stack test ISO =="
grub-mkrescue -o "$ISO" "$OUT/isoroot"
sha256sum "$ISO" | tee "$OUT/iso.sha256"

echo "== Creating persistent virtio-blk disk =="
qemu-img create -f raw "$DISK" 8M >/dev/null

qemu_boot() {
  local debuglog="$1"
  local seriallog="$2"
  timeout 180s qemu-system-x86_64 \
    -machine pc \
    -cpu max \
    -smp 2 \
    -m 256M \
    -cdrom "$ISO" \
    -boot d \
    -drive "file=$DISK,if=virtio,format=raw" \
    -serial "file:$seriallog" \
    -debugcon "file:$debuglog" \
    -global isa-debugcon.iobase=0xe9 \
    -display none \
    -no-reboot >"$OUT/qemu.stdout" 2>"$OUT/qemu.stderr"
}

echo "== Boot 1: writing marker through virtio-blk, then reset =="
set +e
qemu_boot "$WRITE_LOG" "$OUT/serial-write.log"
write_rc=$?
set -e
[[ "$write_rc" -eq 0 || "$write_rc" -eq 124 ]] || fail "first QEMU boot exited with $write_rc"

assert_token() {
  local file="$1"
  local token="$2"
  grep -aFq "$token" "$file" || fail "missing debugcon token in $file: $token"
}
field() {
  local file="$1"
  local token="$2"
  grep -aF "$token" "$file" | tail -n 1 | tr -d '\r' | awk -F= '{print $2}'
}

assert_token "$WRITE_LOG" "[NST ] SECTOR WRITE PASS"
assert_token "$WRITE_LOG" "[NST ] REBOOTING FOR PERSISTENCE CHECK"

echo "== Boot 2: verify test-sector persistence and supervisor model =="
set +e
qemu_boot "$READ_LOG" "$OUT/serial-read.log"
read_rc=$?
set -e
[[ "$read_rc" -eq 0 || "$read_rc" -eq 124 ]] || fail "second QEMU boot exited with $read_rc"

# Ordered native gates: earlier evidence must precede the final gate.
assert_token "$READ_LOG" "[PMT ] SELFTEST PASS"
assert_token "$READ_LOG" "[SMP ] SELFTEST PASS"
assert_token "$READ_LOG" "[NST ] SECTOR READ PASS"
assert_token "$READ_LOG" "[NST ] superblock_validated=1"
assert_token "$READ_LOG" "[NST ] block persistence and synchronous supervisor-model checks passed"
assert_token "$READ_LOG" "[NST ] MODEL SELFTEST PASS"
assert_token "$READ_LOG" "[NST ] virtio-blk sector persistence + synchronous supervisor model passed"

sectors="$(field "$READ_LOG" '[NST ] block_sectors=')"
mounted="$(field "$READ_LOG" '[NST ] superblock_validated=')"
child_progress="$(field "$READ_LOG" '[NST ] model_child_progress=')"
child_status="$(field "$READ_LOG" '[NST ] model_child_exit_status=')"
reaped_pid="$(field "$READ_LOG" '[NST ] model_reaped_pid=')"
reaped_status="$(field "$READ_LOG" '[NST ] model_reaped_status=')"
zombies="$(field "$READ_LOG" '[NST ] model_zombies_after_reap=')"

[[ -n "$sectors" && "$sectors" -gt 1 ]] || fail "virtio-blk capacity not reported: $sectors"
[[ "$mounted" == "1" ]] || fail "test superblock was not validated: $mounted"
[[ "$child_progress" == "1000" ]] || fail "supervisor model child did not complete work: $child_progress"
[[ "$child_status" == "7" ]] || fail "unexpected supervisor model child exit status: $child_status"
[[ "$reaped_pid" == "2" ]] || fail "supervisor model did not reap child: $reaped_pid"
[[ "$reaped_status" == "7" ]] || fail "supervisor model reaped status mismatch: $reaped_status"
[[ "$zombies" == "0" ]] || fail "supervisor model reports zombies after reap: $zombies"

{
  echo "PASS: Koronos x86_64 virtio-blk sector persistence + supervisor model"
  echo "BOOT1_QEMU_EXIT=$write_rc"
  echo "BOOT2_QEMU_EXIT=$read_rc"
  echo "ISO_SHA256=$(awk '{print $1}' "$OUT/iso.sha256")"
  echo "BLOCK_SECTORS=$sectors"
  echo "TEST_SUPERBLOCK_VALIDATED=$mounted"
  echo "MODEL_CHILD_PROGRESS=$child_progress"
  echo "MODEL_CHILD_EXIT_STATUS=$child_status"
  echo "MODEL_REAPED_PID=$reaped_pid"
  echo "MODEL_REAPED_STATUS=$reaped_status"
  echo "MODEL_ZOMBIES_AFTER_REAP=$zombies"
} | tee "$RESULT"

echo "PASS: virtio-blk persistence and supervisor-model evidence written to $RESULT"
