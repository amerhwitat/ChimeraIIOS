#!/usr/bin/env python3
"""Audit actual catalogue rows versus native source/build evidence; never infers support."""
from __future__ import annotations
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def main() -> int:
    db = json.loads((ROOT / "isa/isa_database.json").read_text(encoding="utf-8"))
    coverage = json.loads((ROOT / "system/commands/command-isa-coverage.json").read_text(encoding="utf-8"))
    enc = json.loads((ROOT / "isa/generated/isa-encoding-registry.json").read_text(encoding="utf-8"))
    commands = json.loads((ROOT / "config/linux-command-registry.json").read_text(encoding="utf-8"))
    arch_rows = db["architectures"]
    forms = Counter(row[0] for row in db["instructions"])
    classes = {row[0]: row[1] for row in arch_rows}
    class_forms = Counter(classes[row[0]] for row in db["instructions"])
    groups = commands["groups"]
    grouped_commands = {name for values in groups.values() for name in values}
    native = set(coverage["native_source_commands"])
    print(f"ISA architectures in canonical DB: {len(arch_rows)}")
    print(f"Canonical instruction forms: {len(db['instructions'])}")
    print(f"Architectures with forms: {sum(1 for row in arch_rows if forms[row[0]])}")
    print(f"Catalog-only architectures (zero forms): {sum(1 for row in arch_rows if not forms[row[0]])}")
    for name in ("CISC", "RISC", "custom", "EPIC", "GPU", "VLIW", "VM", "DSP"):
        print(f"{name} instruction forms: {class_forms[name]}")
    print(f"Generated encoding templates: {len(enc['encoding_templates'])}")
    print(f"Generated worked samples: {len(enc['worked_samples'])}")
    print(f"Command names in Linux command groups (deduplicated): {len(grouped_commands)}")
    print(f"Unique command names in cross-platform coverage: {coverage['counts']['unique_commands']}")
    print(f"Native source command handlers declared: {len(native)}")
    print("Native command source list: " + ", ".join(sorted(native)))
    mismatches = [
        (row[0], row[7], forms[row[0]])
        for row in arch_rows
        if next((a["verified_instruction_form_count"] for a in coverage["architectures"] if a["id"] == row[0]), None) != forms[row[0]]
    ]
    if mismatches:
        for arch, manifest_count, db_count in mismatches:
            print(f"ERROR: {arch} manifest declares {manifest_count} forms but DB has {db_count}")
        return 1
    print("ISA coverage form counts match the canonical database")
    declared = coverage["counts"]
    if declared.get("isa_architectures") != len(arch_rows):
        print("WARNING: command/ISA coverage architecture count differs from canonical DB")
    if declared.get("native_source_commands") != len(native):
        print("ERROR: native command count metadata is inconsistent")
        return 1
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
