#!/usr/bin/env bash
set -Eeuo pipefail

# Build the owner-authorized Chimera Mobile Flash GUI as a self-contained
# application directory. Platform device tools (ADB/Fastboot/usbmux) remain
# external dependencies and are never silently bundled or replaced.
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)"
APP_DIR="$ROOT/tools/mobile"
ENTRY="$APP_DIR/chimera-mobile-flash-gui.py"
OUT="$ROOT/build/mobile/flash-gui"
WORK="$ROOT/build/mobile/pyinstaller-work"
SPEC="$ROOT/build/mobile/pyinstaller-spec"
MODE="${1:---build}"

die() { printf '[mobile-gui-build] ERROR: %s\n' "$*" >&2; exit 1; }
need() { command -v "$1" >/dev/null 2>&1 || die "missing dependency: $1"; }

[[ -f "$ENTRY" ]] || die "GUI entry point not found: $ENTRY"
for file in chimera-mobile-build.py chimera-mobile-flash.sh chimera-device-port-scan.py chimera-mobile-upgrade.py chimera-mobile-rom-discovery.py; do
  [[ -f "$APP_DIR/$file" ]] || die "required GUI helper missing: $APP_DIR/$file"
done
[[ -d "$ROOT/mobile/device-profiles" ]] || die "mobile/device-profiles directory is missing"
[[ -d "$ROOT/tools/aurora" ]] || die "tools/aurora asset builder directory is missing"

need python3
python3 -m py_compile "$ENTRY" "$APP_DIR/chimera-mobile-build.py" "$APP_DIR/chimera-mobile-upgrade.py" "$APP_DIR/chimera-mobile-rom-discovery.py" "$APP_DIR/chimera-device-port-scan.py"
bash -n "$APP_DIR/chimera-mobile-flash.sh"
bash -n "$ROOT/tools/aurora/build-visual-assets.sh"

if [[ "$MODE" == "--check" ]]; then
  printf '[mobile-gui-build] Source checks passed. No executable was built.\n'
  exit 0
fi
if [[ "$MODE" == "--clean" ]]; then
  rm -rf -- "$OUT" "$WORK" "$SPEC"
  printf '[mobile-gui-build] Removed only generated GUI build directories.\n'
  exit 0
fi
[[ "$MODE" == "--build" ]] || die "usage: $0 [--check|--build|--clean]"
python3 -m PyInstaller --version >/dev/null 2>&1 || die "PyInstaller is required; install it in the active Python environment with: python3 -m pip install pyinstaller"

mkdir -p "$OUT" "$WORK" "$SPEC"
DATA_SEP="$(python3 -c 'import os; print(os.pathsep)')"
python3 -m PyInstaller \
  --noconfirm --clean --onedir --windowed \
  --name ChimeraMobileFlashTool \
  --distpath "$OUT" --workpath "$WORK" --specpath "$SPEC" \
  --paths "$ROOT" \
  --add-data "$APP_DIR${DATA_SEP}tools/mobile" \
  --add-data "$ROOT/mobile/device-profiles${DATA_SEP}mobile/device-profiles" \
  --add-data "$ROOT/tools/aurora${DATA_SEP}tools/aurora" \
  "$ENTRY"

APP="$OUT/ChimeraMobileFlashTool"
[[ -d "$APP" ]] || die "PyInstaller completed without the expected application directory: $APP"
python3 - "$APP" <<'PY'
import hashlib, json, os, sys
from pathlib import Path
root = Path(sys.argv[1])
files = []
for path in sorted(p for p in root.rglob("*") if p.is_file()):
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    files.append({"path": str(path.relative_to(root)), "bytes": path.stat().st_size, "sha256": digest})
manifest = {
    "schema": "CHIMERA-MOBILE-FLASH-GUI-BUILD-1",
    "application": "ChimeraMobileFlashTool",
    "packaging": "PyInstaller onedir/windowed",
    "files": files,
    "external_runtime_dependencies": ["adb", "fastboot", "libimobiledevice tools when using Apple-device discovery"],
    "security": "owner-authorized only; no OEM/bootloader/Verified Boot/FRP bypass",
}
(root / "BUILD-MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
print(f"Built {len(files)} files into {root}")
PY
printf '[mobile-gui-build] Build complete: %s\n' "$APP"
printf '[mobile-gui-build] The GUI packages the interface and scripts; it does not create vendor firmware or bypass device authorization.\n'
