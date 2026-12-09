# Shared command catalogue federation

ChimeraIIOS remains the canonical source for the cross-platform command namespace catalogue and reviewed UTF-8 Arabic command aliases:

- `system/commands/chimera-command-list.json` — Linux/Bash, macOS, Windows CMD, PowerShell and other distinct namespaces.
- `config/i18n/arabic-command-aliases.json` — opt-in Arabic aliases.
- `system/commands/native-multicall-commands.txt` — the audited native multicall command allowlist.
- `tools/commands/install-command-providers.sh` — Linux provider package installation and package outcome report.
- `tools/commands/audit-command-catalog.py` and `tools/commands/generate_runtime_manifest.py` — host/provider and runtime capability reporting.

OctavianOS and LinuxKoronos now vendor the canonical catalogue and alias registry under `catalogs/`, with local tools to:
1. audit which Linux/Bash names resolve to an executable on the current host;
2. generate an opt-in UTF-8 Bash/Zsh alias file from the reviewed Arabic registry;
3. report missing providers instead of creating fake executables.

The copies are snapshots, not automatically synchronized submodules. When the canonical catalogue changes, update the vendored copies and compare their content hashes in CI.

## Evidence and limits

The source audit snapshot records 301 Linux/Bash entries and 12 reviewed Arabic aliases. It separately records platform namespaces and native/provider status. A PATH hit only establishes that an executable name is present. It does not establish option-level compatibility, license provenance, correct semantics, privilege safety, or ABI/runtime conformance.

The native multicall allowlist contains 50 command names. Do not treat all 301 Linux/Bash names, 90 Native Chimera namespace entries, or 284 provider associations as native binaries. The provider report and executable conformance tests are the authority for release claims. Unavailable commands must remain unavailable until a reviewed package or native implementation is actually built and tested.

LinuxKoronos is currently a Linux-hosted runtime: the Linux kernel and its userland supply host commands. The freestanding Koronos kernel needs separate syscalls, process/runtime integration, VFS, drivers and native command ports before it can claim those tools as native Koronos commands.
