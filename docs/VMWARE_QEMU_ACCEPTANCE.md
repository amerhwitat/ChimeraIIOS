# VMware/QEMU hardware acceptance

This acceptance protocol is deliberately evidence-driven. A PCI ID match alone
is not a driver test. The guest test agent must emit the following serial
records only after completing each operation:

- `KORONOS_HWTEST PCI_ENUM=PASS`: PCI configuration-space enumeration completed.
- `KORONOS_HWTEST NIC_BOUND=PASS`: expected driver owns the selected NIC.
- `KORONOS_HWTEST NIC_TX_RX=PASS`: guest sent and received test packets.
- `KORONOS_HWTEST DISPLAY_BOUND=PASS`: display driver successfully initialized.
- `KORONOS_HWTEST DISPLAY_MODE=PASS`: guest changed mode and validated framebuffer.
- `KORONOS_HWTEST BLOCK_RW=PASS`: disposable test disk read/write/readback passed.
- `KORONOS_HWTEST BLOCK_PERSIST=PASS`: data survived a guest reboot.

Run independently for each of `live`, `recovery`, `installer`, and
`installed`, and independently under QEMU and VMware. Do not reuse a disk
between targets. Preserve logs and JSON reports as CI artifacts.

## QEMU

```sh
tests/virtualization/run-hypervisor-acceptance.sh --hypervisor qemu --iso build.iso --target live --out artifacts/live
```

The runner creates a disposable 2 GiB qcow2 disk. It must never be pointed at
a host block device. QEMU device availability varies by version; adjust the
device set to the exact device IDs recorded by the guest.

## VMware

Use an isolated disposable VMX with a snapshot and disposable virtual disk.
Do not pass a developer workstation VM or physical disk to automated tests.
Run the guest through the same serial-record protocol and archive vmrun logs,
VMX configuration, guest PCI IDs and JSON results. VMware execution is not
claimed by a GitHub-hosted QEMU runner.

## Status

A runner is not a driver implementation. This PR adds repeatable acceptance
plumbing; it does not create missing native NIC, SVGA, VirtIO-GPU or block
drivers. A matrix cell is accepted only when its guest log contains every
required PASS record.
