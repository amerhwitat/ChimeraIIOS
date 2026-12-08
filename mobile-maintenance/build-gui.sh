#!/usr/bin/env bash
set -Eeuo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
command -v python3 >/dev/null || { echo "python3 is required" >&2; exit 2; }
cd "$ROOT"
case "${OSTYPE:-}" in msys*|cygwin*|win*) DATA_SEP=";" ;; *) DATA_SEP=":" ;; esac
python3 -m PyInstaller --noconfirm --clean --windowed --name KoronosMobileMaintenance \
  --add-data "$ROOT/trust/approved-keys.json${DATA_SEP}trust" "$ROOT/flash_gui.py"
echo "Built GUI in $ROOT/dist/KoronosMobileMaintenance"
