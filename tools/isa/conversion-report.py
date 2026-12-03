#!/usr/bin/env python3
"""Build the authoritative native conversion report for commands and ISAs.

The report separates catalogued inventory from anything that actually runs:

  command levels
    native-executable   a binary is built from native source (chimera-cmd)
    conformance-tested  that binary passed the conformance suite on an ABI

  ISA levels
    catalog-only        listed in isa_database.json, no encoding imported
    encoded             an encoding/mask is recorded in the universal catalog
    decoded             a decoder recognises the form (unified_isa / codec)
    executed            an interpreter/emulator actually runs it
    conformance-tested  official architectural tests passed (never assumed)

Nothing is upgraded to a higher level by inference. Evidence paths are emitted
so a reader can audit every claim.

Usage:
  tools/isa/conversion-report.py [--conformance-dir DIR] \
      [--output-json build/reports/native-conversion.json] \
      [--output-md build/reports/native-conversion.md]
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

SCHEMA = "CHM-NATIVE-CONVERSION-1"

# Architectures with a real execution engine in-tree, with the evidence file.
EXECUTION_ENGINES = {
    "riscv32": {
        "engine": "tools/isa/rv32_machine.py (Python RV32Machine)",
        "evidence": "tools/isa/rv32-machine-tested-subset.json",
        "scope": "unit-tested subset; official riscv-arch-test not run",
    },
    "chimera-c8192": {
        "engine": "src/isa/chimera_isa.cpp execute()",
        "evidence": "tests/isa",
        "scope": "native ALU/control opcodes decoded and executed in C++",
    },
}

# Architectures with a decoder in src/isa/unified_isa.cpp or tools/isa.
DECODERS = {
    "riscv32": "src/isa/unified_isa.cpp decode_riscv32 + tools/isa/riscv_codec.py",
    "riscv64": "src/isa/unified_isa.cpp decode_riscv64",
    "aarch64": "src/isa/unified_isa.cpp decode_aarch64",
    "x86-64": "src/isa/unified_isa.cpp decode_x86_64",
}


def load(path: Path, default=None):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        if default is not None:
            return default
        raise


def read_manifest(path: Path) -> list[str]:
    if not path.is_file():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].strip()
        if line:
            out.append(line)
    return out


def command_section(root: Path, conformance_dir: Path | None):
    manifest = read_manifest(root / "system/commands/native-multicall-commands.txt")
    catalogue = load(root / "system/commands/chimera-command-list.json", {})
    declared_native = catalogue.get("native_chimera", [])
    compatibility = catalogue.get("compatibility_commands", [])

    # conformance: {arch: {name: status}}
    runs = {}
    per_command = defaultdict(dict)
    if conformance_dir and conformance_dir.is_dir():
        for path in sorted(conformance_dir.glob("*.json")):
            data = load(path)
            if data.get("schema") != "CHM-NATIVE-COMMAND-CONFORMANCE-1":
                continue
            arch = data.get("architecture", path.stem)
            runs[arch] = {
                "runner": data.get("runner"),
                "passed": data.get("passed"),
                "total": data.get("total"),
                "file": str(path),
            }
            for result in data.get("results", []):
                base = result["name"].split("-")[0]
                per_command[base].setdefault(arch, []).append(result["status"])

    commands = []
    for name in manifest:
        arch_status = {}
        for arch, statuses in per_command.items():
            if statuses:
                arch_status[arch] = "pass" if all(s == "pass" for s in statuses) else "fail"
        tested = any(v == "pass" for v in arch_status.values())
        commands.append(
            {
                "command": name,
                "native_executable": True,
                "conformance": arch_status,
                "conformance_tested": tested,
            }
        )

    declared_not_implemented = [c for c in declared_native if c not in manifest]
    compatibility_only = [
        c for c in compatibility if c not in manifest and c not in declared_native
    ]

    return {
        "native_implemented": len(manifest),
        "native_commands": sorted(manifest),
        "conformance_runs": runs,
        "commands": commands,
        "declared_native_total": len(declared_native),
        "declared_native_not_in_multicall": declared_not_implemented,
        "compatibility_catalogued": len(compatibility),
        "compatibility_only_count": len(compatibility_only),
        "compatibility_only": sorted(compatibility_only),
    }


def isa_section(root: Path):
    universal = load(root / "isa/generated/universal-instruction-catalog.json", {})
    database = load(root / "isa/isa_database.json", {})
    rv_subset = load(root / "tools/isa/rv32-machine-tested-subset.json", {})
    rv_coverage = load(root / "tools/isa/rv32i-coverage.json", {})

    per_arch = defaultdict(lambda: {"instructions": 0, "encoded": 0, "executed": 0})
    for record in universal.get("instructions", []):
        arch = record.get("architecture", "unknown")
        bucket = per_arch[arch]
        bucket["instructions"] += 1
        if record.get("encoding_status") in {
            "sourced-mask-verified",
            "sourced",
            "encoded",
        }:
            bucket["encoded"] += 1
        if record.get("execution_status") == "implemented":
            bucket["executed"] += 1

    rv_tested = sorted({row["mnemonic"] for row in rv_subset.get("unit_tested", [])})
    rv_expected_trap = sorted(
        {row["mnemonic"] for row in rv_subset.get("expected_trap", [])}
    )
    rv_official = rv_coverage.get("official_architectural_tests", {})

    architectures = []
    db_records = database.get("architectures", [])
    if isinstance(db_records, dict):
        db_records = list(db_records.values())
    db_names = []
    for entry in db_records:
        if isinstance(entry, dict):
            name = entry.get("id") or entry.get("architecture") or entry.get("name")
        elif isinstance(entry, (list, tuple)) and entry:
            name = entry[0]
        else:
            name = entry
        if isinstance(name, str) and name:
            db_names.append(name)

    def level_for(arch: str) -> str:
        if arch in ("riscv32", "riscv32/riscv64") and rv_tested:
            return "executed-subset"
        if arch in EXECUTION_ENGINES:
            return "executed"
        if arch in DECODERS:
            return "decoded"
        return "encoded"

    # Union of catalog architectures and database architectures.
    all_arch = sorted(set(per_arch) | set(db_names))
    for arch in all_arch:
        bucket = per_arch.get(arch, {"instructions": 0, "encoded": 0, "executed": 0})
        engines = EXECUTION_ENGINES.get(arch)
        decoder = DECODERS.get(arch)
        if arch == "riscv32/riscv64":
            engines = EXECUTION_ENGINES["riscv32"]
            decoder = "tools/isa/riscv_codec.py + src/isa/unified_isa.cpp"
        level = level_for(arch) if bucket["instructions"] else "catalog-only"
        executed = len(rv_tested) if arch in ("riscv32", "riscv32/riscv64") else bucket["executed"]
        entry = {
            "architecture": arch,
            "in_isa_database": arch in db_names,
            "catalogued_forms": bucket["instructions"],
            "encoded_forms": bucket["encoded"],
            "executed_forms": executed,
            "level": level,
            "execution_engine": engines["engine"] if engines else None,
            "decoder": decoder,
            "official_conformance": (
                rv_official.get("status")
                if arch in ("riscv32", "riscv32/riscv64")
                else "not-run"
            ),
        }
        if arch in ("riscv32", "riscv32/riscv64"):
            entry.update(
                {
                    "unit_tested": len(rv_tested),
                    "unit_tested_mnemonics": rv_tested,
                    "expected_trap": rv_expected_trap,
                    "scope": engines["scope"] if engines else None,
                }
            )
        architectures.append(entry)

    levels = defaultdict(int)
    for entry in architectures:
        levels[entry["level"]] += 1

    return {
        "catalogued_architectures": len(db_names),
        "catalog_architectures_with_forms": len(per_arch),
        "catalogued_instruction_records": universal.get("record_count", 0),
        "architecture_levels": dict(levels),
        "architectures": architectures,
        "rv32_unit_tested": len(rv_tested),
        "rv32_expected_trap": len(rv_expected_trap),
        "official_architectural_tests": rv_official,
    }


def render_markdown(report) -> str:
    cmd = report["commands"]
    isa = report["isa"]
    lines = []
    lines.append("# Chimera II OS native conversion report\n")
    lines.append(
        "Generated from in-tree catalogues and real test outputs. Levels are "
        "never upgraded by inference.\n"
    )
    lines.append("## Commands\n")
    lines.append(f"- Native multicall commands implemented: **{cmd['native_implemented']}**")
    lines.append(
        f"- Declared native catalogue entries: **{cmd['declared_native_total']}** "
        f"(not in this multicall runtime: "
        f"**{len(cmd['declared_native_not_in_multicall'])}**; they may be separate "
        f"native tools)"
    )
    lines.append(
        f"- Compatibility-catalogued names: **{cmd['compatibility_catalogued']}** "
        f"(no native binary; resolve to compatibility providers)"
    )
    lines.append("")
    if cmd["conformance_runs"]:
        lines.append("### Conformance runs\n")
        lines.append("| ABI | runner | passed | total |")
        lines.append("| --- | --- | --- | --- |")
        for arch, run in sorted(cmd["conformance_runs"].items()):
            lines.append(
                f"| {arch} | {run['runner']} | {run['passed']} | {run['total']} |"
            )
        lines.append("")
    lines.append("### Native commands\n")
    archs = sorted(cmd["conformance_runs"])
    header = "| command | implemented |" + "".join(f" {a} |" for a in archs)
    lines.append(header)
    lines.append("| --- | --- |" + " --- |" * len(archs))
    for entry in cmd["commands"]:
        cells = "".join(
            f" {entry['conformance'].get(a, 'not-run')} |" for a in archs
        )
        lines.append(f"| `{entry['command']}` | yes |{cells}")
    lines.append("")
    if cmd["declared_native_not_in_multicall"]:
        lines.append("### Declared native names outside the multicall runtime\n")
        lines.append(
            ", ".join(
                f"`{c}`" for c in cmd["declared_native_not_in_multicall"]
            )
        )
        lines.append("")

    lines.append("## Instruction sets\n")
    lines.append(
        f"- Architectures in `isa/isa_database.json`: **{isa['catalogued_architectures']}**"
    )
    lines.append(
        f"- Architectures with imported instruction forms: "
        f"**{isa['catalog_architectures_with_forms']}**"
    )
    lines.append(
        f"- Catalogued instruction records: **{isa['catalogued_instruction_records']}**"
    )
    levels = ", ".join(f"{k}={v}" for k, v in sorted(isa["architecture_levels"].items()))
    lines.append(f"- Architecture levels: {levels}")
    lines.append("")
    lines.append("### Architectures with forms or execution\n")
    lines.append("| architecture | forms | encoded | executed | level | engine/decoder |")
    lines.append("| --- | --- | --- | --- | --- | --- |")
    for entry in isa["architectures"]:
        if entry["level"] == "catalog-only":
            continue
        engine = entry["execution_engine"] or entry["decoder"] or ""
        lines.append(
            f"| {entry['architecture']} | {entry['catalogued_forms']} | "
            f"{entry['encoded_forms']} | {entry['executed_forms']} | "
            f"{entry['level']} | {engine} |"
        )
    lines.append("")
    lines.append("### RV32 execution evidence\n")
    lines.append(
        f"- Unit-tested mnemonics: **{isa['rv32_unit_tested']}** "
        f"(+{isa['rv32_expected_trap']} expected-trap cases)"
    )
    official = isa["official_architectural_tests"]
    lines.append(
        f"- Official suite `{official.get('suite', 'unknown')}`: "
        f"status **{official.get('status', 'not-run')}**, "
        f"conformance claim **{official.get('conformance_claim', False)}**"
    )
    lines.append(
        "- Native Koronos execution of these opcodes is **not** claimed; the "
        "execution engine is the in-tree RV32 machine model."
    )
    lines.append("")
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--conformance-dir", type=Path, default=None)
    parser.add_argument(
        "--output-json", type=Path, default=None
    )
    parser.add_argument("--output-md", type=Path, default=None)
    args = parser.parse_args()

    root = args.root.resolve()
    report = {
        "schema": SCHEMA,
        "commands": command_section(root, args.conformance_dir),
        "isa": isa_section(root),
    }

    out_json = args.output_json or root / "build/reports/native-conversion.json"
    out_md = args.output_md or root / "build/reports/native-conversion.md"
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    out_md.write_text(render_markdown(report))

    cmd = report["commands"]
    print(
        f"[conversion] commands native={cmd['native_implemented']} "
        f"declared_outside_multicall={len(cmd['declared_native_not_in_multicall'])} "
        f"runs={len(cmd['conformance_runs'])}"
    )
    print(
        f"[conversion] isa architectures={report['isa']['catalogued_architectures']} "
        f"with_forms={report['isa']['catalog_architectures_with_forms']} "
        f"records={report['isa']['catalogued_instruction_records']}"
    )
    print(f"[conversion] wrote {out_json}")
    print(f"[conversion] wrote {out_md}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
