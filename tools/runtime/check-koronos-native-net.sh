#!/usr/bin/env bash
# Native Koronos NIC gate.
#
# Boots the real freestanding kernel twice against QEMU's user-mode network:
#   - Intel E1000 (82540EM) for the MMIO/DMA path
#   - legacy virtio-net for the virtqueue path
#
# Inside the kernel, the native network stack sends/receives Ethernet frames,
# completes DHCP (DISCOVER/OFFER/REQUEST/ACK), resolves the gateway with ARP and
# performs a DNS A query against the DHCP-provided resolver. Every assertion is
# a token in the serial log of the booted kernel; no Linux-side helper performs
# networking for the guest.
#
# Usage: tools/runtime/check-koronos-native-net.sh [--help]

CHIMERA_HELP="Usage: $(basename "$0") [--help]

Builds and boots the native Koronos ELF64 kernel with an E1000 and a legacy
virtio-net adapter, then verifies native TX/RX, DHCP and DNS from the kernel.

Options:
  --help    Show this help and exit.

Artifacts:
  build/koronos-native-net/koronos-native-net.iso
  build/koronos-native-net/e1000.log
  build/koronos-native-net/virtio.log
  build/koronos-native-net/result.txt
  build/koronos-native-net/iso.sha256
"

if [[ "${1:-}" == "--help" ]]; then
  printf '%s' "$CHIMERA_HELP"
  exit 0
fi

set -Eeuo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
OUT="$ROOT/build/koronos-native-net"
ISO="$OUT/koronos-native-net.iso"
RESULT="$OUT/result.txt"
KERNEL="$ROOT/build/koronos/x86_64/koronos.elf"
LINK="${TMPDIR:-/tmp}/koronos-net-src-$$"

fail() {
  echo "FAIL: $*" >&2
  exit 1
}

require() {
  command -v "$1" >/dev/null 2>&1 || fail "required tool not found: $1"
}

for tool in make nasm g++ ld grub-file grub-mkrescue qemu-system-x86_64 sha256sum timeout; do
  require "$tool"
done

mkdir -p "$OUT/isoroot/boot/grub"
rm -f "$ISO" "$RESULT" "$OUT"/e1000.log "$OUT"/virtio.log "$OUT/iso.sha256"

echo "== Building native Koronos kernel =="
# The repository path may contain spaces; make's prerequisite parser does not.
# Build through a space-free symlink without changing the real source tree.
ln -sfn "$ROOT" "$LINK"
make -C "$LINK/kernel" ROOT="$LINK" -j2
[[ -f "$KERNEL" ]] || fail "kernel ELF not produced at $KERNEL"
grub-file --is-x86-multiboot2 "$KERNEL" || fail "kernel is not Multiboot2"

install -m 0644 "$KERNEL" "$OUT/isoroot/boot/koronos.elf"
printf '%s\n' "koronos-native-net-gate" > "$OUT/isoroot/boot/net.mode"
cat > "$OUT/isoroot/boot/grub/grub.cfg" <<'GRUB'
set timeout=0
set default=0
insmod serial
serial --unit=0 --speed=115200
terminal_input serial
terminal_output serial
menuentry "Koronos native NIC gate" {
  multiboot2 /boot/koronos.elf
  module2 /boot/net.mode "koronos-native-net-gate"
  boot
}
GRUB

echo "== Building Multiboot2 native-NIC ISO =="
grub-mkrescue -o "$ISO" "$OUT/isoroot"
sha256sum "$ISO" | tee "$OUT/iso.sha256"

boot_nic() {
  local name="$1"
  local device="$2"
  local log="$OUT/$name.log"
  echo "== Booting native kernel: $name =="
  set +e
  timeout 180s qemu-system-x86_64 \
    -machine q35 \
    -cpu max \
    -smp 2 \
    -m 512M \
    -cdrom "$ISO" \
    -boot d \
    -serial "file:$log" \
    -display none \
    -no-reboot \
    -netdev "user,id=n0" \
    -device "$device,netdev=n0" \
    >"$OUT/$name.qemu.stdout" 2>"$OUT/$name.qemu.stderr"
  local rc=$?
  set -e
  [[ "$rc" -eq 0 || "$rc" -eq 124 ]] || fail "$name QEMU boot exited with $rc"
}

assert_token() {
  local file="$1"
  local token="$2"
  grep -aFq "$token" "$file" || fail "missing token in $file: $token"
}
verify_boot() {
  local name="$1"
  local log="$OUT/$name.log"
  assert_token "$log" "[PMT ] Native x86_64 context-save/timer-preemption gate passed"
  assert_token "$log" "[SMP ] Native x86_64 AP startup/two-CPU overlap gate passed"
  assert_token "$log" "[NET ] driver=$2"
  assert_token "$log" "[NET ] mac="
  assert_token "$log" "link=up speed="
  assert_token "$log" "[NET ] policy target=live dhcp=1 writes=0 require=0"
  assert_token "$log" "[NET ] policy target=installer dhcp=1 writes=1 require=1"
  assert_token "$log" "[NET ] policy target=recovery dhcp=0 writes=0 require=0"
  assert_token "$log" "[NET ] policy target=installed dhcp=1 writes=1 require=0"
  assert_token "$log" "[NET ] PREFLIGHT target=installer"
  assert_token "$log" "[NET ] DHCP OFFER"
  assert_token "$log" "[NET ] DHCP PASS"
  assert_token "$log" "[NET ] DNS PASS"
  assert_token "$log" "[NET ] SELFTEST PASS"
  assert_token "$log" "[NET ] native NIC gate complete"

  local mac dhcp_ip dns_answer tx rx
  mac="$(grep -aF '[NET ] mac=' "$log" | tail -n 1 | sed -n 's/.*mac=\([0-9a-f:]*\).*/\1/p')"
  dhcp_ip="$(grep -aF '[NET ] DHCP ACK ip=' "$log" | tail -n 1 | sed -n 's/.*ip=\([0-9.]*\).*/\1/p')"
  dns_answer="$(grep -aF '[NET ] DNS PASS ' "$log" | tail -n 1 | sed -n 's/.*=\([0-9.]*\)$/\1/p')"
  tx="$(grep -aF '[NET ] SELFTEST PASS tx=' "$log" | tail -n 1 | sed -n 's/.*tx=\([0-9]*\).*/\1/p')"
  rx="$(grep -aF '[NET ] SELFTEST PASS tx=' "$log" | tail -n 1 | sed -n 's/.*rx=\([0-9]*\).*/\1/p')"
  [[ -n "$mac" ]] || fail "$name did not report a MAC"
  [[ -n "$dhcp_ip" ]] || fail "$name did not report a DHCP address"
  [[ -n "$dns_answer" ]] || fail "$name did not report a DNS A record"
  [[ "$tx" =~ ^[0-9]+$ && "$tx" -ge 3 ]] || fail "$name native TX count too low: $tx"
  [[ "$rx" =~ ^[0-9]+$ && "$rx" -ge 2 ]] || fail "$name native RX count too low: $rx"

  printf 'NIC=%s\nMAC=%s\nDHCP_IP=%s\nDNS_ANSWER=%s\nTX_PACKETS=%s\nRX_PACKETS=%s\n' \
    "$2" "$mac" "$dhcp_ip" "$dns_answer" "$tx" "$rx"
}

echo "== E1000 boot =="
boot_nic e1000 e1000
e1000_evidence="$(verify_boot e1000 e1000)"

echo "== Legacy virtio-net boot =="
boot_nic virtio "virtio-net-pci,disable-modern=on"
virtio_evidence="$(verify_boot virtio virtio-net)"

{
  echo "PASS: Koronos native E1000 and virtio-net TX/RX + DHCP + DNS"
  echo "ISO_SHA256=$(awk '{print $1}' "$OUT/iso.sha256")"
  echo "$e1000_evidence"
  echo "$virtio_evidence"
} | tee "$RESULT"

rm -f "$LINK"
echo "PASS: native NIC evidence written to $RESULT"
