# Online driver research catalog

Run `python3 drivers/python/catalog_research.py --output drivers/research-catalog.json` on a network-enabled host to refresh immutable commit metadata for curated Linux NIC driver source paths (Intel e1000e/igb/igc/ixgbe/i40e/ice, Realtek r8169, Broadcom tg3, VirtIO net, and VMware vmxnet3).

The updater uses the GitHub API over HTTPS, checks the final API origin, and records a full commit SHA plus an immutable source URL. It does not download or execute source, build a driver, change a device binding, or install anything. Failed sources are reported separately so partial network/API failures are visible.

**RNN/LLM status:** the catalog includes explicit model-review slots, but no RNN or LLM provider is configured in this change. When connected, such a model may summarize and rank candidates using hardware IDs, source provenance, licenses, recency, security advisories, and test evidence. It must never confer trust, approve a driver, or install one. Model output remains advisory and requires explicit user approval through a separate driver manager.

Every entry is `reference-only-not-ported` and `not-tested` until the source license and file-level exceptions, firmware rights, Koronos HAL/ABI port, static analysis, emulator coverage, and named hardware tests are completed. Never treat Linux modules, Windows NDIS packages, or Apple DriverKit extensions as binary-compatible with Koronos.
