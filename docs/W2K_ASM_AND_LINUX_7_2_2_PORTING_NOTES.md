# W2K-ASM and Linux v7.2.2 implementation notes

This note records implementation lessons from the user-supplied W2K-ASM.txt - Notepad.pdf and the Linux v7.2.2 source reference. It is an engineering map, not a claim that Windows 2000 or Linux kernel binaries/ABIs can be loaded by Koronos.

## 1. Assembly and privilege-transition lessons from W2K-ASM

The supplied PDF includes x86 kernel-mode assembly for the V86 transition path (Ki386SetupAndExitToV86Code). The excerpt demonstrates these invariants:

- Preserve the caller's nonvolatile register context before constructing a transition frame.
- Reserve local storage and a trap frame on the active kernel stack.
- Align the floating-point save area to a 16-byte boundary before using FXSAVE-related state.
- Initialize segment selectors and trap-frame fields deliberately; the excerpt explicitly warns that the top frame for a user-mode thread must be a user-mode frame.
- Save the original stack/TEB-related state and arrange the return path through the exception-exit mechanism rather than returning through an ordinary C call.

Koronos must implement these as its own documented x86-64 entry/exit contract: a defined register-save layout, stack alignment, privilege-level validation, user/kernel frame distinction, and tested return path. The 32-bit V86 routine is historical reference material, not code to transplant into the x86-64 kernel.

## 2. Driver lifecycle and I/O invariants from W2K-ASM

The PDF's I/O-manager and PnP bugcheck descriptions identify failure classes that should become Koronos driver tests:

- Invalid IRP or device-object pointers passed to dispatch/completion paths.
- Insufficient IRP stack locations before forwarding an operation.
- IRQL changes across a driver dispatch call.
- Invalid completion status or a cancel routine still installed at completion.
- Outstanding device references during deletion.
- Duplicate or invalid PnP physical-device objects.

Koronos equivalents should enforce request ownership, bounded per-stack dispatch state, stable interrupt-priority contracts, single completion, cancellation teardown, reference-counted device lifetime, and unique device identity. These are behavioral invariants; Windows object structures and IRP layouts are not a Koronos ABI.

## 3. Encoding distinction

The supplied PDF also contains legacy Windows code-page tables (including DBCS lead-byte, MBTABLE/WCTABLE and ENCODEPAGE-style data). Those tables are useful when importing old Windows text, but they are not a UTF-8 implementation and must not become the native text ABI.

The OS text contract is UTF-8 for shell input/output, command metadata, JSON and application text. Rendering must additionally implement Unicode shaping, combining marks, bidirectional ordering and font fallback. RTL is a presentation/layout property; it must not reverse command bytes, filenames, paths, or ISA tokens.

## 4. Linux v7.2.2 source comparison targets

Use the pinned Linux v7.2.2 release as a behavior and architecture reference, then port only the required protocol/state-machine concepts behind Koronos HAL:

| Subsystem | Linux reference path | Koronos port contract |
|---|---|---|
| PCI discovery | drivers/pci/, include/linux/pci.h | Enumerate functions, validate BARs/IDs, own resources and bind only after a successful probe |
| Intel e1000e | drivers/net/ethernet/intel/e1000e/ | Exact PCI ID match, MMIO, DMA rings, IRQ/NAPI-like RX/TX service, link/reset and teardown |
| Realtek r8169 | drivers/net/ethernet/realtek/ | Exact device match, DMA descriptors, PHY/link handling, RX/TX and reset |
| VirtIO network | drivers/net/virtio_net.c, drivers/virtio/ | Feature negotiation, queue lifecycle, descriptor ownership, DMA barriers and interrupt/poll handling |
| Network core | net/core/, include/linux/netdevice.h | Interface lifecycle, packet ownership, queue backpressure and bounded receive/transmit APIs |
| NAPI/event polling | Documentation/networking/napi.rst | Interrupt-to-poll scheduling, bounded work budgets and safe re-enable/teardown |
| Device lifecycle | drivers/base/ | Probe/remove, dependency ordering, references, power state and hotplug |

The v7.2.2 source archive is published in the kernel.org v7.x release directory. Current Linux PCI and NAPI documentation provide the driver lifecycle and polling contracts; verify exact code against the pinned tag before porting.

## 5. Non-negotiable acceptance evidence

A driver is not native-supported because its name appears in an inventory. Require exact hardware identification, a successful real probe, device I/O, DMA/interrupt tests, link or peripheral operation, reset/hotplug/negative-path tests, teardown without leaks, and evidence tied to the ISO hash. Keep host-backed LinuxKoronos drivers distinct from native Koronos drivers.

## Sources

- User-provided: W2K-ASM.txt - Notepad.pdf (x86 V86 transition assembly, I/O-manager/PnP bugcheck explanations, legacy code-page tables).
- Linux kernel v7.2.2 release archive: https://www.kernel.org/pub/linux/kernel/v7.x/
- Linux PCI driver guide: https://docs.kernel.org/PCI/pci.html
- Linux NAPI guide: https://docs.kernel.org/networking/napi.html
- Linux driver implementer's guide: https://docs.kernel.org/driver-api/index.html
- Linux e1000e source example: https://github.com/torvalds/linux/blob/master/drivers/net/ethernet/intel/e1000e/netdev.c

Upstream code is governed by its own SPDX/license terms. Do not copy implementation files into Koronos without per-file license and dependency review.
