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

The dispatcher loads the canonical Linux/Bash command catalog when the repository
vendors it, plus a conservative fallback namespace covering coreutils, findutils,
grep/sed/awk, procps, util-linux, iproute2, networking, archive, storage and
diagnostic utilities. A catalog entry is a name, not proof that a binary is present.

On Linux, commands resolve from the real host PATH, preserving installed GNU and
distribution-specific implementations and their full options. BusyBox and Toybox
applets are detected as real providers. On Windows, Linux commands route through
WSL with argument-preserving `wsl.exe --exec bash -c ...` invocation. On macOS,
and as a Windows fallback, an explicit Linux container can be selected by setting
`KORONOS_LINUX_CONTAINER_IMAGE` to an already trusted image name and installing
Docker or Podman. The container receives the current working directory at `/work`.
Without WSL or that configured container provider, Linux-only commands are reported
unavailable rather than simulated.

## Provider selection

- `--provider auto`: native executable, Linux provider for catalogued Linux
  utilities, BusyBox/Toybox applet, then portable fallback builtins.
- `--provider linux`: require Linux userland (native Linux, WSL, or configured container).
- `--provider native`: require an executable on the current host PATH.
- `--provider busybox` / `--provider toybox`: require that actual multicall provider.

External processes are launched with argument vectors. The WSL path uses a fixed
Bash program and passes the command and arguments as positional parameters; no
user command is interpolated into a shell program. Shell scripts and shell-language
semantics are provided only by launching an installed interpreter, not by
translating one shell language into another.

## Native Koronos limitation

This is the shared hosted/runtime integration. A freestanding Koronos kernel still
needs Linux ABI compatibility (ELF loader, syscalls, process model, signals,
pipes, PTYs, VFS permissions, device nodes and drivers) before Linux ELF binaries
can run natively. Linux-only kernel interfaces (mount namespaces, netlink, eBPF,
ioctl and block-device control) also require the matching kernel subsystems.
Provider presence is not proof of option-level conformance.

Run `python3 -m unittest discover -s tests/commands -v`.
