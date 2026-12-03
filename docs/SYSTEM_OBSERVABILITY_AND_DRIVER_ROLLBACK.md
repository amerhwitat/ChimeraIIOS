# System observability and driver rollback contract

The dashboard panels and metric IDs are defined in `system/observability/dashboard.json`. Graphs require timestamped samples from an authorized backend. A single current value is a KPI card, not a historical chart. Browser-side estimates must be labeled as browser data and must never be presented as native hardware measurements.

The driver rollback API contract is described in `drivers/driver_rollback.py`. It records atomic known-good metadata snapshots, verifies the saved package hash, requires explicit per-device user approval and delegates activation to an authorized native adapter. It does not load modules or run privileged commands itself.

Process termination, process-tree termination, service lifecycle and driver switching must be capability-gated and confirmation-protected.
