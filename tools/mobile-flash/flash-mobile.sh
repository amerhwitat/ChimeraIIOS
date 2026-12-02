#!/usr/bin/env bash
set -Eeuo pipefail
# Explicit, authorized Fastboot flashing only. No unlock or security-state changes.
# Signature verification uses openssl dgst -sha256 -verify with the OEM-pinned key.
BUNDLE="${1:?Usage: flash-mobile.sh BUNDLE_DIR DEVICE_SERIAL VERIFIED_BACKUP_DIR DEVICE_IDENTITY_JSON}"
SERIAL="${2:?Select a device serial explicitly}"
BACKUP="${3:?Usage: flash-mobile.sh BUNDLE_DIR DEVICE_SERIAL VERIFIED_BACKUP_DIR DEVICE_IDENTITY_JSON}"
IDENTITY="${4:?Capture identity JSON with identify-device.sh before rebooting to Fastboot}"
command -v adb >/dev/null || { echo "adb is required" >&2; exit 2; }
command -v fastboot >/dev/null || { echo "fastboot is required" >&2; exit 2; }
[[ -d "$BUNDLE" && -f "$BUNDLE/firmware-manifest.json" ]] || { echo "Invalid bundle directory" >&2; exit 2; }
[[ -s "$IDENTITY" ]] || { echo "Pre-flash Android identity JSON is required." >&2; exit 2; }
[[ -s "$BACKUP/backup-manifest.json" && -s "$BACKUP/contacts.vcf" ]] || { echo "A verified backup and contacts VCF are required before flashing." >&2; exit 2; }
[[ -s "$BUNDLE/firmware-manifest.sig" && -s "$BUNDLE/oem-release-public.pem" ]] || { echo "OEM signature and public key are required." >&2; exit 2; }
command -v openssl >/dev/null || { echo "openssl is required" >&2; exit 2; }
python3 - "$BUNDLE" "$IDENTITY" "$SERIAL" <<'PYSIG'
import hashlib,json,pathlib,subprocess,sys
r=pathlib.Path(sys.argv[1]); m=r/"firmware-manifest.json"; d=json.loads(m.read_text())
identity=json.loads(pathlib.Path(sys.argv[2]).read_text())
if identity.get("transport")!="adb" or identity.get("serial")!=sys.argv[3]: raise SystemExit("Identity report must be captured from this exact serial in ADB mode")
for key,field in (("manufacturer","manufacturer"),("device_model","model"),("android_device","device"),("board","board")):
 if str(identity.get(field,"")).strip().casefold()!=str(d.get(key,"")).strip().casefold(): raise SystemExit("Exact device identity mismatch: "+field)
key=r/"oem-release-public.pem"
der=subprocess.check_output(["openssl","pkey","-pubin","-in",str(key),"-outform","DER"],stderr=subprocess.DEVNULL)
if hashlib.sha256(der).hexdigest().lower()!=str(d.get("trusted_oem_key_sha256","")).lower(): raise SystemExit("OEM signing-key fingerprint mismatch")
subprocess.run(["openssl","dgst","-sha256","-verify",str(key),"-signature",str(r/"firmware-manifest.sig"),str(m)],check=True)
for x in d["images"]:
 if x.get("partition") not in {"boot","vendor_boot","dtbo","recovery","vbmeta","init_boot","super"}: raise SystemExit("Unsupported partition")
 p=pathlib.PurePosixPath(str(x.get("file","")))
 if p.is_absolute() or ".." in p.parts or len(p.parts)!=1: raise SystemExit("Unsafe image filename")
 if not (r/p).is_file(): raise SystemExit("Missing signed image: "+str(p))
PYSIG
python3 - "$BACKUP" "$SERIAL" "$IDENTITY" <<'PYBACKUP'
import hashlib,json,pathlib,sys
r=pathlib.Path(sys.argv[1]);m=json.loads((r/"backup-manifest.json").read_text())
serial=sys.argv[2]; identity=json.loads(pathlib.Path(sys.argv[3]).read_text())
metadata=(r/"backup-metadata.txt").read_text(encoding="utf-8")
if "serial="+serial not in metadata.splitlines(): raise SystemExit("Backup was not captured from the selected device serial")
if str(m.get("device_model","")).casefold()!=str(identity.get("model","")).casefold(): raise SystemExit("Backup model does not match captured device identity")
if str(m.get("build_fingerprint",""))!=str(identity.get("fingerprint","")): raise SystemExit("Backup build fingerprint does not match captured device identity")
if m.get("format")!="koronos-user-backup-v1": raise SystemExit("Unsupported backup manifest")
if "contacts.vcf" not in {x.get("path") for x in m.get("files",[])}: raise SystemExit("Contacts VCF is not covered by the backup manifest")
for x in m["files"]:
 p=r/x["path"]
 if not p.is_file() or p.stat().st_size!=x["size"] or hashlib.sha256(p.read_bytes()).hexdigest()!=x["sha256"]: raise SystemExit("Backup verification failed: "+x["path"])
PYBACKUP
python3 - "$BUNDLE" <<'PY'
import hashlib,json,pathlib,sys
root=pathlib.Path(sys.argv[1]); m=json.loads((root/"firmware-manifest.json").read_text())
for key in ("manufacturer","device_model","fastboot_product","android_release","build_id"):
 if not m.get(key): raise SystemExit("Missing required device identity: "+key)
for x in m["images"]:
 p=root/x["file"]
 if not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest()!=x["sha256"]: raise SystemExit("Image missing or SHA-256 mismatch: "+str(p))
PY
echo "Connected ADB devices:"
adb devices -l
echo "Connected Fastboot devices:"
fastboot devices
if ! fastboot devices | awk '{print $1}' | grep -Fxq "$SERIAL"; then
 echo "Selected serial is not in Fastboot mode: $SERIAL" >&2
 echo "Use only the OEM-approved procedure to enter the supported flashing mode." >&2
 exit 3
fi
M="$BUNDLE/firmware-manifest.json"
PRODUCT="$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["fastboot_product"])' "$M")"
VARS="$(fastboot -s "$SERIAL" getvar product 2>&1 || true)"
ACTUAL="$(printf '%s\n' "$VARS" | sed -n 's/.*product: *//p' | head -1 | tr -d '\r')"
if [[ -z "$ACTUAL" ]]; then echo "Unable to read Fastboot product; refusing to flash." >&2; exit 4; fi
if [[ "$ACTUAL" != "$PRODUCT" ]]; then echo "Product mismatch: device=$ACTUAL manifest=$PRODUCT" >&2; exit 4; fi
echo "Verified Fastboot product: $ACTUAL"
echo "WARNING: flashing can erase data or make a device unbootable."
echo "This tool will not unlock bootloaders, disable Verified Boot, bypass FRP, or evade OEM authorization."
read -r -p "Type exactly FLASH $SERIAL to continue: " CONFIRM
[[ "$CONFIRM" == "FLASH $SERIAL" ]] || { echo "Cancelled."; exit 5; }
while IFS=$'\t' read -r part file; do
 [[ -n "$part" && -n "$file" ]] || continue
 echo "Flashing $part from $file"
 fastboot -s "$SERIAL" flash "$part" "$BUNDLE/$file"
done < <(python3 - "$M" <<'PY'
import json,sys
for x in json.load(open(sys.argv[1]))["images"]: print(x["partition"]+"\t"+x["file"])
PY
)
echo "Flash commands completed. Verify the device-specific boot procedure and vendor release notes."
echo "After successful boot, restore contacts with: bash tools/mobile-flash/restore-user-data.sh \"$BACKUP\" \"$SERIAL\""
