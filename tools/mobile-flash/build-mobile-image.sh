#!/usr/bin/env bash
set -Eeuo pipefail
# Package exact-model OEM firmware only. Signature verification is mandatory.
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
MANIFEST="${1:?Usage: build-mobile-image.sh MANIFEST SIGNATURE OEM_PUBLIC_KEY [OUT_DIR]}"
SIGNATURE="${2:?Detached OEM manifest signature required}"
PUBLIC_KEY="${3:?OEM release public key required}"
OUT="${4:-$ROOT/out}"
for cmd in python3 openssl zip sha256sum; do command -v "$cmd" >/dev/null || { echo "$cmd is required" >&2; exit 2; }; done
[[ -s "$MANIFEST" && -s "$SIGNATURE" && -s "$PUBLIC_KEY" ]] || { echo "Manifest, detached signature and OEM public key must exist" >&2; exit 2; }
python3 - "$MANIFEST" "$PUBLIC_KEY" <<'PY'
import hashlib,json,pathlib,subprocess,sys
m=pathlib.Path(sys.argv[1]); key=pathlib.Path(sys.argv[2]); d=json.loads(m.read_text(encoding="utf-8"))
required=("manufacturer","device_model","android_device","board","fastboot_product","android_release","build_id","trusted_oem_key_sha256","images")
missing=[k for k in required if not d.get(k)]
if missing: raise SystemExit("Manifest missing: "+", ".join(missing))
if not isinstance(d["images"],list) or not d["images"]: raise SystemExit("images must be a non-empty list")
fp=subprocess.check_output(["openssl","pkey","-pubin","-in",str(key),"-outform","DER"],stderr=subprocess.DEVNULL)
actual=hashlib.sha256(fp).hexdigest()
if actual.lower()!=str(d["trusted_oem_key_sha256"]).lower(): raise SystemExit("OEM public-key fingerprint mismatch; compare the expected fingerprint with an independent OEM source")
seen=set()
for item in d["images"]:
 part=item.get("partition"); name=item.get("file")
 if part not in {"boot","vendor_boot","dtbo","recovery","vbmeta","init_boot","super"}: raise SystemExit("Unsupported partition: "+str(part))
 p=pathlib.PurePosixPath(str(name or ""))
 if p.is_absolute() or ".." in p.parts or len(p.parts)!=1: raise SystemExit("Image filename must be a safe basename: "+str(name))
 if name in seen: raise SystemExit("Duplicate image filename: "+name)
 seen.add(name)
 src=m.parent/name
 if not src.is_file(): raise SystemExit("Missing image: "+str(src))
 digest=hashlib.sha256(src.read_bytes()).hexdigest()
 if digest.lower()!=str(item.get("sha256","")).lower(): raise SystemExit("Image SHA-256 mismatch: "+name)
PY
openssl dgst -sha256 -verify "$PUBLIC_KEY" -signature "$SIGNATURE" "$MANIFEST"
mkdir -p "$OUT"
STAGE="$OUT/mobile-firmware-bundle"
rm -rf "$STAGE"
mkdir -p "$STAGE"
cp "$MANIFEST" "$STAGE/firmware-manifest.json"
cp "$SIGNATURE" "$STAGE/firmware-manifest.sig"
cp "$PUBLIC_KEY" "$STAGE/oem-release-public.pem"
python3 - "$MANIFEST" "$STAGE" <<'PY'
import json,pathlib,shutil,sys
m=pathlib.Path(sys.argv[1]); stage=pathlib.Path(sys.argv[2]); d=json.loads(m.read_text())
for item in d["images"]: shutil.copy2(m.parent/item["file"],stage/item["file"])
PY
(
 cd "$OUT"
 rm -f mobile-firmware-bundle.zip
 zip -qr mobile-firmware-bundle.zip mobile-firmware-bundle
)
sha256sum "$OUT/mobile-firmware-bundle.zip"
echo "Signed OEM firmware bundle ready: $OUT/mobile-firmware-bundle.zip"
