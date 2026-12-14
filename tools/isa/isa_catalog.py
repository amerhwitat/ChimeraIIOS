#!/usr/bin/env python3
"""Search the versioned Chimera ISA catalogue without claiming execution support."""
from __future__ import annotations
import argparse
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CSV = Path("/usr/share/chimera/isa/ISA.csv") if Path("/usr/share/chimera/isa/ISA.csv").is_file() else ROOT / "ISA.csv"

def load(path: Path):
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path, default=DEFAULT_CSV, help="ISA.csv path")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("architectures", help="list architectures represented by instruction rows")
    search = sub.add_parser("search", help="search mnemonic, family, architecture or operands")
    search.add_argument("term")
    show = sub.add_parser("show", help="show all encoding forms for one mnemonic")
    show.add_argument("mnemonic")
    args = parser.parse_args()
    rows = load(args.csv)
    if args.command == "architectures":
        seen = {}
        for row in rows:
            seen[row["architecture"]] = (row["isa_class"], row["family"], row["word_bits"], row["architecture_status"])
        for key, value in sorted(seen.items()):
            print(f"{key:20} {value[0]:8} {value[1]:24} {value[2]}-bit [{value[3]}]")
        print(f"Instruction forms: {len(rows)}; architecture rows: {len(seen)}")
        return 0
    term = args.term.lower() if args.command == "search" else args.mnemonic.lower()
    matches = [r for r in rows if term in " ".join(r.get(k, "") for k in
        ("architecture", "isa_class", "family", "mnemonic", "form_id", "operands", "syntax")).lower()]
    if not matches:
        print("No matching catalog records.")
        return 1
    for r in matches:
        print(f'{r["architecture"]}: {r["mnemonic"]} {r["syntax"]}')
        print(f'  length={r["length_bits"]} bits value={r["encoding_value_hex"] or "unknown"} mask={r["encoding_mask_hex"] or "unknown"}')
        print(f'  operands={r["operands"] or "unspecified"} optional={r["optional_operands"] or "unspecified"}')
        print(f'  source={r["source_url"] or r["source_id"]} status={r["encoding_status"]}')
    print(f"Matches: {len(matches)}. Catalog entries do not imply assembler, decoder or CPU execution support.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
