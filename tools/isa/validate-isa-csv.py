#!/usr/bin/env python3
"""Validate the checked-in ISA.csv export before packaging or publishing it.

Encoding fields may be literal opcodes or documented field templates. A row is
not accepted when both fields are placeholders such as "variable" or "class
encoding"; variable-length encodings must still expose fixed opcode bits.
"""
from __future__ import annotations

import csv
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CSV_PATH = ROOT / "ISA.csv"
REQUIRED = (
    "architecture", "style", "mnemonic", "syntax", "binary_encoding",
    "hex_encoding", "operands", "optional_operands", "notes",
)
MIN_ROWS = 50
MIN_ARCHITECTURES = 8

# A real fixed opcode byte/word, a bit-field pattern, or an explicit alias
# backed by its canonical instruction is acceptable. Bare placeholders are not.
HEX_OPCODE = re.compile(r"(?<![A-Za-z0-9])[0-9A-Fa-f]{2,}(?![A-Za-z0-9])")
BIT_FIELD = re.compile(r"(?<![01])[01]{4,}(?![01])")
HEX_LITERAL = re.compile(r"0[xX][0-9A-Fa-f]+")
PLACEHOLDERS = {"", "variable", "class encoding", "format-dependent", "unknown", "n/a", "none"}


def has_encoding_evidence(row: dict[str, str]) -> bool:
    binary = row["binary_encoding"].strip()
    hexa = row["hex_encoding"].strip()
    for value in (binary, hexa):
        if value.lower() in PLACEHOLDERS:
            continue
        if HEX_LITERAL.search(value) or HEX_OPCODE.search(value) or BIT_FIELD.search(value):
            return True
    # Aliases are meaningful only when the catalog identifies their canonical form.
    return "alias" in (binary + " " + hexa).lower() and bool(row["notes"].strip())


def main() -> int:
    if not CSV_PATH.is_file():
        raise SystemExit(f"missing ISA catalog: {CSV_PATH}")
    with CSV_PATH.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        if tuple(reader.fieldnames or ()) != REQUIRED:
            raise SystemExit(f"ISA.csv header mismatch; expected {','.join(REQUIRED)}")
        rows = list(reader)

    if len(rows) < MIN_ROWS:
        raise SystemExit(f"ISA.csv has {len(rows)} rows; expected at least {MIN_ROWS}")
    architectures = set()
    failures = []
    for line, row in enumerate(rows, start=2):
        if None in row:
            failures.append(f"line {line}: extra CSV columns")
            continue
        empty = [field for field in REQUIRED if not (row.get(field) or "").strip()]
        if empty:
            failures.append(f"line {line}: empty fields: {', '.join(empty)}")
            continue
        style = row["style"].strip().upper()
        if style not in {"RISC", "CISC", "VLIW", "CUSTOM"}:
            failures.append(f"line {line}: unsupported style {style!r}")
        architectures.add(row["architecture"].strip())
        if not has_encoding_evidence(row):
            failures.append(
                f"line {line}: no non-zero opcode bits/template in binary_encoding or hex_encoding"
            )

    if len(architectures) < MIN_ARCHITECTURES:
        failures.append(
            f"only {len(architectures)} architecture families; expected at least {MIN_ARCHITECTURES}"
        )
    if failures:
        print("\n".join(failures), file=sys.stderr)
        return 1
    print(
        f"validated {len(rows)} ISA instruction forms across "
        f"{len(architectures)} architecture families"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
