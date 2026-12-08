#!/usr/bin/env bash
set -Eeuo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
command -v python3 >/dev/null || { echo "python3 is required" >&2; exit 2; }
cd "$ROOT"
case "${OSTYPE:-}" in
  msys*|cygwin*|win*)
    command -v cygpath >/dev/null || { echo "cygpath is required on Windows Git Bash" >&2; exit 2; }
    ROOT_NATIVE="$(cygpath -w "$ROOT")"
    DATA_ARG="$ROOT_NATIVE\\trust\\approved-keys.json;trust"
    SCRIPT_ARG="$ROOT_NATIVE\\flash_gui.py"
    ;;
  *)
    DATA_ARG="$ROOT/trust/approved-keys.json:trust"
    SCRIPT_ARG="$ROOT/flash_gui.py"
    ;;
esac
python3 -m PyInstaller --noconfirm --clean --windowed --name KoronosMobileMaintenance \
  --distpath dist --workpath build --add-data "$DATA_ARG" "$SCRIPT_ARG"
echo "Built GUI in $ROOT/dist/KoronosMobileMaintenance"
