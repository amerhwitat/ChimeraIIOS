#!/usr/bin/env python3
"""Build an evidence-preserving Koronos userspace integration bundle.

This imports Linux command names, script runtimes, Arabic aliases, ISA metadata,
and desktop session contracts. It never upgrades catalogue membership into a
claim that an executable, ISA backend, or native desktop is working.
"""
from __future__ import annotations
import argparse, hashlib, json, re, shlex
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

def read(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))

def norm(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.strip().lower()).strip("-")

def quote(value: str) -> str:
    return "'" + value.replace("'", "'\\''") + "'"

def first_existing(root: Path, candidates: list[str]) -> Path:
    for candidate in candidates:
        path = root / candidate
        if path.is_file():
            return path
    raise FileNotFoundError("none of the source files exist: " + ", ".join(candidates))

def build(rootfs: Path | None = None, source_root: Path = ROOT):
    commands_path = first_existing(source_root, [
        "system/commands/chimera-command-list.json",
        "runtime/catalogues/commands/chimera-command-list.json",
        "vendor/chimera-ii-os/source/system/commands/chimera-command-list.json"
    ])
    aliases_path = first_existing(source_root, [
        "config/i18n/arabic-command-aliases.json",
        "runtime/catalogues/commands/arabic-command-aliases.json",
        "system/commands/chimera-arabic.json",
        "vendor/chimera-ii-os/source/system/commands/chimera-arabic.json",
        "vendor/chimera-ii-os/source/config/i18n/arabic-command-aliases.json"
    ])
    isa_path = first_existing(source_root, [
        "isa/isa_database.json", "runtime/catalogues/isa/isa_database.json",
        "vendor/chimera-ii-os/source/isa/isa_database.json"
    ])
    backend_path = first_existing(source_root, [
        "tools/isa/architecture-backends.json",
        "vendor/chimera-ii-os/source/tools/isa/architecture-backends.json"
    ])
    commands = read(commands_path)
    aliases = read(aliases_path)
    command_registry_path = None
    for candidate in ["config/linux-command-registry.json",
                      "vendor/chimera-ii-os/source/config/linux-command-registry.json"]:
        if (source_root / candidate).is_file():
            command_registry_path = source_root / candidate
            break
    command_registry = read(command_registry_path) if command_registry_path else {"groups": {}}
    isa = read(isa_path)
    backends = read(backend_path)
    native_path = None
    for candidate in [
        "system/commands/native-multicall-commands.txt",
        "runtime/catalogues/commands/native-multicall-commands.txt",
        "vendor/chimera-ii-os/source/system/commands/native-multicall-commands.txt"
    ]:
        if (source_root / candidate).is_file():
            native_path = source_root / candidate
            break
    native = set()
    if native_path is not None:
        native = {line.strip() for line in native_path.read_text(encoding="utf-8").splitlines()
                  if line.strip() and not line.lstrip().startswith("#")}
    linux = sorted(set(commands.get("linux_bash", [])), key=lambda x: (x.lower(), x))
    command_rows = []
    for name in linux:
        if name in native:
            status = "native-multicall-source-listed; runtime-conformance-not-implied"
            provider = "chimera-cmd"
        elif name in {"alias", "bg", "bind", "break", "builtin", "case", "cd", "command",
                      "continue", "declare", "dirs", "eval", "exec", "exit", "export",
                      "fg", "function", "getopts", "hash", "history", "jobs", "local",
                      "logout", "popd", "pushd", "read", "readonly", "return", "set",
                      "shift", "shopt", "source", "suspend", "times", "trap", "type",
                      "ulimit", "umask", "unalias", "unset", "wait", "while", "for"}:
            status = "shell-builtin-or-syntax; shell-provider-required"
            provider = "posix-shell-or-bash-provider"
        else:
            status = "catalogued; provider-required-or-unavailable"
            provider = "not-selected"
        command_rows.append({"name": name, "namespace": "linux_bash",
                             "status": status, "provider": provider})
    alias_rows = []
    known = set(native)
    registry_commands = set()
    for group in command_registry.get("groups", {}).values():
        registry_commands.update(group)
    known.update(registry_commands)
    for namespace in ("linux_bash", "macos_core", "windows_cmd_core", "powershell_core",
                      "vbscript_core", "sql_server_core", "native_chimera"):
        known.update(commands.get(namespace, []))
    alias_inputs = [(aliases_path, aliases)]
    for candidate in ["system/commands/chimera-arabic.json",
                      "vendor/chimera-ii-os/source/system/commands/chimera-arabic.json"]:
        path = source_root / candidate
        if path.is_file() and path != aliases_path:
            alias_inputs.append((path, read(path)))
    merged_aliases = {}
    alias_conflicts = []
    for alias_path, alias_data in alias_inputs:
        alias_source = alias_data.get("aliases", [])
        if isinstance(alias_source, dict):
            alias_source = [{"name": alias, "command": command,
                             "description": "Imported Arabic command alias"}
                            for command, alias in alias_source.items()]
        elif alias_source and isinstance(alias_source[0], dict) and "command" not in alias_source[0]:
            alias_source = [{"name": alias, "command": command,
                             "description": "Imported Arabic command alias"}
                            for alias, command in alias_source[0].items()]
        for row in alias_source:
            name, target = row["name"], row["command"]
            previous = merged_aliases.get(name)
            if previous and previous["command"] != target:
                alias_conflicts.append({"name": name, "preferred": previous["command"],
                                        "alternate": target,
                                        "preferred_source": previous["source"],
                                        "alternate_source": str(alias_path.relative_to(source_root))})
                continue
            merged_aliases[name] = {"name": name, "command": target,
                                    "description": row.get("description", ""),
                                    "source": str(alias_path.relative_to(source_root))}
    for row in sorted(merged_aliases.values(), key=lambda item: item["name"]):
        name, target = row["name"], row["command"]
        command = re.split(r"\s+", target.strip(), maxsplit=1)[0]
        alias_rows.append({"name": name, "command": target,
                           "description": row["description"], "source": row["source"],
                           "target_command": command,
                           "target_status": "catalogued" if command in known else
                                            "external-provider-required-or-unavailable"})
    arch_rows = []
    for row in isa.get("architectures", []):
        if not isinstance(row, list) or len(row) < 8:
            continue
        arch_id, cls, family, bits, status, encoding, source, forms = row[:8]
        backend_key = norm(str(arch_id)).replace("-", "_")
        backend = backends.get("architectures", {}).get(backend_key)
        backend_status = "backend-not-listed"
        if backend:
            execution = backend.get("execution", "provider-required")
            backend_status = "provider-required" if "provider" in execution else execution
        arch_rows.append({"id": arch_id, "class": cls, "family": family,
                          "word_bits": bits, "catalog_status": status,
                          "instruction_forms": forms, "backend_status": backend_status})
    sessions = []
    session_dir = ROOT / "desktop/sessions"
    if session_dir.exists():
        for path in sorted(session_dir.glob("*.json")):
            if path.name.endswith("schema.json"):
                continue
            data = read(path)
            sessions.append({
                "id": data.get("id", path.stem), "name": data.get("name", path.stem),
                "status": data.get("status", "unavailable"),
                "host_preview": data.get("host_preview", {}),
                "target": data.get("target", {}),
                "acceptance": data.get("acceptance", [])
            })
    script_sources = []
    script_extensions = {".sh", ".bash", ".py", ".pl", ".rb", ".ps1", ".cmd", ".bat",
                         ".awk", ".lua", ".tcl", ".sql", ".js", ".mjs", ".php", ".r"}
    excluded_parts = {".git", ".github", ".chimera-fix-backups", "build", "dist",
                      "node_modules", "__pycache__", "vendor"}
    for root_name in ("scripts", "tools", "boot", "installer", "system", "rootfs"):
        scan_root = source_root / root_name
        if not scan_root.is_dir():
            continue
        for path in sorted(scan_root.rglob("*")):
            if not path.is_file() or path.suffix.lower() not in script_extensions:
                continue
            relative_path = path.relative_to(source_root)
            if excluded_parts.intersection(relative_path.parts):
                continue
            raw = path.read_bytes()
            first_line = raw.splitlines()[0].decode("utf-8", errors="replace") if raw else ""
            if first_line.startswith("#!"):
                interpreter = first_line[2:].strip()
            elif path.suffix.lower() in {".py"}:
                interpreter = "python3"
            elif path.suffix.lower() in {".ps1"}:
                interpreter = "pwsh"
            elif path.suffix.lower() in {".pl"}:
                interpreter = "perl"
            elif path.suffix.lower() in {".rb"}:
                interpreter = "ruby"
            elif path.suffix.lower() in {".cmd", ".bat"}:
                interpreter = "cmd.exe"
            elif path.suffix.lower() == ".awk":
                interpreter = "awk"
            elif path.suffix.lower() == ".lua":
                interpreter = "lua"
            elif path.suffix.lower() == ".tcl":
                interpreter = "tclsh"
            elif path.suffix.lower() == ".sql":
                interpreter = "database-client-required"
            elif path.suffix.lower() in {".js", ".mjs"}:
                interpreter = "node"
            elif path.suffix.lower() == ".php":
                interpreter = "php"
            elif path.suffix.lower() == ".r":
                interpreter = "Rscript"
            else:
                interpreter = "sh"
            script_sources.append({
                "path": str(relative_path),
                "interpreter": interpreter,
                "sha256": hashlib.sha256(raw).hexdigest(),
                "status": "source-present; target-runtime-and-execution-unverified"
            })
    script_runtimes = [
        {"id":"posix-sh","interpreters":["/bin/sh","sh"],"status":"runtime-required"},
        {"id":"bash","interpreters":["/bin/bash","bash"],"status":"runtime-required"},
        {"id":"dash","interpreters":["dash"],"status":"runtime-required"},
        {"id":"zsh","interpreters":["zsh"],"status":"optional-provider-required"},
        {"id":"python3","interpreters":["/usr/bin/env python3"],"status":"optional-provider-required"},
        {"id":"perl","interpreters":["/usr/bin/env perl"],"status":"optional-provider-required"},
        {"id":"ruby","interpreters":["/usr/bin/env ruby"],"status":"optional-provider-required"},
        {"id":"node","interpreters":["/usr/bin/env node"],"status":"optional-provider-required"},
        {"id":"awk","interpreters":["awk"],"status":"provider-required"},
        {"id":"lua","interpreters":["lua"],"status":"optional-provider-required"},
        {"id":"tcl","interpreters":["tclsh"],"status":"optional-provider-required"},
        {"id":"php","interpreters":["php"],"status":"optional-provider-required"},
        {"id":"r","interpreters":["Rscript"],"status":"optional-provider-required"},
        {"id":"sql","interpreters":["sqlite3","psql"],"status":"database-client-required"},
        {"id":"powershell","interpreters":["pwsh","powershell"],"status":"foreign-runtime-required"}
    ]
    manifest = {
        "schema":"KORONOS-USERSPACE-INTEGRATION-1",
        "product":"Koronos",
        "targets":{
            "ChimeraIIOS":{"role":"freestanding-kernel-and-native-userspace","status":"native-user-runtime-incomplete"},
            "OctavianOS":{"role":"native-ISO-distribution-and-desktop-packaging","status":"native-desktop-acceptance-pending"},
            "LinuxKoronos":{"role":"Linux-hosted-runtime-adapter","status":"host-kernel-services;not-freestanding"}
        },
        "commands":{
            "source":str(commands_path.relative_to(source_root)),
            "linux_bash_catalogue_count":len(linux),
            "native_multicall_source_list_count":len(native),
            "registry_source":str(command_registry_path.relative_to(source_root)) if command_registry_path else None,
            "registry_group_counts":{name:len(values) for name,values in command_registry.get("groups",{}).items()},
            "registry_unique_command_count":len(registry_commands),
            "rows":command_rows
        },
        "arabic_aliases":{
            "sources":[str(path.relative_to(source_root)) for path, _ in alias_inputs],
            "source":str(aliases_path.relative_to(source_root)),
            "opt_in":aliases.get("opt_in","CHIMERA_ARABIC_COMMANDS=1"),
            "count":len(alias_rows),"conflicts":alias_conflicts,"rows":alias_rows
        },
        "script_runtimes":{"policy":"Interpreter presence is required; script catalogue presence is not execution evidence.",
                           "source_inventory_count":len(script_sources),
                           "source_inventory":script_sources,
                           "runtimes":script_runtimes},
        "isa":{
            "source":str(isa_path.relative_to(source_root)),"architecture_count":len(arch_rows),
            "instruction_form_count":len(isa.get("instructions",[])),
            "execution_candidate_count":isa.get("execution_model",{}).get("candidate_count",0),
            "policy":"Catalog and candidate rows are not proof of complete encoder, decoder, emulator or native execution support.",
            "architectures":arch_rows
        },
        "desktops":{
            "source":"desktop/sessions/*.json",
            "profiles":sessions,
            "policy":"Host GTK/web previews are not native Koronos compositor acceptance."
        },
        "resolution_policy":[
            "Koronos native implementation with passing target conformance",
            "licensed source-built provider for target architecture",
            "explicitly installed ABI-compatible foreign runtime",
            "documented host adapter",
            "fail closed with command-not-found or unsupported-option"
        ],
        "security":{
            "privileged_operations_require_capability":True,
            "never_shell_interpolate_arguments":True,
            "never_execute_unknown_isa_bytes":True,
            "catalogue_membership_does_not_grant_execution":True
        }
    }
    if rootfs is not None:
        share = rootfs / "usr/share/koronos"
        profile = rootfs / "etc/profile.d"
        (share / "commands").mkdir(parents=True, exist_ok=True)
        (share / "isa").mkdir(parents=True, exist_ok=True)
        profile.mkdir(parents=True, exist_ok=True)
        (share / "koronos-userspace-integration.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        (share / "commands/linux-bash-provider-ledger.json").write_text(
            json.dumps(manifest["commands"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        (share / "commands/script-provider-ledger.json").write_text(
            json.dumps(manifest["script_runtimes"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        (share / "isa/architecture-provider-ledger.json").write_text(
            json.dumps(manifest["isa"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        lines = [
            "# Generated from all imported Koronos Arabic alias catalogues.",
            "# Opt in per interactive shell: CHIMERA_ARABIC_COMMANDS=1",
            'if [ "${CHIMERA_ARABIC_COMMANDS:-0}" = "1" ]; then'
        ]
        for row in alias_rows:
            lines.append("  alias " + quote(row["name"]) + "=" + quote(row["command"]))
        lines.append("fi")
        (profile / "koronos-arabic-aliases.sh").write_text("\n".join(lines) + "\n", encoding="utf-8")
        (share / "desktop-session-provider-ledger.json").write_text(
            json.dumps(manifest["desktops"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifest

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--rootfs", type=Path)
    parser.add_argument("--source-root", type=Path, default=ROOT)
    parser.add_argument("--check-only", action="store_true")
    args = parser.parse_args()
    result = build(None if args.check_only else args.rootfs, args.source_root.resolve())
    print("Koronos userspace integration inventory:")
    print(f"  Linux commands catalogued: {result['commands']['linux_bash_catalogue_count']}")
    print(f"  Arabic aliases: {result['arabic_aliases']['count']}")
    print(f"  Script sources inventoried: {result['script_runtimes']['source_inventory_count']}")
    print(f"  ISA architectures: {result['isa']['architecture_count']}")
    print(f"  ISA instruction forms: {result['isa']['instruction_form_count']}")
    print(f"  Desktop profiles: {len(result['desktops']['profiles'])}")
    print("  Status: inventory/package integration only; runtime acceptance remains separate")
if __name__ == "__main__":
    main()
