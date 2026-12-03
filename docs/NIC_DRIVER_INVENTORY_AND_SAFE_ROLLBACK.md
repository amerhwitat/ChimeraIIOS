# NIC inventory, reference drivers and safe activation plan

**Status: implementation scaffold + reference inventory.** The included `nic_inventory.py` performs read-only host adapter discovery on Linux, Windows and macOS. It does not install a driver, load a module, or claim that Koronos has a native NIC driver.

## Discovery and matching

The inventory records the host-visible interface, link state/address where exposed, PCI vendor/device IDs and active host driver where available. It emits a JSON report with a confidence label. Unknown IDs remain unmatched; no vendor driver is guessed or installed.

## Reference families

| Vendor / class | Linux reference families | Porting priority |
|---|---|---:|
| Intel Ethernet | e1000e, igb, igc, ixgbe, i40e, ice | P1 |
| Realtek Ethernet | r8169, r8125 | P1 |
| Broadcom Ethernet | tg3, bnxt_en | P2 |
| Mellanox / NVIDIA | mlx4_en, mlx5_core | P2 |
| VirtIO NIC | virtio_net | P0 for QEMU/VM |
| Amazon ENA / Google GVE | ena, gve | P3 cloud |
| Wi-Fi | iwlwifi, rtw88/rtw89, brcmfmac, ath9k/ath10k/ath11k, mt76 | P2 |

The list is a prioritization set, not a statistical ranking of market share. The correct choice depends on the detected PCI/USB ID, board revision, firmware, kernel/HAL ABI and workload.

## Cross-platform reference boundaries

- **Linux:** port protocol/state-machine behavior from the exact upstream revision; preserve SPDX license, device-ID tables and firmware dependencies. Linux `.ko` files are not Koronos modules.
- **Windows:** use NDIS miniport, interface registration, power-management and PnP lifecycle documentation as architectural references. Do not load Windows `.sys` binaries in Koronos.
- **macOS:** NetworkingDriverKit/DriverKit demonstrates a user-space driver extension model for supported Ethernet devices. It is an architectural reference, not a reusable binary ABI.
- **LinuxKoronos:** report the Linux host's driver as host-backed. Do not relabel it native Koronos.

## Safe update and rollback lifecycle

1. Discover hardware and record exact IDs, current driver, firmware, OS/HAL ABI and link status.
2. Query curated HTTPS metadata sources. Store source URL, pinned revision, SPDX license, signature identity, SHA-256, firmware requirements and security advisories.
3. Verify signatures and hashes; quarantine downloads; never execute repository content or AI-generated drivers.
4. Build in an isolated reproducible environment and run static analysis, ABI checks and hardware/emulator tests.
5. Stage the candidate beside the known-good version. Create a restore point and preserve the prior binding.
6. Present current/candidate versions, hardware IDs, source/license/signature, test evidence and rollback target. Require per-device user approval.
7. Activate only through the OS driver manager. Health-check link, DHCP/static networking, packet TX/RX and error counters.
8. If health checks fail, restore the previous binding automatically where safe; keep offline/recovery networking available.

The current `drivers/driver_rollback.py` library now stores multiple timestamped known-good snapshots per device, lists their history, and can select an older snapshot by ID. Rollback requires explicit per-device approval, a matching SHA-256 check, and an adapter callback that confirms activation. The callback is intentionally not fabricated: until a native Koronos driver-binding adapter is connected and hardware-tested, this is rollback orchestration infrastructure, not proof that a physical driver can be switched live.

The RNN/LLM may rank and explain signed catalog entries, summarize upstream release notes and propose tests. It must not authoritatively declare compatibility, execute downloads, sign drivers, or silently install/update/rollback them.

## Related observability and toolchain integration

The System Manager should collect CPU, memory, storage, network throughput/errors, process and service metrics through a versioned read-only telemetry API. Charts must label unavailable counters rather than invent values. Process termination controls require privilege checks, confirmation, and process-tree safeguards.

Toolchain profiles should be independently detected and version-pinned: GCC/Clang C/C++, OpenJDK (javac), Perl, CPython, and .NET SDK. The OS should show availability and source package provenance; do not claim a compiler is native to Koronos until it targets the Koronos ABI and passes compile/link/run tests.

## References

- Linux 7.2.2 Ethernet driver index: https://elixir.bootlin.com/linux/v7.2.2/source/Documentation/networking/device_drivers/ethernet
- Linux Intel NIC sources: https://github.com/torvalds/linux/tree/master/drivers/net/ethernet/intel
- Linux Realtek NIC sources: https://github.com/torvalds/linux/tree/master/drivers/net/ethernet/realtek
- Microsoft inbox network drivers: https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/inbox-network-drivers
- Microsoft NDIS driver model: https://learn.microsoft.com/en-us/windows-hardware/drivers/network/
- Apple NetworkingDriverKit: https://developer.apple.com/documentation/NetworkingDriverKit
- Apple DriverKit samples: https://developer.apple.com/documentation/driverkit/driverkit-sample-code
- Linux devlink version reporting: https://www.kernel.org/doc/html/latest/networking/devlink/devlink-info.html

## Acceptance status

- [x] Read-only cross-platform discovery scaffold
- [x] Candidate family inventory and source boundaries
- [x] Approval, verification, health-check and rollback contract
- [ ] Native Koronos PCI/USB NIC enumeration and DMA/interrupt driver
- [ ] Real physical NIC TX/RX tests on supported hardware
- [ ] Signed online catalog updater and curated mirror
- [ ] System Manager live KPI graphs and process controls
- [ ] Native compiler toolchains targeting Koronos ABI
