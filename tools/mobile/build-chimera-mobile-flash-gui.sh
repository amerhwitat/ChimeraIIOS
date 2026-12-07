#!/usr/bin/env bash
set -Eeuo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)"
MODE="${1:---build}"
OUT="$ROOT/build/mobile/flash-tool"
STAGE="$OUT/source"

usage() {
  cat <<'EOF'
Chimera Mobile Flash Tool GUI builder

Usage:
  tools/mobile/build-chimera-mobile-flash-gui.sh [--check|--build]

--check  Validate Python/Tkinter sources and shell entry points without packaging.
--build Validate sources and create a portable source bundle ZIP (default).

The bundle contains the GUI, exact-device planner, vendor adapter metadata,
device profiles, and CLI/build helpers. It does not contain firmware images,
private signing keys, vendor authorization, or a bootloader/FRP bypass.
EOF
}

case "$MODE" in
  --help|-h) usage; exit 0 ;;
  --check|--build) ;;
  *) usage >&2; exit 2 ;;
esac

command -v python3 >/dev/null 2>&1 || { echo "[ERROR] python3 is required" >&2; exit 1; }
python3 -c 'import tkinter, json, zipfile' >/dev/null
python3 -m py_compile \
  "$ROOT/tools/mobile/chimera-mobile-flash-gui.py" \
  "$ROOT/tools/mobile/chimera-mobile-build.py" \
  "$ROOT/tools/mobile/chimera-mobile-upgrade.py" \
  "$ROOT/tools/mobile/chimera-mobile-rom-discovery.py" \
  "$ROOT/tools/mobile/chimera-device-port-scan.py"
bash -n "$ROOT/tools/mobile/chimera-mobile-flash.sh"

echo "[OK] Python GUI, planner, discovery, scanner and CLI syntax validated."
if [[ "$MODE" == "--check" ]]; then
  exit 0
fi

[[ -d "$ROOT/mobile/device-profiles" ]] || { echo "[ERROR] device profiles are missing" >&2; exit 1; }
rm -rf "$STAGE"
mkdir -p "$STAGE/tools" "$STAGE/mobile"
cp -a "$ROOT/tools/mobile" "$STAGE/tools/"
cp -a "$ROOT/mobile/device-profiles" "$STAGE/mobile/"
cat > "$STAGE/BUILD-INFO.txt" <<'EOF'
Chimera Mobile Flash Tool — portable source bundle
Launch from the extracted repository root:
  python3 tools/mobile/chimera-mobile-flash-gui.py
  tools/mobile/chimera-mobile-flash.sh --help

Flashing is restricted to exact-device profiles and documented vendor-authorized
workflows. This bundle does not bypass OEM authorization, bootloader locks,
Verified Boot, activation locks, FRP, or other anti-theft controls.
Firmware images are not included.
EOF

python3 - "$STAGE" "$OUT/chimera-mobile-flash-tool-source.zip" <<'PY'
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile
import sys
stage, archive = Path(sys.argv[1]), Path(sys.argv[2])
archive.parent.mkdir(parents=True, exist_ok=True)
with ZipFile(archive, "w", ZIP_DEFLATED, compresslevel=9) as zf:
    for path in sorted(stage.rglob("*")):
        if path.is_file() and "__pycache__" not in path.parts and path.suffix != ".pyc":
            zf.write(path, path.relative_to(stage.parent))
print(f"[OK] Portable source bundle: {archive}")
print(f"[OK] Bytes: {archive.stat().st_size}")
PY
