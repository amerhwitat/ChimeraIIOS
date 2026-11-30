#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
OUT="${TMPDIR:-/tmp}/koronos-pty-test-$"
FD_OUT="${TMPDIR:-/tmp}/koronos-process-fd-test-$"
trap 'rm -f "$OUT" "$FD_OUT"' EXIT
"${CXX:-c++}" -std=c++17 -O2 -Wall -Wextra -Werror -I"$ROOT/kernel/include" \
  "$ROOT/kernel/core/pty.cpp" "$ROOT/tests/kernel/pty_test.cpp" -o "$OUT"
"$OUT"
"${CXX:-c++}" -std=c++17 -O2 -Wall -Wextra -Werror -I"$ROOT/kernel/include" \
  "$ROOT/kernel/core/pty.cpp" "$ROOT/kernel/core/process_fd.cpp" \
  "$ROOT/tests/kernel/process_fd_test.cpp" -o "$FD_OUT"
"$FD_OUT"
