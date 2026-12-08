#!/usr/bin/env bash
set -Eeuo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)"
OUT="$ROOT/dist/mobile-flash-tool"
PYTHON="${PYTHON:-python3}"
command -v "$PYTHON" >/dev/null 2>&1 || { echo "Python 3 is required" >&2; exit 2; }
"$PYTHON" -m py_compile \
  "$ROOT/tools/mobile/chimera-mobile-flash-gui.py" \
  "$ROOT/tools/mobile/chimera-mobile-build.py" \
  "$ROOT/tools/mobile/chimera-device-port-scan.py" \
  "$ROOT/tools/mobile/chimera-mobile-rom-discovery.py" \
  "$ROOT/tools/mobile/chimera-mobile-upgrade.py"
if [[ "${1:-}" == "--package-only" ]]; then shift; else
  command -v sha256sum >/dev/null 2>&1 || { echo "sha256sum is required" >&2; exit 2; }
fi
mkdir -p "$OUT/tools/mobile" "$OUT/mobile/device-profiles" "$OUT/tools/aurora" "$OUT/desktop/aurora/assets/library"
cp -a "$ROOT/mobile/device-profiles/." "$OUT/mobile/device-profiles/"
cp -a "$ROOT/tools/aurora/." "$OUT/tools/aurora/"
install -m 0644 "$ROOT/tools/generate-aurora-media.sh" "$OUT/tools/generate-aurora-media.sh"
if [[ -d "$ROOT/desktop/aurora/assets/library" ]]; then
  cp -a "$ROOT/desktop/aurora/assets/library/." "$OUT/desktop/aurora/assets/library/"
fi
if [[ -s "$ROOT/desktop/aurora/assets/Init.mp4" ]]; then
  install -m 0644 "$ROOT/desktop/aurora/assets/Init.mp4" "$OUT/desktop/aurora/assets/Init.mp4"
fi
if [[ -s "$ROOT/boot/jasper/background.jpg" ]]; then
  mkdir -p "$OUT/boot/jasper"
  install -m 0644 "$ROOT/boot/jasper/background.jpg" "$OUT/boot/jasper/background.jpg"
fi
if [[ -s "$ROOT/build/koronos/arm64/koronos.elf" ]]; then
  mkdir -p "$OUT/build/koronos/arm64"
  install -m 0644 "$ROOT/build/koronos/arm64/koronos.elf" "$OUT/build/koronos/arm64/koronos.elf"
else
  echo "NOTE: ARM64 Koronos kernel not present; ROM/ISO build remains disabled until supplied." >&2
fi
for f in chimera-mobile-flash-gui.py chimera-mobile-build.py chimera-device-port-scan.py chimera-mobile-rom-discovery.py chimera-mobile-upgrade.py chimera-mobile-flash.sh; do
  install -m 0644 "$ROOT/tools/mobile/$f" "$OUT/tools/mobile/$f"
done
install -m 0644 "$ROOT/tools/mobile/README.md" "$OUT/tools/mobile/README.md"
cat > "$OUT/launch-mobile-flash-tool.sh" <<'LAUNCH'
#!/usr/bin/env bash
set -Eeuo pipefail
HERE="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PYTHON="${PYTHON:-python3}"
command -v "$PYTHON" >/dev/null 2>&1 || { echo "Python 3 is required" >&2; exit 2; }
"$PYTHON" -c 'import tkinter' >/dev/null 2>&1 || { echo "Install Python Tkinter first" >&2; exit 2; }
[[ -n "${DISPLAY:-}" || -n "${WAYLAND_DISPLAY:-}" ]] || { echo "No graphical session" >&2; exit 2; }
exec "$PYTHON" "$HERE/tools/mobile/chimera-mobile-flash-gui.py" "$@"
LAUNCH
chmod 0755 "$OUT/launch-mobile-flash-tool.sh"
python3 - "$OUT" <<'PY'
import json, sys
from pathlib import Path
out = Path(sys.argv[1])
kernel = out / "build/koronos/arm64/koronos.elf"
profiles = list((out / "mobile/device-profiles").glob("*.json"))
manifest = {
    "schema": "CHM-MOBILE-FLASH-GUI-PACKAGE-1",
    "bundle_type": "portable-source",
    "signed_native_installer": False,
    "arm64_koronos_kernel_included": kernel.is_file(),
    "device_profile_count": len(profiles),
    "launcher": "launch-mobile-flash-tool.sh",
    "gui": "tools/mobile/chimera-mobile-flash-gui.py",
    "image_builder": "tools/mobile/chimera-mobile-build.py",
}
(out / "PACKAGE-MANIFEST.json").write_text(
    json.dumps(manifest, indent=2) + "\\n", encoding="utf-8"
)
PY
if command -v sha256sum >/dev/null 2>&1; then
  (cd "$OUT" && find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum) > "$OUT/SHA256SUMS"
fi
echo "Mobile Flash Tool source package staged at: $OUT"
