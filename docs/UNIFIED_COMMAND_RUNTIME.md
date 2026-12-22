# Unified Koronos command runtime

The three Koronos-family repositories share `tools/commands/unified_command_runtime.py`.

## Run

```sh
python3 tools/commands/unified_command_runtime.py capabilities
python3 tools/commands/unified_command_runtime.py providers
python3 tools/commands/unified_command_runtime.py run uname -a
python3 tools/commands/unified_command_runtime.py run ls .
python3 tools/commands/unified_command_runtime.py shell bash
```

The adapter implements portable builtins: `pwd`, `echo`, `true`, `false`, `uname`,
`whoami`, `hostname`, `date`, `ls`, `cat`, `mkdir`, `cp`, `mv`, `rm`, and `clear`.
Other commands run only when an executable exists on the host. External invocations
use an argument vector; no command string is passed through a host shell.

Aliases include `dir`, `ll`, `type`, `Get-Content`, `copy`, `Copy-Item`, `move`,
`Move-Item`, `del`, `erase`, `Remove-Item`, and `cls`. These are command aliases,
not PowerShell/CMD/Bash syntax emulation.

`providers` reports installed Bash, sh, zsh, fish, PowerShell and CMD providers.
`shell NAME` starts only an installed provider. No foreign kernel, shell language,
privilege escalation or absent provider is emulated.

Run `python3 -m unittest discover -s tests/commands -v`.
This hosted utility is not a Koronos kernel shell, bare-metal terminal, or proof
of device-driver or ISO acceptance.