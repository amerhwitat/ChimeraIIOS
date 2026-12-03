# Chimera II OS native conversion report

Generated from in-tree catalogues and real test outputs. Levels are never upgraded by inference.

## Commands

- Native multicall commands implemented: **50**
- Declared native catalogue entries: **90** (not in this multicall runtime: **90**; they may be separate native tools)
- Compatibility-catalogued names: **311** (no native binary; resolve to compatibility providers)

### Conformance runs

| ABI | runner | passed | total |
| --- | --- | --- | --- |
| aarch64 | qemu-aarch64-static | 55 | 56 |
| riscv64 | qemu-riscv64-static | 55 | 56 |
| x86_64 | native | 56 | 56 |

### Native commands

| command | implemented | aarch64 | riscv64 | x86_64 |
| --- | --- | --- | --- | --- |
| `[` | yes | not-run | not-run | not-run |
| `arch` | yes | not-run | not-run | not-run |
| `basename` | yes | not-run | not-run | not-run |
| `cat` | yes | not-run | not-run | not-run |
| `clear` | yes | not-run | not-run | not-run |
| `cp` | yes | not-run | not-run | not-run |
| `cut` | yes | not-run | not-run | not-run |
| `date` | yes | not-run | not-run | not-run |
| `dirname` | yes | not-run | not-run | not-run |
| `echo` | yes | not-run | not-run | not-run |
| `env` | yes | not-run | not-run | not-run |
| `expr` | yes | not-run | not-run | not-run |
| `false` | yes | not-run | not-run | not-run |
| `head` | yes | not-run | not-run | not-run |
| `hostname` | yes | not-run | not-run | not-run |
| `id` | yes | not-run | not-run | not-run |
| `ln` | yes | not-run | not-run | not-run |
| `logname` | yes | not-run | not-run | not-run |
| `ls` | yes | not-run | not-run | not-run |
| `mkdir` | yes | not-run | not-run | not-run |
| `mktemp` | yes | not-run | not-run | not-run |
| `mv` | yes | not-run | not-run | not-run |
| `nl` | yes | not-run | not-run | not-run |
| `nproc` | yes | not-run | not-run | not-run |
| `printenv` | yes | not-run | not-run | not-run |
| `printf` | yes | not-run | not-run | not-run |
| `pwd` | yes | not-run | not-run | not-run |
| `readlink` | yes | not-run | not-run | not-run |
| `realpath` | yes | not-run | not-run | not-run |
| `rm` | yes | not-run | not-run | not-run |
| `rmdir` | yes | not-run | not-run | not-run |
| `seq` | yes | not-run | not-run | not-run |
| `sleep` | yes | not-run | not-run | not-run |
| `sort` | yes | not-run | not-run | not-run |
| `stat` | yes | not-run | not-run | not-run |
| `sync` | yes | not-run | not-run | not-run |
| `tail` | yes | not-run | not-run | not-run |
| `tee` | yes | not-run | not-run | not-run |
| `test` | yes | not-run | not-run | not-run |
| `touch` | yes | not-run | not-run | not-run |
| `tr` | yes | not-run | not-run | not-run |
| `true` | yes | not-run | not-run | not-run |
| `tty` | yes | not-run | not-run | not-run |
| `uname` | yes | not-run | not-run | not-run |
| `uniq` | yes | not-run | not-run | not-run |
| `unlink` | yes | not-run | not-run | not-run |
| `uptime` | yes | not-run | not-run | not-run |
| `wc` | yes | not-run | not-run | not-run |
| `whoami` | yes | not-run | not-run | not-run |
| `yes` | yes | not-run | not-run | not-run |

### Declared native names outside the multicall runtime

`chimera`, `chmctl`, `chimeractl`, `chimera-help`, `chimera-info`, `chimera-shell`, `chimera-doctor`, `chimera-update`, `chimera-install`, `koronosctl`, `spitfirectl`, `jasperctl`, `spotnikctl`, `nucleusctl`, `hivectl`, `korectl`, `aegisctl`, `auroractl`, `chimera-user`, `chimera-group`, `chimera-service`, `chimera-network`, `chimera-storage`, `chimera-boot`, `chimera-kernel`, `chimera-modprobe`, `chimera-nbit`, `chimera-neural`, `chimera-biometric`, `chimera-db`, `chimera-registry`, `chimera-security`, `chimera-log`, `chimera-diagnostics`, `chimera-package`, `chimera-apache`, `chimera-iso`, `chimera-live`, `chimera-vm`, `chimera-cpu`, `chimera-elf`, `chimera-asm`, `chimera-risc`, `chimera-cisc`, `chimera-hybrid`, `chimera-p2p`, `chimera-sync`, `chimera-ad`, `chimera-domain`, `chimera-policy`, `chimera-permissions`, `chimera-audit`, `chimera-firewall`, `chimera-storagectl`, `chimera-device`, `chimera-driver`, `chimera-kmod`, `chimera-firmware`, `chimera-display`, `chimera-wayland`, `chimera-session`, `chimera-packagekit`, `chimera-container`, `chimera-kubernetes`, `chimera-openshift`, `chimera-apachectl`, `chimera-php`, `chimera-java`, `chimera-node`, `chimera-python`, `chimera-cpp`, `chimera-rust`, `chimera-asm64`, `chimera-disasm`, `chimera-llm`, `chimera-rnn`, `chimera-vector`, `chimera-tensor`, `chimera-128d`, `chimera-hdc`, `chimera-terminal`, `chimera-terminals`, `chimera-shell-ar`, `chimera-locale`, `chimera-ss64`, `chimera-background`, `chimera-gpu-driver-manager`, `chimera-hardware-drivers`, `chimera-driver-panel`, `chimera-audio-drivers`

## Instruction sets

- Architectures in `isa/isa_database.json`: **104**
- Architectures with imported instruction forms: **15**
- Catalogued instruction records: **1613**
- Architecture levels: catalog-only=90, decoded=3, encoded=10, executed=1, executed-subset=1

### Architectures with forms or execution

| architecture | forms | encoded | executed | level | engine/decoder |
| --- | --- | --- | --- | --- | --- |
| 6502 | 12 | 12 | 0 | encoded |  |
| 8051 | 9 | 9 | 0 | encoded |  |
| aarch64 | 16 | 16 | 0 | decoded | src/isa/unified_isa.cpp decode_aarch64 |
| arm32 | 10 | 10 | 0 | encoded |  |
| arm32-thumb | 3 | 3 | 0 | encoded |  |
| avr | 9 | 9 | 0 | encoded |  |
| chimera-c8192 | 5 | 5 | 0 | executed | src/isa/chimera_isa.cpp execute() |
| m68k | 9 | 9 | 0 | encoded |  |
| mips32 | 13 | 13 | 0 | encoded |  |
| powerpc | 11 | 11 | 0 | encoded |  |
| riscv32/riscv64 | 1459 | 1459 | 42 | executed-subset | tools/isa/rv32_machine.py (Python RV32Machine) |
| riscv64 | 30 | 30 | 0 | decoded | src/isa/unified_isa.cpp decode_riscv64 |
| s390x | 4 | 4 | 0 | encoded |  |
| x86-64 | 13 | 13 | 0 | decoded | src/isa/unified_isa.cpp decode_x86_64 |
| z80 | 10 | 10 | 0 | encoded |  |

### RV32 execution evidence

- Unit-tested mnemonics: **42** (+2 expected-trap cases)
- Official suite `riscv-arch-test`: status **not-run**, conformance claim **False**
- Native Koronos execution of these opcodes is **not** claimed; the execution engine is the in-tree RV32 machine model.

