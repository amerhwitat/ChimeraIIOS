# CPU-local SMP contract

The BSP calls `chimera_cpu_local_init(count, bsp_apic_id)` while other CPUs are
quiescent. Each AP startup path obtains its hardware APIC ID, maps it to a
preassigned logical ID with `chimera_cpu_local_register_ap`, and calls
`chimera_cpu_local_bind` on that AP before publishing it online or entering
scheduler/DPC code.

The first machine word of `chimera_cpu_local` is a self pointer and is read as
`GS:0`. The current x86-64 implementation writes IA32_GS_BASE (0xC0000101)
directly; it does not use SWAPGS. Interrupt entry/exit code must preserve this
contract. Before GS binding, `chimera_cpu_local_current()` never dereferences
GS:0: it resolves the executing CPU from IA32_GS_BASE only if that points to a
registered block, otherwise from the local APIC ID (x2APIC MSR 0x802 or CPUID
initial APIC ID), returning `nullptr` before `chimera_cpu_local_init` completes.
Logical IDs are dense in [0, cpu_count), while APIC IDs are hardware
identifiers and must not be used as array indexes.

## Per-CPU priority and interrupt nesting

ABI 2 appends the software IRQL field after the pre-existing CPU-local members,
preserving the offsets already consumed by the GS:0 assembly contract.
`chimera_irql_raise` only accepts a strictly higher level and returns the
previous level; `chimera_irql_lower` restores that saved level or a lower one.
Levels are software scheduler/dispatch priorities, not a replacement for
masking hardware interrupt sources or programming the local APIC TPR.

`chimera_interrupt_enter/leave` maintain a per-CPU nesting count using atomic
operations. Underflow and overflow are rejected. The caller must pair every
successful enter with exactly one leave on the same CPU. These primitives are
host-tested for isolation between logical CPUs and invalid transitions.

## Explicit acceptance boundary

The AP startup path now has a C entry that registers and binds CPU 1, and its
DPC callback checks logical/APIC identity before publishing completion. The
existing two-vCPU handshake is a bring-up self-test, not a general scheduler.

This ABI change does **not** by itself install a private IDT or local timer on
each AP, configure FPU/XSAVE state, mask/unmask APIC vectors at IRQL boundaries,
or provide SMP task migration/load balancing. Those remain separate acceptance
gates and must not be inferred from host tests.
