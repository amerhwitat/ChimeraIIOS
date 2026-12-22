# Unified Koronos command runtime

All three OS repositories use the same dispatcher at `tools/commands/unified_command_runtime.py`.

## Execute Linux commands

```sh
python3 tools/commands/unified_command_runtime.py capabilities
python3 tools/commands/unified_command_runtime.py providers
python3 tools/commands/unified_command_runtime.py run --provider linux grep -n TODO README.md
python3 tools/commands/unified_command_runtime.py run --provider auto uname -a
python3 tools/commands/unified_command_runtime.py shell bash
```

The dispatcher recognizes a shared Linux command namespace (coreutils, findutils,
grep/sed/awk, procps, util-linux, iproute2, networking, archive, storage and
diagnostic utilities). It does **not** pretend that a catalog entry is an installed
binary. On Linux, the command is resolved from the real host PATH, preserving the
installed GNU/util-linux implementation and its options. BusyBox and Toybox
applets are detected as real providers. On Windows, Linux commands can be routed
through WSL using `wsl.exe --exec COMMAND ARG...`; WSL must be installed and the
requested utility must exist in its distribution. On macOS, the Linux provider
must be supplied by a Linux VM/container integration or the command must be
installed as a native macOS utility; the dispatcher does not silently claim a
Linux kernel is present.

## Provider selection

- `--provider auto`: real host executable, Linux provider for recognized Linux
  utilities, BusyBox/Toybox applet, then the small portable fallback builtins.
- `--provider linux`: require Linux userland (native Linux or WSL on Windows).
- `--provider native`: require an executable on the current host PATH.
- `--provider busybox` / `--provider toybox`: require that actual multicall provider.

External processes are always launched with an argv vector; no shell-string
interpolation or `shell=True` is used. Shell scripts and shell-language semantics
are provided only by launching an installed Bash/sh/Zsh/Fish/PowerShell/CMD
interpreter, not by translating one shell language into another.

## Native Koronos limitation

This is the shared hosted/runtime integration. A freestanding Koronos kernel still
needs Linux ABI compatibility (ELF loader, syscalls, process model, signals,
pipes, PTYs, VFS permissions, device nodes and drivers) before Linux ELF binaries
can run natively. Linux-only kernel interfaces (for example mount namespaces,
netlink, eBPF, ioctl and block-device control) also require the matching kernel
subsystems. A provider being installed is not proof of option-level conformance.

Run `python3 -m unittest discover -s tests/commands -v`.
