#!/usr/bin/env python3
"""Generate UTF-8 Arabic command launchers from the reviewed command registries."""
from __future__ import annotations

import argparse
import json
import re
import shlex
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REGISTRY = ROOT / "config/i18n/arabic-command-aliases.json"
COMMAND_MAP = ROOT / "system/commands/chimera-arabic.json"
COMMAND_RE = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_.+-]*$")


def valid_alias(name: str) -> bool:
    return bool(name) and all(unicodedata.category(ch)[0] in {"L", "N", "M"} or ch in "_.+-" for ch in name)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--destdir", required=True, help="staging root; scripts are installed under usr/bin")
    args = parser.parse_args()

    legacy = json.loads(REGISTRY.read_text(encoding="utf-8"))
    command_map = json.loads(COMMAND_MAP.read_text(encoding="utf-8"))
    if legacy.get("encoding") != "UTF-8" or not isinstance(legacy.get("aliases"), list):
        raise SystemExit("invalid Arabic command registry")
    if not isinstance(command_map.get("aliases"), dict):
        raise SystemExit("invalid Arabic command map")

    launchers: dict[str, list[str]] = {}
    for item in legacy["aliases"]:
        name = item.get("name", "")
        argv = shlex.split(item.get("command", ""))
        if not argv or not COMMAND_RE.fullmatch(argv[0]):
            raise SystemExit(f"invalid command in Arabic registry: {item!r}")
        if not valid_alias(name):
            raise SystemExit(f"invalid Arabic command name: {name!r}")
        launchers[name] = argv

    for command, name in command_map["aliases"].items():
        if not isinstance(command, str) or not COMMAND_RE.fullmatch(command):
            raise SystemExit(f"unsafe command name in Arabic map: {command!r}")
        if not isinstance(name, str) or not valid_alias(name):
            raise SystemExit(f"invalid Arabic alias for {command!r}: {name!r}")
        launchers.setdefault(name, [command])

    out = Path(args.destdir) / "usr/bin"
    out.mkdir(parents=True, exist_ok=True)
    for name, argv in sorted(launchers.items()):
        command = argv[0]
        quoted = " ".join(shlex.quote(part) for part in argv)
        lines = [
            "#!/bin/sh",
            "# Generated from reviewed Chimera Arabic command registries; do not edit.",
            f"command -v {shlex.quote(command)} >/dev/null 2>&1 || {{ printf '%s\\n' {shlex.quote('الأمر غير مثبت: ' + command)} >&2; exit 127; }}",
            f"exec {quoted} \"$@\"",
            "",
        ]
        target = out / name
        target.write_text("\n".join(lines), encoding="utf-8")
        target.chmod(0o755)

    print(f"generated {len(launchers)} Arabic command launchers in {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
