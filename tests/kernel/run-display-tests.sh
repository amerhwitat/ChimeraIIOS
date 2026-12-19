#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
OUT="${TMPDIR:-/tmp}/koronos-display-test-$$"
trap 'rm -f "$OUT"' EXIT
"${CXX:-g++}" -std=c++17 -O2 -Wall -Wextra -Werror -I"$ROOT/kernel/include" \
  "$ROOT/kernel/core/display.cpp" "$ROOT/tests/kernel/display_test.cpp" -o "$OUT"
"$OUT"
echo "Koronos framebuffer backend tests: OK"
