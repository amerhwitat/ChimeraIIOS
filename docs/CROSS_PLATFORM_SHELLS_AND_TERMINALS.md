# Cross-platform shells and terminal applications

## Goal and support contract

ChimeraIIOS exposes one shell/profile registry and one terminal-application
registry. The registries describe upstream projects and porting work; they do
not assert that every listed executable is installed or runs on Koronos.

A shell is **supported** only after a target-native build and interactive tests
cover startup, line editing, quoting, pipelines, redirection, scripts, exit
status, signals, child processes, job control (where claimed), Unicode, and
clean shutdown. A terminal emulator is supported only after its renderer,
keyboard/mouse input, Unicode/IME, resize, clipboard policy, PTY/session backend,
and child lifecycle work on the native Aurora/Koronos interfaces.

## Shell inventory

| Family | Candidate shells | Native Chimera path |
|---|---|---|
| POSIX/Bourne | sh, dash, BusyBox ash, bash, yash | Native ELF providers; sh is the script baseline |
| Bourne extensions | zsh, ksh93, mksh, oksh | Independent ports; preserve each shell's syntax |
| C shell | csh, tcsh | Separate C-shell parsers and builtins |
| Modern interactive | fish, Elvish, Nushell | Independent language/runtime ports; not POSIX aliases |
| Python hybrid | xonsh | Requires a compatible Python runtime |
| Windows automation | PowerShell 7 (pwsh) | Requires a compatible .NET runtime and native process/PTY APIs |
| Windows batch | cmd.exe syntax | Implement a clean-room Chimera CMD-compatible interpreter; do not copy proprietary cmd.exe |

Windows PowerShell 5.1 and cmd.exe are operating-system components, not
redistributable open-source ports. The Chimera adapters intentionally resolve
PowerShell to `pwsh` and CMD syntax to `chimera-cmd`; they must never launch
host Windows executables by accident. PowerShell 7 is cross-platform but
depends on .NET, and PowerShell pipelines exchange objects rather than POSIX
byte streams.

macOS users commonly use zsh, bash, and fish. The shell languages themselves
are portable candidates; Apple's proprietary Terminal.app is not a shell and
is not redistributed. iTerm2 is a separate macOS Cocoa application and needs
a UI/API port before it can run on Koronos.

## Terminal and session inventory

- Cross-platform source candidates: Alacritty, WezTerm, Rio, Contour.
- Linux desktop terminals: Foot, Kitty, Ghostty, XTerm, GNOME Terminal,
  Konsole, Ptyxis, GNOME Console, XFCE Terminal, Tilix, Terminator, MATE
  Terminal, QTerminal, Sakura, Terminology, LXTerminal, Black Box.
- Windows frontend candidate: Windows Terminal. Its Windows ConPTY/WinUI
  integration must be replaced with Chimera's PTY/session and native UI APIs.
- macOS frontend candidate: iTerm2. Its Cocoa/macOS integration requires a
  port; Apple's Terminal.app remains proprietary and catalog-only.
- Electron candidates: Tabby and Hyper require a compatible Electron/Chromium
  runtime and native PTY bridge.
- Multiplexers, not terminal emulators: tmux, GNU Screen, Zellij. They depend
  on robust PTYs, process groups, signals, and session persistence.

A frontend being cross-platform upstream does not mean its display backend or
process model already works in Chimera. The current registry keeps this
distinction in `support_state` and leaves `verified_artifact=false` until
native build and runtime evidence exist.

## Native porting architecture

1. **Kernel TTY/PTY:** bounded input queues, canonical and raw modes, termios
   subset, controlling terminal, foreground process group, hangup and resize.
2. **Session service:** create/attach/detach sessions, launch processes, route
   stdin/stdout/stderr, deliver signals, enforce user/session permissions.
3. **Process runtime:** executable loader, ELF ABI, fork/exec or equivalent
   spawn semantics, wait/reap, environment, file descriptors, pipes and
   process groups.
4. **Filesystem/runtime:** path resolution, permissions, symlinks, mounts,
   temporary files, user home, locale, Unicode and terminal device nodes.
5. **Display frontend:** native Aurora/Wayland window, font shaping, GPU
   renderer, clipboard policy, keyboard layout/IME, mouse, resize and
   accessibility.
6. **Shell adapters:** per-shell argv, startup files, environment, syntax,
   history and completion; never translate one shell's script language by
   relabeling another shell.
7. **Compatibility providers:** .NET for PowerShell, Python for xonsh, Electron
   for Tabby/Hyper. Each provider must itself be ported and tested.

## Current implementation status

- Catalogs expanded with Linux, Windows, macOS and cross-platform candidates.
- Shell profile and adapter metadata staged into the target rootfs.
- `chimera-shell-launch` added as a target launcher; it fails explicitly when
  a requested provider is missing.
- Desktop entries are now emitted only when the corresponding executable is
  present in the target rootfs.
- Existing source importer builds its existing eight shell candidates; the
  expanded catalog does not make additional shells mandatory or installed.
- No PowerShell/.NET, Python/xonsh, clean-room CMD, Electron, iTerm2,
  Windows Terminal, tmux/screen/Zellij or other new terminal port is claimed
  complete by these metadata changes.

## Acceptance matrix

For every shell: native executable hash, ABI/syscall report, `-c` smoke,
interactive prompt, command sequence, script test, pipes/redirection,
environment, Unicode, exit status, Ctrl-C, child reaping, and no CPU-burning
idle wait.

For every terminal frontend: launch from Aurora, PTY creation, echo and
canonical/raw input, Unicode and wide glyphs, resize/SIGWINCH equivalent,
scrollback, clipboard restrictions, child exit, terminal reset, and repeat
session. For multiplexers additionally test detach/reattach, multiple panes,
session persistence and dead-client recovery.

Release metadata must bind every passing result to the exact target ELF,
terminal executable, rootfs/ISO digest, architecture, configuration and test
logs. Catalog presence alone never passes an acceptance gate.

## Upstream references

- Bash: https://git.savannah.gnu.org/git/bash.git/
- Zsh: https://github.com/zsh-users/zsh
- fish: https://github.com/fish-shell/fish-shell
- dash: https://git.kernel.org/pub/scm/utils/dash/dash.git/
- BusyBox: https://busybox.net/
- KornShell: https://github.com/ksh93/ksh
- mksh: https://github.com/MirBSD/mksh
- Nushell: https://github.com/nushell/nushell
- PowerShell: https://github.com/PowerShell/PowerShell
- Alacritty: https://github.com/alacritty/alacritty
- WezTerm: https://github.com/wez/wezterm
- Rio: https://github.com/raphamorim/rio
- Windows Terminal: https://github.com/microsoft/terminal
- iTerm2: https://github.com/gnachman/iTerm2
- Tabby: https://github.com/Eugeny/tabby
- Hyper: https://github.com/vercel/hyper
- tmux: https://github.com/tmux/tmux
- Zellij: https://github.com/zellij-org/zellij


## Additional inventory from the platform survey

The registry also tracks the following terminal frontends and host-specific families discovered during the expanded survey:

- Cross-platform: Warp, Extraterm, Wave Terminal.
- macOS: cmux.
- Linux desktop: Guake, Yakuake, Tilda, rxvt-unicode, Zutty, and suckless st.
- Windows: ConEmu, Cmder, and mintty.

These entries are candidate records only. Their native UI toolkits, graphics backends, host console APIs, runtime dependencies and PTY bridges must be replaced or ported to Chimera interfaces. In particular, Cmder is a Windows-oriented bundle rather than a standalone terminal emulator; it must not be presented as a native Chimera binary. All added artifacts remain unverified.

## Critical shell runtime limitation

The existing C++ shell dispatcher still routes external commands through the C library `popen()` path. That is not proof of a Koronos-native spawn/exec implementation. Before marking external commands or imported shells usable, replace that hosted-process dependency with the native process/session API, validated argv/environment handling, file-descriptor plumbing, wait/reap, signal delivery and PTY attachment. The current COM1 input ring is a serial console input path, not a general multi-session PTY subsystem. A native terminal frontend must not be enabled until the kernel exposes the full PTY/session contract.
