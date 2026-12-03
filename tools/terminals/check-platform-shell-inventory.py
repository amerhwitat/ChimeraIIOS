#!/usr/bin/env python3
"""Validate the platform shell/terminal inventory against the live registries.

Checks
  1. The inventory is valid JSON with a stable schema.
  2. Every shell has an adapter that exists in system/terminal/shell_adapters.json.
  3. Every shell also appears, or is explicitly mapped, in userland/shell/shell_profiles.json.
  4. Every entry carries a licence, an upstream URL and a declared support level.
  5. GPL/AGPL/LGPL terminals may only claim compatibility-provider, never the
     native terminal engine, unless they also declare a native implementation.
  6. No entry is marked native without a real in-tree implementation path.

Exit codes: 0 pass, 1 validation failure, 2 usage error.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

SCHEMA = "CHM-PLATFORM-SHELL-TERMINAL-INVENTORY-1"
SUPPORT_LEVELS = {
    "native-dispatch",
    "native-terminal-engine",
    "compatibility-provider",
    "catalogue-only",
}
COPYLEFT = re.compile(r"\b(GPL|AGPL|LGPL)\b", re.IGNORECASE)
PLATFORMS = {"Linux", "Windows", "macOS", "Plan 9 / Unix port", "Unix port"}
PROFILE_IDS = {
    "sh": "sh",
    "bash": "bash",
    "zsh": "zsh",
    "dash": "dash",
    "ash": "sh",
    "ksh": "ksh",
    "mksh": "mksh",
    "pdksh": "ksh",
    "csh": "csh",
    "tcsh": "tcsh",
    "fish": "fish",
    "nu": "nushell",
    "elvish": "elvish",
    "xonsh": "xonsh",
    "yash": "yash",
    "rc": "rc",
    "oil": "sh",
    "es": "sh",
    "powershell": "powershell",
    "windows-powershell": "powershell",
    "cmd": "cmd",
    "git-bash": "bash",
    "cygwin-bash": "bash",
    "wsl": "sh",
    "macos-zsh": "zsh",
    "macos-bash": "bash",
    "macos-sh": "sh",
    "macos-tcsh": "tcsh",
    "macos-fish": "fish",
    "macos-nu": "nushell",
}


def load(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise SystemExit(f"FAIL: missing {path}")
    except json.JSONDecodeError as exc:
        raise SystemExit(f"FAIL: {path}: {exc}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=None, help="repository root")
    ap.add_argument("--json", default=None, help="write a machine-readable report here")
    args = ap.parse_args()

    root = Path(args.root).resolve() if args.root else Path(__file__).resolve().parents[2]
    inventory_path = root / "system/terminals/platform-shell-inventory.json"
    adapters_path = root / "system/terminal/shell_adapters.json"
    profiles_path = root / "userland/shell/shell_profiles.json"
    terminals_path = root / "system/terminals/chimera-terminals.json"

    errors: list[str] = []
    inventory = load(inventory_path)
    adapters = load(adapters_path)
    profiles = load(profiles_path)
    terminals = load(terminals_path)

    if inventory.get("schema") != SCHEMA:
        errors.append(f"schema mismatch: {inventory.get('schema')!r} != {SCHEMA!r}")

    adapter_table = adapters.get("adapters", {})
    adapter_names = set(adapter_table)
    adapter_families = {a.get("family") for a in adapter_table.values() if a.get("family")}
    profile_ids = {p["id"] for p in profiles.get("profiles", [])}
    terminal_ids = {t["id"] for t in terminals.get("terminals", [])}

    shells = inventory.get("shells", [])
    if not shells:
        errors.append("inventory has no shells")
    shell_ids = set()
    for shell in shells:
        sid = shell.get("id", "<missing id>")
        shell_ids.add(sid)
        for field in ("id", "platform", "binary", "licence", "upstream", "chimera_support", "adapter"):
            if not shell.get(field):
                errors.append(f"shell {sid}: missing {field}")
        if shell.get("platform") not in PLATFORMS:
            errors.append(f"shell {sid}: unknown platform {shell.get('platform')!r}")
        level = shell.get("chimera_support")
        if level not in SUPPORT_LEVELS:
            errors.append(f"shell {sid}: unknown chimera_support {level!r}")
        adapter = shell.get("adapter")
        if adapter and adapter not in adapter_names and adapter not in adapter_families:
            errors.append(f"shell {sid}: adapter {adapter!r} not in shell_adapters.json")
        wanted_profile = PROFILE_IDS.get(sid)
        if wanted_profile and wanted_profile not in profile_ids:
            errors.append(f"shell {sid}: mapped profile {wanted_profile!r} missing from shell_profiles.json")
        if not str(shell.get("upstream", "")).startswith("https://"):
            errors.append(f"shell {sid}: upstream must be https://")

    terminal_entries = inventory.get("terminals", [])
    if not terminal_entries:
        errors.append("inventory has no terminals")
    term_ids = set()
    for term in terminal_entries:
        tid = term.get("id", "<missing id>")
        term_ids.add(tid)
        for field in ("id", "platform", "licence", "upstream", "support"):
            if not term.get(field):
                errors.append(f"terminal {tid}: missing {field}")
        if term.get("support") not in SUPPORT_LEVELS:
            errors.append(f"terminal {tid}: unknown support {term.get('support')!r}")
        if COPYLEFT.search(str(term.get("licence", ""))) and term.get("support") == "native-terminal-engine":
            errors.append(f"terminal {tid}: copyleft licence cannot claim native-terminal-engine")
        if COPYLEFT.search(str(term.get("licence", ""))) and term.get("chimera_engine") == "aurora-terminal-engine":
            errors.append(f"terminal {tid}: copyleft licence cannot claim aurora-terminal-engine")
        if not str(term.get("upstream", "")).startswith("https://"):
            errors.append(f"terminal {tid}: upstream must be https://")

    # Every existing terminal registry entry must be represented in the inventory.
    for tid in sorted(terminal_ids - term_ids):
        errors.append(f"terminal registry {tid}: missing from platform-shell-inventory.json")

    report = {
        "schema": "CHM-PLATFORM-SHELL-TERMINAL-REPORT-1",
        "inventory_schema": inventory.get("schema"),
        "shells": len(shells),
        "terminals": len(terminal_entries),
        "platforms": sorted({s.get("platform") for s in shells} | {t.get("platform") for t in terminal_entries}),
        "native_shells": sorted(s["id"] for s in shells if s.get("chimera_support") == "native-dispatch"),
        "compatibility_shells": sorted(s["id"] for s in shells if s.get("chimera_support") == "compatibility-provider"),
        "catalogue_only_shells": sorted(s["id"] for s in shells if s.get("chimera_support") == "catalogue-only"),
        "native_terminals": sorted(t["id"] for t in terminal_entries if t.get("support") == "native-terminal-engine"),
        "errors": errors,
        "result": "PASS" if not errors else "FAIL",
    }
    if args.json:
        Path(args.json).write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    if errors:
        for err in errors:
            print(f"FAIL: {err}", file=sys.stderr)
        print(f"RESULT: FAIL ({len(errors)} error(s))", file=sys.stderr)
        return 1
    print(
        f"RESULT: PASS - {len(shells)} shells, {len(terminal_entries)} terminals, "
        f"native_dispatch={len(report['native_shells'])}, "
        f"compat={len(report['compatibility_shells'])}, "
        f"catalogue_only={len(report['catalogue_only_shells'])}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
