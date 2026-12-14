#!/usr/bin/env python3
"""Export the canonical Chimera ISA database to a reviewable CSV.

Hex columns are hexadecimal forms of stored bit strings, left-padded to a
nibble boundary; they are not necessarily complete instruction byte streams.
Unknown optional-operand metadata is preserved as blank.
"""
from __future__ import annotations
import argparse
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DB = ROOT / "isa" / "isa_database.json"
DEFAULT_OUT = ROOT / "ISA.csv"
FIELDS = ["architecture","isa_class","family","word_bits","architecture_status","encoding_model","mnemonic","form_id","operands","optional_operands","syntax","length_bits","encoding_value_binary","encoding_mask_binary","encoding_value_hex","encoding_mask_hex","encoding_status","source_id","source_url","database_version","execution_status","notes"]

def bits_hex(value):
    if not isinstance(value, str) or not value or set(value) - {"0", "1"}:
        return ""
    padded = value.zfill(((len(value) + 3) // 4) * 4)
    return "".join(f"{int(padded[i:i+4], 2):X}" for i in range(0, len(padded), 4))

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--database", type=Path, default=DEFAULT_DB)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    db = json.loads(args.database.read_text(encoding="utf-8"))
    architectures = {row[0]: row for row in db.get("architectures", [])}
    sources = {row.get("id"): row for row in db.get("sources", [])}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS, lineterminator="\\r\\n")
        writer.writeheader()
        for raw in db.get("instructions", []):
            if not isinstance(raw, (list, tuple)) or len(raw) < 6:
                continue
            arch_id, mnemonic, form_id, operands, syntax, length = raw[:6]
            value = raw[6] if len(raw) > 6 else None
            mask = raw[7] if len(raw) > 7 else None
            arch = architectures.get(arch_id, [])
            source_id = arch[6] if len(arch) > 6 else ""
            source = sources.get(source_id, {})
            valid = (
                isinstance(length, int) and isinstance(value, str) and isinstance(mask, str)
                and len(value) == length and len(mask) == length
                and not (set(value) - {"0", "1"}) and not (set(mask) - {"0", "1"})
            )
            writer.writerow({
                "architecture": arch_id,
                "isa_class": arch[1] if len(arch) > 1 else "",
                "family": arch[2] if len(arch) > 2 else "",
                "word_bits": arch[3] if len(arch) > 3 else "",
                "architecture_status": arch[4] if len(arch) > 4 else "",
                "encoding_model": arch[5] if len(arch) > 5 else "",
                "mnemonic": mnemonic, "form_id": form_id,
                "operands": "|".join(map(str, operands)) if isinstance(operands, list) else operands,
                "optional_operands": "", "syntax": syntax, "length_bits": length,
                "encoding_value_binary": value or "", "encoding_mask_binary": mask or "",
                "encoding_value_hex": bits_hex(value), "encoding_mask_hex": bits_hex(mask),
                "encoding_status": "encoding-mask-present; source verification required" if valid else "encoding unspecified or malformed",
                "source_id": source_id, "source_url": source.get("url", ""),
                "database_version": db.get("version", ""),
                "execution_status": "not asserted by catalog",
                "notes": "Optional operand metadata is absent from the legacy row; verify against cited revision before assembler/decoder use.",
            })
    print(f"Exported {len(db.get('instructions', []))} instruction rows to {args.output}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
