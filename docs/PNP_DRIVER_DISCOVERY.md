# Koronos Plug-and-Play discovery

`tools/pnp/pnp_manager.py` enumerates PCI devices on Linux through sysfs and
correlates exact PCI IDs with the local NIC reference catalog. On Windows it
uses the native Get-PnpDevice inventory; on macOS it reads system_profiler
PCI/network/audio data. No MAC addresses are collected.

Run a read-only scan:

```sh
python3 tools/pnp/pnp_manager.py --output /var/lib/koronos/pnp/hardware-plan.json
```

The result contains bound/unbound state, PCI identity, modalias, reference
driver and source, plus an approval queue. A recommendation is not a Koronos
driver. The planner does not run modprobe, write to sysfs, replace a driver,
or install packages. Activation must wait for a native Koronos port, signature,
hardware qualification, explicit user approval, and tested rollback.

VMware profiles include VMXNET3 `15ad:07b0` and legacy VMXNET
`15ad:0720`. Linux upstream paths are architecture references; they are not
binary-compatible with Koronos.
