#!/usr/bin/env python3
"""Koronos ISA catalog browser and tested RV32I codec front end.

Catalogued encodings are reference data, not proof of execution support.
Only the documented RV32I subset is encoded/decoded/executed by the bundled
Python reference tools; native Koronos ISA backends remain separate work.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
def data_dir():
    if (HERE / "universal-instruction-catalog.json").is_file():
        return HERE
    installed = HERE.parent.parent / "share" / "koronos" / "isa"
    if (installed / "universal-instruction-catalog.json").is_file():
        return installed
    return HERE.parents[1] / "isa"

def load_catalog():
    path = data_dir() / "universal-instruction-catalog.json"
    return json.loads(path.read_text(encoding="utf-8"))

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("catalog", help="show architecture and execution-coverage summary")
    search = sub.add_parser("search", help="search sourced instruction forms")
    search.add_argument("mnemonic")
    search.add_argument("--limit", type=int, default=20)
    for name in ("encode", "decode", "run"):
        p = sub.add_parser(name, help=f"run the tested RV32I {name} tool")
        if name == "run":
            p.add_argument("words", nargs="+")
            p.add_argument("--max-steps", type=int, default=10000)
        else:
            p.add_argument("value")
    args = parser.parse_args(argv)
    if args.command == "catalog":
        data = load_catalog()
        statuses = {}
        for row in data.get("instructions", []):
            key = row.get("execution_status", "unspecified")
            statuses[key] = statuses.get(key, 0) + 1
        print(json.dumps({
            "record_count": data.get("record_count", len(data.get("instructions", []))),
            "architectures": data.get("unique_architectures", []),
            "execution_status": statuses,
            "native_execution_claim": False
        }, ensure_ascii=False, indent=2))
        return 0
    if args.command == "search":
        if args.limit < 1 or args.limit > 500:
            parser.error("--limit must be between 1 and 500")
        needle = args.mnemonic.casefold()
        rows = [x for x in load_catalog().get("instructions", [])
                if str(x.get("mnemonic", "")).casefold() == needle]
        print(json.dumps(rows[:args.limit], ensure_ascii=False, indent=2))
        return 0
    codec = data_dir() / "riscv_codec.py"
    forwarded = [args.command]
    if args.command == "run":
        forwarded.extend(args.words)
        forwarded.extend(["--max-steps", str(args.max_steps)])
    else:
        forwarded.append(args.value)
    return subprocess.run([sys.executable, str(codec), *forwarded], check=False).returncode

if __name__ == "__main__":
    raise SystemExit(main())
