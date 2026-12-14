#!/usr/bin/env python3
"""Build an auditable native/shell/compatibility capability manifest."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

NATIVE_FALLBACK = {"pwd", "echo", "ls", "cp", "mv", "touch", "mkdir", "rm", "cat",
                   "clear", "whoami", "hostname", "date", "true", "false"}
SHELL = set("""alias bg break builtin caller case cd command continue declare dirs eval exec
exit export fc fg for function getopts hash help history if jobs let local logout
mapfile popd printf pushd read readarray readonly return select set shift shopt
source suspend test times trap type ulimit umask unalias unset until wait while""".split())
PLATFORM_ARRAYS = {
    "linux_bash": "linux_bash", "macos": "macos_core",
    "windows_cmd": "windows_cmd_core", "powershell": "powershell_core",
    "vbscript": "vbscript_core", "sql_server": "sql_server_core",
    "chimera_native": "native_chimera",
}


def names(value):
    for item in value if isinstance(value, list) else []:
        if isinstance(item, str) and item.strip():
            yield item.strip()
        elif isinstance(item, dict) and item.get("name"):
            yield str(item["name"]).strip()


def read_native_allowlist(path: Path) -> set[str]:
    """Read the exact compiled multicall allowlist; never infer native support from catalog presence."""
    if not path.is_file():
        return set(NATIVE_FALLBACK)
    result = set()
    for raw in path.read_text(encoding="utf-8").splitlines():
        value = raw.strip()
        if value and not value.startswith("#") and value not in {"[", "]"}:
            result.add(value)
    if not result:
        raise ValueError(f"native command allowlist is empty: {path}")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    root = args.root.resolve()
    base = root / "system/commands/chimera-command-list.json"
    ss64_path = root / "system/commands/ss64-command-catalog.json"
    arabic_path = root / "system/commands/ss64-command-catalog.ar.json"
    registry_path = root / "tools/commands/os-command-runtime.json"
    native_path = root / "system/commands/native-multicall-commands.txt"
    output = args.output or root / "system/commands/command-runtime-capabilities.json"

    source = json.loads(base.read_text(encoding="utf-8"))
    native = {item.casefold() for item in read_native_allowlist(native_path)}
    rows = {}
    for platform, key in PLATFORM_ARRAYS.items():
        for name in names(source.get(key, [])):
            norm = name.casefold()
            row = rows.setdefault(norm, {"name": name, "platforms": [], "source_urls": []})
            if platform not in row["platforms"]:
                row["platforms"].append(platform)

    # Keep compiled multicall entries represented even if a catalogue refresh omits them.
    for name in sorted(native):
        row = rows.setdefault(name, {"name": name, "platforms": [], "source_urls": []})
        if "chimera_native" not in row["platforms"]:
            row["platforms"].append("chimera_native")

    if ss64_path.exists():
        try:
            ss64 = json.loads(ss64_path.read_text(encoding="utf-8"))
            for platform, data in ss64.get("platforms", {}).items():
                for item in data.get("commands", []):
                    name = str(item.get("name", "")).strip()
                    if not name:
                        continue
                    norm = name.casefold()
                    row = rows.setdefault(norm, {"name": name, "platforms": [], "source_urls": []})
                    if platform not in row["platforms"]:
                        row["platforms"].append(platform)
                    url = item.get("source")
                    if url and url not in row["source_urls"]:
                        row["source_urls"].append(url)
        except (OSError, json.JSONDecodeError) as exc:
            print(f"warning: ignoring invalid SS64 cache: {exc}")

    arabic = {}
    if arabic_path.exists():
        try:
            arabic = json.loads(arabic_path.read_text(encoding="utf-8")).get("commands", {})
        except (OSError, json.JSONDecodeError) as exc:
            print(f"warning: ignoring invalid Arabic cache: {exc}")
    for key, value in arabic.items():
        name = str(value.get("name", key)) if isinstance(value, dict) else str(key)
        norm = name.casefold()
        row = rows.setdefault(norm, {"name": name, "platforms": [], "source_urls": []})
        if not row["platforms"]:
            row["platforms"].append("ss64-catalog")

    registry_modes = {}
    if registry_path.exists():
        try:
            registry = json.loads(registry_path.read_text(encoding="utf-8"))
            for group, info in registry.get("providers", {}).items():
                for name in info.get("commands", []):
                    norm = str(name).casefold()
                    row = rows.setdefault(norm, {"name": str(name), "platforms": [], "source_urls": []})
                    if group not in row["platforms"]:
                        row["platforms"].append(group)
                    registry_modes[norm] = (info.get("mode", "compatibility-provider-required"),
                                             info.get("runtime", group))
        except (OSError, json.JSONDecodeError) as exc:
            print(f"warning: ignoring invalid command runtime registry: {exc}")

    commands = []
    for key, row in sorted(rows.items()):
        if key in native:
            mode, provider = "native", "chimera-cmd"
        elif key in SHELL:
            mode, provider = "shell-builtin", "chimera-shell"
        elif key in registry_modes:
            declared, runtime = registry_modes[key]
            mode = "native-provider-required" if declared in ("native", "native-when-present") else declared
            provider = runtime
        else:
            mode = "compatibility-provider-required"
            if any(p in row["platforms"] for p in ("windows_cmd", "powershell", "vbscript")):
                provider = "windows-compat-runtime"
            elif any(p in row["platforms"] for p in ("linux_bash", "macos")):
                provider = "darwin-or-posix-provider"
            else:
                provider = "platform-runtime-not-selected"
        label = arabic.get(key)
        if isinstance(label, dict):
            label = label.get("label")
        commands.append({
            "name": row["name"], "platforms": sorted(row["platforms"]), "mode": mode,
            "provider": provider, "arabic_label": label,
            "source_urls": sorted(set(row["source_urls"]))
        })

    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps({
        "schema": "CHM-COMMAND-RUNTIME-CAPABILITIES-1",
        "policy": "Catalog presence does not mean a binary or implementation exists. Native entries are read from system/commands/native-multicall-commands.txt and backed by src/chimera-command-compat/chimera-cmd.c; all other external commands require the named runtime/provider.",
        "native_binary": "rootfs/usr/bin/chimera-cmd",
        "native_allowlist": str(native_path.relative_to(root)),
        "native_command_count": len(native),
        "command_count": len(commands),
        "mode_counts": {mode: sum(c["mode"] == mode for c in commands)
                        for mode in sorted({c["mode"] for c in commands})},
        "commands": commands
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Generated command capability manifest: {len(commands)} commands; native={len(native)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
