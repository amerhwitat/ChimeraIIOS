# W2K-ASM Reference Port Register for Koronos

Status: engineering port map; not a claim that the referenced Windows 2000 code has been compiled or that every subsystem below is implemented.

## Source boundary

`W2K-ASM Notepad.txt.pdf` is a mixed Windows 2000 kernel/assembly reference corpus, not a buildable source tree or a single project. The `SwapContext` material on printed PDF pages 256–258 is 32-bit x86 MASM. It must not be assembled into Koronos' x86-64 kernel unchanged. Treat it as architectural study material; implement original code against Koronos-owned interfaces. Do not copy proprietary source into the repositories. Any Linux-derived implementation must retain its applicable SPDX/license notices and pass compatibility review before redistribution.

## Port map: Windows concepts to Koronos-owned interfaces

| W2K concept in the reference | Koronos target abstraction | Porting rule / acceptance evidence |
|---|---|---|
| `SwapContext`: save/restore nonvolatile registers and stack | `koronos_preempt_yield`, x86-64 interrupt/context-switch assembly, per-thread saved context | Preserve SysV AMD64 callee-saved registers, stack alignment, interrupt frame and IRETQ semantics; test two independent stacks and timer preemption |
| Dispatcher/context-swap spinlocks | scheduler lock plus address-space/thread lifetime references | Define lock ordering and prove the outgoing address space cannot be reclaimed before switch completion; add SMP stress before enabling multiple CPUs |
| `ThState` / ready-thread transitions | Koronos thread/process state machine | Validate legal transitions, single-runner ownership, exit/reap and wakeup races |
| Exception-list and APC state | architecture exception/unwind state plus deferred per-thread callbacks | Keep exception/unwind state per thread; do not emulate Windows SEH/APC layouts in the native ABI |
| DPC-active check and deferred work | interrupt-safe deferred-work queue | IRQ handlers enqueue bounded work; workers run outside hard interrupt context; test queue overflow and shutdown |
| NPX / CR0 floating-point switching | x86-64 FXSAVE/FXRSTOR or XSAVE/XRSTOR selected from CPUID/XCR0 | Never copy the 32-bit CR0/NPX sequence; test isolation of x87/SSE/AVX state and unsupported-feature fallback |
| Kernel stack and TSS `ESP0` update | per-thread kernel stack and per-CPU TSS/RSP0 | Validate stack bounds, guard pages and privilege-transition stack on every CPU |
| TEB pointer and segment descriptor update | Koronos TLS/thread-local storage ABI | Use the documented x86-64 FS/GS model; keep Windows TEB only inside a future Windows compatibility personality |
| Performance counter accumulation | monotonic per-thread CPU-time accounting | Use invariant/validated counters or timer accounting; test migration and counter wrap |
| Configuration Manager / registry | typed Koronos configuration service and persistent store | Define schema, transactions, permissions, recovery and UTF-8; never interpret Windows registry hive bytes as Koronos-native state |
| WDM IRP / NDIS request lifecycle | Koronos asynchronous I/O and network-device APIs | Port semantics, not structures or binary layouts; require exact hardware match, DMA/IOMMU safety and packet-path tests |

## Current Koronos evidence boundary

The x86-64 preemptive scheduler prototype and its dedicated QEMU gate are useful evidence for kernel-task context switching, stack isolation, PIT-driven preemption and task interleaving when that gate is actually run. They do not establish:

- userspace process scheduling, full PID lifecycle, blocking I/O or signal/exception delivery;
- SMP scheduling, per-CPU run queues, migration or inter-processor interrupts;
- production FPU/XSAVE ownership, address-space reclamation, robust priority inheritance or complete deferred-work semantics;
- a Windows-compatible WDM/NDIS runtime or a Linux kernel-module ABI.

Keep the cooperative callback scheduler and the preemptive kernel-task prototype distinct until the native process scheduler has independent acceptance evidence.

## Driver acquisition and activation policy

A hardware catalogue or AI-recommended package is not an installed driver. Driver discovery may collect PCI/USB/ACPI identifiers, upstream source references, versions, SPDX/license data, signatures and SHA-256 hashes. It must not compile or load untrusted code automatically.

A driver may be offered for installation only after:
1. exact device and subsystem matching;
2. source provenance and license review;
3. reproducible build and cryptographic integrity verification;
4. ABI, DMA/IOMMU, interrupt, power-management and hot-unplug review;
5. isolated hardware or emulator tests with a known-good fallback;
6. explicit per-device user approval.

Retain the previous known-good driver and its signed manifest. Rollback must restore the complete previous package/configuration atomically and must not overwrite firmware or device state without a separately verified recovery path. A generic PCI descriptor without a working probe/start implementation remains inventory metadata, not a bound driver.

## Release rule

Do not mark a port-map row complete from source presence, a catalogue entry, a compile-only result or a hosted Linux adapter. Mark it implemented only after native tests exercise the relevant behavior; mark it production-qualified only after boot/runtime acceptance on the target hardware class.
