#!/usr/bin/env python3
"""Validate the canonical Chimera ISA.csv inventory schema."""
import csv
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]
CSV_PATH = ROOT / "ISA.csv"
REQUIRED = {
    "architecture", "family", "mnemonic", "syntax", "length_bits",
    "operands", "optional_operands", "encoding_value_binary",
    "encoding_mask_binary", "encoding_value_hex", "encoding_mask_hex",
    "execution_status", "notes",
}
ARCHITECTURE_FAMILIES = {
    "RISC-V", "AArch64", "x86-64", "MIPS", "Power ISA",
    "A32/T32", "Motorola 68000", "AVR", "Z80", "MOS 6502",
    "MCS-51", "IBM z/Architecture", "x86", "Chimera", "AArch32/T32",
}
MANDATORY = {
    "architecture", "family", "mnemonic", "syntax", "length_bits",
    "operands", "execution_status", "notes",
}


def main() -> None:
    with CSV_PATH.open(newline="", encoding="utf-8") as stream:
        reader = csv.DictReader(stream)
        fields = set(reader.fieldnames or ())
        missing_fields = REQUIRED - fields
        if missing_fields:
            raise SystemExit(f"ISA.csv missing columns: {sorted(missing_fields)}")
        rows = list(reader)
    if len(rows) < 50:
        raise SystemExit(f"ISA.csv unexpectedly small: {len(rows)} rows")
    families = {row["family"].strip() for row in rows}
    missing_families = ARCHITECTURE_FAMILIES - families
    if missing_families:
        raise SystemExit(f"missing architecture families: {sorted(missing_families)}")
    for line, row in enumerate(rows, 2):
        for field in MANDATORY:
            if not (row.get(field) or "").strip():
                raise SystemExit(f"row {line}: empty required field {field}")
        try:
            width = int(row["length_bits"])
        except ValueError as exc:
            raise SystemExit(f"row {line}: invalid length_bits") from exc
        if width <= 0:
            raise SystemExit(f"row {line}: non-positive length_bits")
        for field in ("encoding_value_binary", "encoding_mask_binary"):
            value = (row.get(field) or "").strip()
            if value and (len(value) != width or set(value) - {"0", "1"}):
                raise SystemExit(f"row {line}: invalid {field}")
        for field in ("encoding_value_hex", "encoding_mask_hex"):
            value = (row.get(field) or "").strip().removeprefix("0x")
            if value and (len(value) * 4 != width or any(ch not in "0123456789abcdefABCDEF" for ch in value)):
                raise SystemExit(f"row {line}: invalid {field}")
    print(f"validated {len(rows)} ISA forms across {len(families)} architecture families")


if __name__ == "__main__":
    main()
