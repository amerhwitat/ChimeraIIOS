#!/usr/bin/env python3
"""Verify the native multicall allowlist exactly matches real C dispatch cases."""
from __future__ import annotations
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
allowlist_path = ROOT / "system/commands/native-multicall-commands.txt"
source_path = ROOT / "src/chimera-command-compat/chimera-cmd.c"

allowed = {
    line.strip().casefold()
    for line in allowlist_path.read_text(encoding="utf-8").splitlines()
    if line.strip() and not line.lstrip().startswith("#") and line.strip() not in {"[", "]"}
}
if not allowed:
    raise SystemExit("native multicall allowlist is empty")
if len(allowed) != sum(
    1 for line in allowlist_path.read_text(encoding="utf-8").splitlines()
    if line.strip() and not line.lstrip().startswith("#") and line.strip() not in {"[", "]"}
):
    raise SystemExit("native multicall allowlist contains duplicate command names")

source = source_path.read_text(encoding="utf-8")
dispatch = {name.casefold() for name in re.findall(r'!strcmp\(cmd,\s*"([^"]+)"\)', source)}
dispatch.discard("chimera-cmd")
dispatch.discard("[")  # POSIX test alias; not a separate manifest command.
missing = sorted(allowed - dispatch)
extra = sorted(dispatch - allowed)
if missing or extra:
    raise SystemExit(f"native multicall C dispatch mismatch: missing={missing} extra={extra}")
print(f"NATIVE_MULTICALL_CONTRACT_OK commands={len(allowed)}")
