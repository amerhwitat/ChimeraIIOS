#!/usr/bin/env python3
"""Best-effort command translation across Linux/Windows/macOS.

Uses system/terminal/command_translation.json. This is NOT a claim of perfect
semantic equivalence for every flag; unmapped commands pass through unchanged.
"""
from __future__ import annotations
import argparse, json, shlex
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MAP = ROOT / "system/terminal" / "command_translation.json"


def load():
    return json.loads(MAP.read_text(encoding="utf-8"))


def normalize_os(name: str) -> str:
    n = (name or "").strip().lower()
    aliases = {
        "linux": "linux", "gnu/linux": "linux",
        "mac": "macos", "macos": "macos", "osx": "macos", "mac os x": "macos", "darwin": "macos",
        "win": "windows", "windows": "windows", "win32": "windows", "cmd": "windows", "powershell": "windows",
    }
    if n not in aliases:
        raise SystemExit(f"unsupported os: {name} (expected linux|macos|windows)")
    return aliases[n]


def index_entries(data):
    by_canonical = {e["canonical"]: e for e in data["translations"]}
    rev = {}
    for e in data["translations"]:
        for os_name in ("linux", "macos", "windows"):
            cmd = e.get(os_name, "")
            if not cmd:
                continue
            head = cmd.split()[0].lower()
            rev.setdefault((os_name, head), []).append(e)
    return by_canonical, rev


def translate_command(cmd: str, src: str, dst: str, data=None) -> dict:
    data = data or load()
    src, dst = normalize_os(src), normalize_os(dst)
    if src == dst:
        return {"ok": True, "src": src, "dst": dst, "input": cmd, "output": cmd, "mapped": False, "note": "same OS"}
    by_canonical, rev = index_entries(data)
    raw = cmd.strip()
    if not raw:
        return {"ok": True, "src": src, "dst": dst, "input": cmd, "output": cmd, "mapped": False, "note": "empty"}
    try:
        parts = shlex.split(raw, posix=(src != "windows"))
    except ValueError:
        parts = raw.split()
    head = parts[0].lower() if parts else ""
    candidates = rev.get((src, head), [])
    best = None
    for e in candidates:
        src_cmd = e[src]
        src_parts = src_cmd.split()
        if [p.lower() for p in parts[:len(src_parts)]] == [p.lower() for p in src_parts]:
            if best is None or len(src_parts) > len(best[src].split()):
                best = e
    if best is None:
        e = by_canonical.get(head)
        if e:
            best = e
    if best is None:
        return {"ok": True, "src": src, "dst": dst, "input": cmd, "output": cmd, "mapped": False, "note": "no mapping; passthrough"}
    src_parts = best[src].split()
    dst_cmd = best[dst]
    extra = parts[len(src_parts):] if [p.lower() for p in parts[:len(src_parts)]] == [p.lower() for p in src_parts] else parts[1:]
    if best["canonical"] == "print_working_dir" and dst == "windows":
        out = "cd"
    else:
        out = dst_cmd + (" " + " ".join(extra) if extra else "")
    return {"ok": True, "src": src, "dst": dst, "input": cmd, "output": out, "mapped": True, "canonical": best["canonical"], "note": best.get("notes", "")}


def main(argv=None):
    ap = argparse.ArgumentParser(description="Translate common commands across Linux/Windows/macOS (best-effort).")
    ap.add_argument("command", nargs="?", help="Command to translate")
    ap.add_argument("--from", dest="src", required=True, help="Source OS: linux|macos|windows")
    ap.add_argument("--to", dest="dst", required=True, help="Target OS: linux|macos|windows")
    ap.add_argument("--json", action="store_true", help="Emit JSON")
    ap.add_argument("--map", action="store_true", help="Print mapping file path")
    args = ap.parse_args(argv)
    if args.map:
        print(MAP)
        return 0
    if not args.command:
        ap.error("command is required unless --map is used")
    r = translate_command(args.command, args.src, args.dst)
    if args.json:
        print(json.dumps(r, ensure_ascii=False))
    else:
        print(r["output"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
