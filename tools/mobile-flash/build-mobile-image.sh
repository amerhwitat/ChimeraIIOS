#!/usr/bin/env bash
set -Eeuo pipefail
# Package a user-supplied, vendor-authorized firmware set. No download, unlock,
# security bypass, downgrade or device flashing is performed by this builder.
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
MANIFEST="${1:-$ROOT/firmware-manifest.json}"
OUT="${2:-$ROOT/out}"
command -v python3 >/dev/null || { echo "python3 is required" >&2; exit 2; }
command -v zip >/dev/null || { echo "zip is required" >&2; exit 2; }
[[ -f "$MANIFEST" ]] || { echo "Missing manifest: $MANIFEST" >&2; exit 2; }
mkdir -p "$OUT"
python3 - "$MANIFEST" "$OUT" <<'PY'
import hashlib,json,pathlib,sys,shutil
manifest=pathlib.Path(sys.argv[1]).resolve(); out=pathlib.Path(sys.argv[2]).resolve()
data=json.loads(manifest.read_text(encoding="utf-8"))
required=("manufacturer","device_model","fastboot_product","android_release","build_id","images")
missing=[k for k in required if not data.get(k)]
if missing: raise SystemExit("Manifest missing: "+", ".join(missing))
if not isinstance(data["images"],list) or not data["images"]: raise SystemExit("images must be a non-empty list")
stage=out/"mobile-firmware-bundle"
if stage.exists(): shutil.rmtree(stage)
stage.mkdir(parents=True)
safe={"boot","vendor_boot","dtbo","recovery","vbmeta","init_boot","super"}
seen=set()
for item in data["images"]:
    part=item.get("partition"); filename=item.get("file")
    if part not in safe: raise SystemExit(f"Unsupported partition: {part}")
    if part in seen: raise SystemExit(f"Duplicate partition: {part}")
    seen.add(part)
    if not filename: raise SystemExit(f"Missing file path for partition: {part}")
    src=(manifest.parent/filename).resolve()
    if not src.is_file(): raise SystemExit(f"Missing image: {src}")
    digest=hashlib.sha256(src.read_bytes()).hexdigest()
    expected=str(item.get("sha256","")).lower()
    if len(expected)!=64 or any(c not in "0123456789abcdef" for c in expected):
        raise SystemExit(f"Invalid SHA-256 manifest value: {src.name}")
    if digest!=expected: raise SystemExit(f"SHA-256 mismatch: {src.name}")
    shutil.copy2(src,stage/(part+".img"))
data["images"]=[{"partition":x["partition"],"file":x["partition"]+".img","sha256":hashlib.sha256((stage/(x["partition"]+".img")).read_bytes()).hexdigest()} for x in data["images"]]
(stage/"firmware-manifest.json").write_text(json.dumps(data,indent=2)+"\n",encoding="utf-8")
print("Validated firmware bundle:",stage)
PY
(
 cd "$OUT"
 rm -f mobile-firmware-bundle.zip
 zip -qr mobile-firmware-bundle.zip mobile-firmware-bundle
)
sha256sum "$OUT/mobile-firmware-bundle.zip"
echo "Bundle ready: $OUT/mobile-firmware-bundle.zip"
