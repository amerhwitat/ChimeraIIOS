# Internet-assisted driver source research

Run `python3 tools/driver-research/update_catalog.py` to query allowlisted GitHub repositories and create a commit-pinned metadata index under `build/driver-research/catalog.json`.

The updater uses the public GitHub API, pins each repository revision before listing driver directories, and records blob SHAs and source links. It downloads metadata only—not driver code, firmware or binaries. It never builds, executes, or installs anything.

The RNN/LLM research layer may consume this index to classify hardware support and draft Koronos port plans. Exact PCI/USB matching, per-file SPDX review, signature/hash validation, test evidence and human approval remain deterministic gates. The kernel itself must not perform Internet research; this is a userspace research service.
