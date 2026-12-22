# Native virtual hardware binding across boot targets

The required target lifecycle is **Live, Recovery, Installer and Installed-on-HDD**.
Each target must enumerate PCI before starting its user interface, match exact
vendor/device and class IDs, invoke a native Koronos driver probe callback,
and report only successful bindings. Recovery remains non-destructive;
installer storage writes remain behind explicit user confirmation.

This PR adds the per-target binding contract and truthful driver-state matrix.
It does not make Linux modules loadable in freestanding Koronos. Chimera's
current VirtIO entries remain inventory-only: there are no working queue
callbacks yet. VMware VMXNET3, VMware SVGA, QEMU VirtIO-GPU and native virtual
block drivers are not implemented by this contract. Until the PCI enumerator
and real callbacks are connected to each target's boot path, firmware display
fallback and unavailable network are the only safe behavior.
