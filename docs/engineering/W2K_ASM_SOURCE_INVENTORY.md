# W2K-ASM reference inventory and clean-room port plan

**Reference intake:** conversation attachment `W2K-ASM.txt` (27,751,702 bytes; extracted text; 921k+ lines reported by the file service). This is a large concatenation of assembly listings, not a single coherent module or a verified complete Windows 2000 source tree. The attachment contains Microsoft- and IBM-copyright notices. Preserve the attachment unchanged outside ordinary Git history; record its SHA-256 and licensing/provenance decision before any source-derived implementation is distributed.

## What the inspected excerpts actually contain

The attached text includes, among other material:

1. **x86 user-mode critical-section routines**: enter, leave, and try-enter paths. The implementation uses an atomic lock-count protocol, owner-thread identity, recursion count, optional bounded spinning, and a wait/unwait slow path. The source also exposes lock-prefixed instruction sites through a table for patching/inspection.
2. **Kernel interrupt and dispatch paths**: interrupt-object dispatch, chained dispatch, synchronization at an interrupt-associated IRQL, spin-lock acquisition/release, and dispatcher-database unlock paths that may request or perform a context switch.
3. **x87 floating-point emulation**: instruction-group dispatch tables, effective-address decoding, arithmetic operation selection, special-value handling (empty stack, infinity, NaN, denormal), exception-mask behavior, and exception delivery/state save.
4. **Dynamic vtable / tear-off thunks**: separate Alpha and PowerPC implementations. The Alpha thunk patches instruction immediates at initialization; the PowerPC listing uses generated thunk entries and function-pointer tables, with a comment that its table is preset rather than truly dynamic.
5. **Exception/trap state handling**: trap-frame and floating-point state save/restore, user-mode exception dispatch, and return paths.

These are distinct architectural and subsystem examples. Their presence does **not** establish that every listing is Windows 2000-specific, complete, mutually compatible, or licensed for reuse.

## Porting rules

- Treat the attachment as a behavioral and architectural reference only until legal review approves a specific reuse scope. Do not copy Microsoft/IBM implementation text, macros, tables, or instruction sequences into this repository.
- Implement clean-room equivalents from independently written specifications and tests. Preserve this inventory's terminology only where it describes externally observable behavior.
- Do not map x86, Alpha, or PowerPC register conventions onto the native CHM ABI or Linux host ABI. Each target requires an explicit calling convention, object format, relocation model, stack alignment, preserved-register set, and unwind contract.
- Do not claim Windows NT/2000 binary or source compatibility from similar algorithms.
- For kernel interrupt paths, keep interrupt-context work bounded and non-blocking; defer waits, allocation, logging, and general tracing to a safe context. Define IRQL/priority semantics only if the target kernel has a real equivalent.
- For synchronization, specify the lock state machine and memory-ordering contract independently. Test owner recursion, contention, try-enter failure, bounded spin exhaustion, waiter registration/wakeup races, owner validation, and destruction/lifetime races.
- For floating point, define supported instruction coverage, exact precision/rounding, x87 stack/tag behavior, status/control words, exception priority/masking, and save/restore semantics before implementing an emulator. Host floating-point operations alone are not proof of x87 compatibility.
- For generated thunks, validate bounds, alignment, relocation/immediate patching, instruction-cache synchronization, ABI preservation, and table lifetime. Prefer typed compiler-generated stubs or a documented portable dispatch layer over writable executable memory.

## Required traceability before claiming a port

Create a per-routine ledger with source file/module name (when present), source page/line locator, architecture, ABI, observable behavior, license status, clean-room implementation path, test ID, and acceptance result. Mark each claim `observed`, `inferred`, or `not present in attachment`. The current excerpts establish the categories above but do not by themselves establish a complete routine inventory or source page numbering.

## Acceptance gates

- **Critical sections:** multithreaded stress, recursion, try-lock, owner errors, bounded spin, waiter wakeup/no-lost-wakeup, and sanitizer/race instrumentation where available.
- **Interrupt/dispatch:** nested and chained IRQs, spurious IRQs, bounded ISR duration, no blocking or unsafe logging in IRQ context, synchronization lock ordering, and deferred dispatch/context switch tests.
- **Floating point:** table-driven opcode coverage, memory/register forms, signed zero, infinities, QNaN/SNaN, denormals, masked/unmasked exceptions, rounding modes, and architectural state round-trips against an independently licensed oracle.
- **Thunks:** ABI conformance on every supported architecture, IUnknown/tear-off receiver selection, table bounds, relocation correctness, concurrent initialization, and executable-memory policy.
- **Release:** run all supported BIOS/UEFI QEMU lanes and native build/ISO gates on the final PR head; physical-device acceptance remains a separate hardware lab gate.

## Current status

This is a source inventory and implementation plan, not an implementation or compatibility claim. The existing native Koronos work and Linux-hosted Koronos runtime remain distinct. Do not merge a PR solely because this document was added; merge only after the actual code and required CI/acceptance gates pass.
