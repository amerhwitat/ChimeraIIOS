#!/usr/bin/env bash
# Koronos architecture ABI register/stack conformance suite.
#
# Executes the x86_64 SysV AMD64 thunk/probe contract on the host and
# cross-assembles the i386 cdecl, AAPCS64 and RISC-V LP64 thunks for their
# target machine types. Cross-assembly proves the ABI assembly surface for
# each architecture; only x86_64 is executed here.
set -Eeuo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
OUT="$ROOT/build/abi-thunks"
mkdir -p "$OUT"
rm -f "$OUT"/*.o "$OUT"/abi_thunk_test "$OUT"/result.txt

require() { command -v "$1" >/dev/null 2>&1 || { echo "FAIL: missing $1" >&2; exit 1; }; }
require g++
require nasm
require clang
require readelf
require sha256sum

echo "== Assembling and executing x86_64 SysV ABI thunk =="
nasm -f elf64 "$ROOT/kernel/arch/x86_64/abi_thunk.asm" -o "$OUT/abi_thunk_x86_64.o"
nasm -f elf64 "$ROOT/tests/architecture/abi/x86_64_probe.asm" -o "$OUT/abi_probe_x86_64.o"
g++ -std=c++20 -Wall -Wextra -Werror -I "$ROOT/kernel/include" \
  "$ROOT/tests/architecture/abi_thunk_test.cpp" \
  "$ROOT/kernel/core/abi_thunks.cpp" \
  "$OUT/abi_thunk_x86_64.o" "$OUT/abi_probe_x86_64.o" -o "$OUT/abi_thunk_test"
"$OUT/abi_thunk_test"

check_machine() {
  local obj="$1" expected="$2" label="$3"
  local machine
  machine="$(readelf -h "$obj" | sed -n 's/.*Machine:[[:space:]]*//p' | head -n 1)"
  [[ "$machine" == "$expected" ]] || {
    echo "FAIL: $label machine=$machine expected=$expected" >&2
    exit 1
  }
  echo "PASS: $label assembled (Machine=$machine)"
}

echo "== Cross-assembling cross-architecture ABI thunks =="
clang --target=i386-linux-gnu -c "$ROOT/tests/architecture/abi/x86_32_thunk.S" \
  -o "$OUT/abi_thunk_x86_32.o"
check_machine "$OUT/abi_thunk_x86_32.o" "Intel 80386" "x86_32 cdecl"

clang --target=aarch64-linux-gnu -c "$ROOT/tests/architecture/abi/aarch64_thunk.S" \
  -o "$OUT/abi_thunk_aarch64.o"
check_machine "$OUT/abi_thunk_aarch64.o" "AArch64" "aarch64 AAPCS64"

clang --target=riscv64-linux-gnu -c "$ROOT/tests/architecture/abi/riscv64_thunk.S" \
  -o "$OUT/abi_thunk_riscv64.o"
check_machine "$OUT/abi_thunk_riscv64.o" "RISC-V" "riscv64 LP64"

{
  echo "PASS: Koronos ABI register/stack conformance suite"
  echo "X86_64_EXECUTED=1"
  echo "X86_32_AARCH64_RISCV64_CROSS_ASSEMBLED=1"
  sha256sum "$ROOT/kernel/core/abi_thunks.cpp" "$ROOT/kernel/arch/x86_64/abi_thunk.asm" \
    "$ROOT/tests/architecture/abi"/* "$OUT"/*.o
} | tee "$OUT/result.txt"
