# W2K-ASM compatibility port — initial portable subset

## Corpus inventory

The Library source used for this mapping is `W2K-ASM.txt` (SHA-256
`571f1dac4266746b2675c046fe894bc01ea0ad0f391579140b1716558a8f4086`,
27,754,496 bytes, 921,434 lines). It is a mixed corpus containing architecture-
specific assembly (including Alpha and x86/MASM-style modules), kernel RTL,
interrupt, context-switch and spin-lock routines, display/graphics helpers,
library stubs, tables, symbol maps and explanatory text. It is not a complete
Windows 2000 source tree and does not include all private NT headers, build
scripts, linker inputs or a complete target toolchain.

Representative source families located in the corpus include:
- RTL byte-swap and memory-compare routines;
- interlocked operations and critical-section/spin-lock routines;
- interrupt, context, processor and VDM routines;
- GDI/display helpers, including dithering, stretch and VFLAT modules;
- loader, thunk, string and library initialization helpers.

## What this change implements

`compat/w2k/w2k_compat.hpp` is a clean-room C++17 semantic port of a small,
architecture-neutral subset:
- 16/32/64-bit byte swapping;
- equal-prefix memory comparison;
- interlocked increment, decrement, exchange and compare-exchange;
- acquire/release spin lock;
- forward/reverse bit scans;
- checked unsigned 64-bit addition.

The behavior is tested under host C++17 with multi-threaded contention. These
helpers are not a drop-in NT ABI, do not reproduce Windows calling conventions,
and are not yet wired into the freestanding kernel scheduler, interrupt path,
or native syscall layer.

## Build and validation

Run:

```sh
tools/w2k-compat/build-portable-primitives.sh
```

The source corpus includes MASM directives and private includes such as
`ks386.inc`, `callconv.inc`, and kernel-specific structure definitions. A
GNU assembler alone cannot assemble those sources as-is. Each assembly module
must be separately classified by architecture, dependencies, privilege level,
calling convention and license/provenance before a matching MASM-compatible
toolchain or clean-room port is selected. No claim is made that all 921,434
lines have been compiled or integrated by this subset.
