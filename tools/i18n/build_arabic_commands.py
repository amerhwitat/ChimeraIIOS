#!/usr/bin/env python3
"""Generate UTF-8 Arabic command launcher scripts from the reviewed alias registry."""
from __future__ import annotations
import argparse, json, os, re, shlex
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REGISTRY = ROOT / "config/i18n/arabic-command-aliases.json"
ALLOWED = {"ls", "find", "cp", "mv", "rm", "mkdir", "pwd", "grep", "ps", "free", "ip", "printf"}

def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--destdir", required=True, help="staging root; scripts are installed under usr/bin")
    args = parser.parse_args()
    data = json.loads(REGISTRY.read_text(encoding="utf-8"))
    if data.get("encoding") != "UTF-8" or not isinstance(data.get("aliases"), list):
        raise SystemExit("invalid Arabic command registry")
    out = Path(args.destdir) / "usr/bin"
    out.mkdir(parents=True, exist_ok=True)
    for item in data["aliases"]:
        name = item.get("name", "")
        command = item.get("command", "")
        if not name or not all("\\u0600" <= ch <= "\\u06ff" or ch == "_" for ch in name):
            raise SystemExit(f"invalid Arabic command name: {name!r}")
        argv = shlex.split(command)
        if not argv or argv[0] not in ALLOWED:
            raise SystemExit(f"command is not allowlisted: {command!r}")
        target = out / name
        lines = ["#!/bin/sh", "# Generated from config/i18n/arabic-command-aliases.json; do not edit.", "exec " + " ".join(shlex.quote(x) for x in argv) + ' "$@"', ""]
        target.write_text("\n".join(lines), encoding="utf-8")
        target.chmod(0o755)
    print(f"generated {len(data['aliases'])} Arabic command launchers in {out}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
