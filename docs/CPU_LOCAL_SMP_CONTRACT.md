# CPU-local SMP contract

The CPU-local ABI is deliberately separate from AP startup. The BSP calls
`chimera_cpu_local_init(count, bsp_apic_id)` once while other CPUs are quiescent.
Each AP startup path must obtain its hardware APIC ID, map it to a preassigned
logical ID with `chimera_cpu_local_register_ap`, and call
`chimera_cpu_local_bind` on that AP before publishing it online or entering
scheduler/DPC code.

The first machine word of `chimera_cpu_local` is a self pointer and is read as
`GS:0`. The current implementation writes IA32_GS_BASE (0xC0000101) directly;
it does not use SWAPGS. Interrupt entry/exit code must preserve this contract.
Logical IDs are dense in [0, cpu_count), while APIC IDs are hardware identifiers
and must not be used as array indexes.

This change provides the data model, mapping, binding primitive, and host tests.
It does not yet wire the AP trampoline to a C AP entry point, initialize per-AP
IDTs/timer state, or schedule DPC callbacks on APs. Those remain explicit
acceptance items; the existing SMP overlap self-test is not proof of those paths.
