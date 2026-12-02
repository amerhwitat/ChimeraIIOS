#!/usr/bin/env bash
set -Eeuo pipefail
DIR="${1:?Usage: verify-user-backup.sh BACKUP_DIR}"
[[ -d "$DIR" ]] || { echo "Backup directory not found" >&2; exit 2; }
[[ -s "$DIR/device-model.txt" && -s "$DIR/build-fingerprint.txt" && -s "$DIR/backup-metadata.txt" && -s "$DIR/contacts.vcf" ]] || { echo "Missing device metadata or contacts.vcf (export contacts from the phone first)" >&2; exit 3; }
python3 - "$DIR" <<'PY'
import hashlib,json,pathlib,sys
root=pathlib.Path(sys.argv[1])
files=sorted(p for p in root.rglob('*') if p.is_file() and p.name!='backup-manifest.json')
if "contacts.vcf" not in {str(x.relative_to(root)) for x in files}: raise SystemExit("contacts.vcf was not included in the backup manifest")
vcf=(root/"contacts.vcf").read_text(encoding="utf-8",errors="replace")
if "BEGIN:VCARD" not in vcf or "END:VCARD" not in vcf: raise SystemExit("contacts.vcf is not a valid vCard export")
manifest={"format":"koronos-user-backup-v1","device_model":(root/"device-model.txt").read_text().strip(),"build_fingerprint":(root/"build-fingerprint.txt").read_text().strip(),"files":[{"path":str(p.relative_to(root)),"size":p.stat().st_size,"sha256":hashlib.sha256(p.read_bytes()).hexdigest()} for p in files]}
(root/"backup-manifest.json").write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")
print(f"Verified {len(files)} files; contacts VCF present; manifest written.")
PY
