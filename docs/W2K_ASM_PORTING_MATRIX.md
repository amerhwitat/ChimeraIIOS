# W2K-ASM and Linux reference porting matrix

## Source assessment

The supplied `W2K-ASM.txt - Notepad.pdf` is a heterogeneous historical corpus, not a single Windows 2000 kernel source tree or a directly buildable project. Its extracted material includes graphics/image conversion routines (for example DIB dithering), legacy VGA bank-switching routines, VDM instruction/fault emulation, flat 32-to-16-bit thunk-generation guidance, and debugger/source correlation notes. These components have different execution environments and cannot safely be bulk-assembled into Koronos.

Some graphics examples contain explicit placeholder device-detection routines. The thunk documentation assumes legacy Windows module loading, segmented selectors and kernel32 support. VDM emulation handles privileged or virtualized instruction behavior. These are not native Koronos kernel APIs.

## Porting classes

| Corpus area | Destination | Required treatment | Acceptance |
|---|---|---|---|
| DIB dithering / color conversion | Portable graphics library | Reimplement the algorithm in portable C/C++; no Windows segment registers or GDI dependencies | Golden image fixtures, bounds tests, deterministic output |
| VGA bank switching | Optional legacy display adapter | Do not use raw I/O-port routines as a generic driver; require PCI/device identity, resource ownership and a supported device profile | Hardware-specific emulator tests and physical device validation |
| VDM opcode/fault emulation | Isolated compatibility VM | Emulate privileged instructions and faults in a sandbox; never execute guest privileged I/O directly on the host | Instruction conformance, privilege isolation, fault-injection tests |
| 32-to-16 flat thunks | Optional legacy application ABI layer | Recreate only the required API boundary with explicit marshaling; no Windows kernel32/selector assumptions in the Koronos kernel | ABI layout tests, pointer validation, cross-boundary fuzzing |
| Kernel/interrupt/context routines | Koronos kernel architecture layer | Reimplement semantics against Koronos interrupt, scheduler, locking and memory APIs; do not transplant Windows internal structures | Architecture-specific tests, preemption/SMP evidence |
| Debugger .cod/source notes | Developer tooling | Use symbol/line metadata for diagnostics only | Symbol-to-source mapping tests |

## Required import discipline

1. Keep the original PDF immutable and record its SHA-256 and provenance.
2. Extract individual routines into a reviewed inventory with page, module, symbol, architecture, calling convention and dependency notes.
3. Record whether each routine is kernel-mode, user-mode, VDM-only, graphics-only or build/debug documentation.
4. Classify licensing and copyright before importing source text. Do not copy Microsoft-owned implementation code wholesale into the OS.
5. Prefer clean-room reimplementation from documented behavior and tests. Preserve original names only as compatibility references.
6. Every port must include a Koronos-native API boundary, tests and a build target; an inventory row is not an implementation.

## Linux kernel reference boundary

The requested Linux `v7.2.2` reference was not verified in this pass: the upstream `torvalds/linux` Git ref lookup for `refs/tags/v7.2.2` returned 404. Do not silently substitute `master`, another release or a release-candidate branch and label it v7.2.2. Pin a verified upstream tag/commit before version-specific comparison.

The Linux subsystem comparison should be performed in bounded slices:
- architecture entry and CPU bring-up: `arch/x86/`, `arch/arm64/`, `arch/riscv/`;
- memory and executable loading: `mm/`, `fs/exec.c`, `fs/binfmt_elf.c`;
- task lifecycle and scheduler: `kernel/fork.c`, `kernel/exit.c`, `kernel/sched/`, `kernel/smp.c`;
- initramfs and init: `init/main.c`, `init/initramfs.c`;
- VFS and storage: `fs/`, `include/linux/fs.h`;
- drivers: `drivers/base/`, `drivers/net/`, `drivers/gpu/`, `sound/`.

For each slice, record the exact upstream commit, relevant symbols, Koronos counterpart, behavioral delta, license, tests and evidence. Linux is an architectural reference; it is not a drop-in implementation for Koronos' microkernel/user-space service boundary.

## Release rule

No W2K compatibility, Linux ABI parity, native driver or kernel subsystem may be marked complete until the actual implementation is compiled and its subsystem-specific tests pass. Native boot and physical hardware claims require corresponding runtime evidence.
