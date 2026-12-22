#!/usr/bin/env bash
set -Eeuo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)"
CXX="${CXX:-c++}"
OUT="$ROOT/build/w2k-compat"
command -v "$CXX" >/dev/null 2>&1 || { echo "C++ compiler not found: $CXX" >&2; exit 127; }
mkdir -p "$OUT"
"$CXX" -std=c++17 -O2 -Wall -Wextra -Werror -pedantic \
  -I"$ROOT/compat/w2k" \
  "$ROOT/tests/w2k/test_w2k_compat.cpp" \
  -pthread -o "$OUT/test_w2k_compat"
"$OUT/test_w2k_compat"
echo "W2K portable compatibility primitives: PASS"
