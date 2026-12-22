#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd -- "$(dirname -- "$0")/../.." && pwd)"
OUT="$ROOT/build/boot-artifacts/uefi"
if [ "$#" -gt 0 ] && [ -n "$1" ]; then OUT="$1"; fi
mkdir -p "$OUT"
EFI_INC=/usr/include/efi
if [ ! -f "$EFI_INC/efi.h" ]; then
  echo "[Spit Fire UEFI] GNU-EFI headers unavailable; retaining GRUB-only UEFI fallback."
  exit 0
fi
CRT=""
LDS=""
LIBDIR=""
for d in /usr/lib /usr/lib/gnuefi /usr/lib/x86_64-linux-gnu /usr/lib/x86_64-linux-gnu/gnuefi; do
  if [ -z "$CRT" ] && [ -f "$d/crt0-efi-x86_64.o" ]; then CRT="$d/crt0-efi-x86_64.o"; fi
  if [ -z "$LDS" ] && [ -f "$d/elf_x86_64_efi.lds" ]; then LDS="$d/elf_x86_64_efi.lds"; fi
  if [ -z "$LIBDIR" ] && [ -f "$d/libefi.a" ] && [ -f "$d/libgnuefi.a" ]; then LIBDIR="$d"; fi
done
if [ -z "$CRT" ] || [ -z "$LDS" ] || [ -z "$LIBDIR" ] || ! command -v objcopy >/dev/null 2>&1; then
  echo "[Spit Fire UEFI] GNU-EFI linker/runtime files unavailable; retaining GRUB-only fallback."
  exit 0
fi
gcc -I"$EFI_INC" -I"$EFI_INC/x86_64" -I"$EFI_INC/protocol" -DEFI_FUNCTION_WRAPPER \
  -fpic -ffreestanding -fno-stack-protector -fno-stack-check -fshort-wchar \
  -mno-red-zone -maccumulate-outgoing-args \
  -c "$ROOT/boot/spitfire/sfu_uefi.c" -o "$OUT/spitfire-uefi.o"
ld -nostdlib -znocombreloc -T "$LDS" -shared -Bsymbolic \
  "$CRT" "$OUT/spitfire-uefi.o" -L"$LIBDIR" -lefi -lgnuefi -o "$OUT/spitfire-uefi.so"
file "$OUT/spitfire-uefi.so"
readelf -h "$OUT/spitfire-uefi.so"
objcopy -j .text -j .sdata -j .data -j .dynamic -j .dynsym \
  -j .rel -j .rela -j .reloc --output-target=efi-app-x86_64 \
  "$OUT/spitfire-uefi.so" "$OUT/spitfire-uefi.efi"
test -s "$OUT/spitfire-uefi.efi"
file "$OUT/spitfire-uefi.efi" | grep -qi 'PE32+.*EFI application'
echo "[Spit Fire UEFI] Built $OUT/spitfire-uefi.efi"
