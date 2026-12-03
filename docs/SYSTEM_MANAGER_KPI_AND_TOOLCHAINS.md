# System Manager KPI and toolchain integration

tools/system/kpi_snapshot.py emits versioned, read-only JSON. On Linux it reads /proc and /sys for CPU counters, memory, process count, network byte/error/drop counters and load average. Unsupported providers emit null.

Recommended graphs: CPU utilization (per core when available); memory used/available/total; network RX/TX rates derived from counter deltas with errors/drops separate; storage capacity and I/O latency only where reliable counters exist; process PID/PPID/state/CPU/RSS from a privileged provider.

Charts must label units, sample interval, stale-data state and provider. Process actions require privilege checks, explicit confirmation, protection for PID 1/system services and PID plus process-start-time validation to prevent PID reuse. Show the full subtree before tree termination.

tools/system/toolchain_inventory.py detects C, C++, javac, Perl, Python and .NET host commands. It reports host availability only. koronos_target_verified remains false until a compiler and linker produce Koronos ABI binaries and tests execute them on Koronos.

Acceptance gates:
- per-platform providers and monotonic sampling/delta logic
- real chart samples and stale/error states
- privileged process control with PID-reuse protection
- compiler/linker/sysroot profiles per target
- compile, link and execute tests for every advertised language
- native driver manager connected to signed catalog and rollback store
