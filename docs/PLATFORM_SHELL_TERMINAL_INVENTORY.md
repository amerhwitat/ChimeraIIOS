# Platform shell and terminal inventory

Chimera II OS tracks interactive shells and terminal emulators from Linux,
Windows and macOS in one machine-readable file:

- `system/terminals/platform-shell-inventory.json` — authoritative inventory.
- `system/terminal/shell_adapters.json` — executable adapters used by
  `chimera_terminald`.
- `userland/shell/shell_profiles.json` — startup and syntax profiles consumed by
  the shell.
- `system/terminals/chimera-terminals.json` — terminal package registry used by
  the installer.

## Licence policy

Third-party shells and terminals remain third-party programs. Chimera II OS:

1. never copies GPL, LGPL, AGPL or proprietary implementation text into its own
   sources or ISO;
2. records the licence and upstream URL for every entry;
3. marks an entry `native-dispatch` only when the in-tree Chimera shell owns the
   command line for that profile, and `native-terminal-engine` only when the
   in-tree Aurora terminal engine is the renderer;
4. otherwise selects a named `compatibility-provider` or leaves the entry
   `catalogue-only`.

The validator fails closed if a copyleft terminal claims the native engine, if an
adapter is missing, or if a profile referenced by the inventory is absent from
`shell_profiles.json`.

## Verification

```bash
python3 tools/terminals/check-platform-shell-inventory.py \
  --json system/terminals/platform-shell-inventory-report.json
```

Current result: `RESULT: PASS - 30 shells, 32 terminals, native_dispatch=25,
compat=4, catalogue_only=1`.

## Coverage summary

| Platform | Shells | Terminals |
| --- | --- | --- |
| Linux | sh, bash, zsh, dash, ash, ksh, mksh, pdksh, csh, tcsh, fish, nu, elvish, xonsh, yash, rc, oil, es | foot, alacritty, kitty, wezterm, ptyxis, gnome-terminal, konsole, xfce4-terminal, terminator, xterm, gnome-console, tilix, mate-terminal, qterminal, sakura, terminology, lxterminal, blackbox-terminal, ghostty, rxvt-unicode, st |
| Windows | powershell, windows-powershell, cmd, git-bash, cygwin-bash, wsl | windows-terminal, windows-console-host, conemu, mintty |
| macOS | macos-zsh, macos-bash, macos-sh, macos-tcsh, macos-fish, macos-nu | terminal-app, iterm2, alacritty-macos, kitty-macos, wezterm-macos, ghostty-macos, hyper |

## Native conversion boundary

The in-tree `userland/shell/chimera_shell.cpp` is a real dispatcher: it parses a
line, resolves builtins and external commands, and reports a real exit status.
It does **not** implement Bash/Zsh/Fish grammar. The inventory therefore calls
those entries `native-dispatch` (the command line is Chimera's) and never claims
full syntax compatibility. A shell that needs its upstream parser is marked
`compatibility-provider` and its implementation is not copied.
