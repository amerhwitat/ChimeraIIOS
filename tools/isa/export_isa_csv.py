#!/usr/bin/env python3
"""Export the canonical Chimera ISA database to a provenance-aware CSV."""
from __future__ import annotations
import argparse
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DB = ROOT / "isa" / "isa_database.json"
DEFAULT_CATALOG = ROOT / "isa" / "catalog.json"
DEFAULT_OUT = ROOT / "ISA.csv"
FIELDS = ["architecture","isa_class","family","word_bits","architecture_status","encoding_model","mnemonic","form_id","operands","optional_operands","syntax","length_bits","encoding_value_binary","encoding_mask_binary","encoding_value_hex","encoding_mask_hex","catalog_id","encoding_fields","catalog_sample_assembly","catalog_sample_binary","catalog_sample_hex","encoding_status","source_id","source_url","database_version","execution_status","notes"]
FAMILY = {"aarch64":"aarch64","riscv64":"riscv","riscv32":"riscv","x86-64":"x86","x86-32":"x86","powerpc":"power","ppc64":"power","sparc-v9":"sparc","m68k":"m68k","s390x":"systemz","mips32":"mips32","mips64":"mips32","arm32":"arm32","arm32-thumb":"arm32-thumb","vax":"vax"}

def bits_hex(value):
    if not isinstance(value, str) or not value or set(value) - {"0", "1"}:
        return ""
    padded = value.zfill(((len(value) + 3) // 4) * 4)
    return "".join(f"{int(padded[i:i+4], 2):X}" for i in range(0, len(padded), 4))

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--database", type=Path, default=DEFAULT_DB)
    parser.add_argument("--catalog", type=Path, default=DEFAULT_CATALOG)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    db = json.loads(args.database.read_text(encoding="utf-8"))
    catalog = json.loads(args.catalog.read_text(encoding="utf-8"))
    architectures = {row[0]: row for row in db.get("architectures", [])}
    sources = {row.get("id"): row for row in db.get("sources", [])}
    catalog_rows = catalog.get("instructions", [])
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS, lineterminator="\r\n")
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
            candidates = [item for item in catalog_rows
                          if item.get("family") == FAMILY.get(arch_id)
                          and item.get("mnemonic") == mnemonic]
            ref = candidates[0] if len(candidates) == 1 else {}
            optional = [o for o in ref.get("operands", []) if o.get("optional")]
            optional_text = "|".join(
                f'{o.get("name", "")}:{o.get("kind", "")}'
                + (f'={o["default"]}' if "default" in o else "")
                for o in optional
            )
            encoding = ref.get("encoding", {})
            sample = encoding.get("sample", {})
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
                "optional_operands": optional_text, "syntax": syntax, "length_bits": length,
                "encoding_value_binary": value or "", "encoding_mask_binary": mask or "",
                "encoding_value_hex": bits_hex(value), "encoding_mask_hex": bits_hex(mask),
                "catalog_id": ref.get("id", ""),
                "encoding_fields": "|".join(encoding.get("fields", [])),
                "catalog_sample_assembly": sample.get("assembly", ""),
                "catalog_sample_binary": sample.get("binary", ""),
                "catalog_sample_hex": sample.get("hex", ""),
                "encoding_status": "encoding-mask-present; verify source revision before executable use" if valid else "encoding unspecified or malformed",
                "source_id": source_id, "source_url": source.get("url", ""),
                "database_version": db.get("version", ""),
                "execution_status": "not asserted by catalog",
                "notes": "Catalog fields are populated only for a unique architecture-family/mnemonic match; absent optional operands remain unknown.",
            })
    print(f"Exported {len(db.get('instructions', []))} instruction rows to {args.output}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
