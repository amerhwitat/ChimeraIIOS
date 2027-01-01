# W2K-ASM import

## Source availability gate

The current `ChimeraIIOS` repository tree contains this import guide and `tools/source_import/import_w2k_asm.py`, but it does **not** contain `Notepad.txt.pdf`, `W2K-ASM.txt`, or the assembly source payload. A prior task reference to `Notepad.txt.pdf` is not the source itself. The original attachment is not stored in this repository. A prior source inventory records observations from excerpts of the user-provided W2K-ASM.txt attachment, but the complete source has not been re-opened and traced during this change. No W2K-ASM routine is directly ported here. Further source-level work requires re-intake of the exact bytes and licensing/provenance review.

The historical corpus was described as containing Windows-era x86 critical-section routines and Alpha/PowerPC dynamic-vtable/tearoff routines. Those descriptions are not sufficient evidence to reproduce or port the routines. The importer preserves supplied bytes unchanged and writes a SHA-256 sidecar.

## Local import

```bash
mkdir -p legacy/w2k-asm
cp /path/to/W2K-ASM.txt legacy/w2k-asm/W2K-ASM.txt
sha256sum legacy/w2k-asm/W2K-ASM.txt > legacy/w2k-asm/W2K-ASM.txt.sha256
```

## Why it is separate

Historical assembly can depend on private headers, calling conventions, object layouts and build environments that are not present in Chimera II. Any port must first establish provenance/licensing, source architecture and ABI assumptions, then be rewritten against current Koronos synchronization primitives with deterministic unit tests and target-level runtime validation.

## Related Chimera locations

- `kernel/sched/` — scheduler/locking concepts
- `kernel/ipc/` — synchronization primitives
- `docs/MASTER_SOURCE_MAP.md` — source mapping
- `docs/PROVENANCE.md` — provenance policy


The cross-repository code audit is maintained at `docs/engineering/CROSS_OS_W2K_LINUX_IMPLEMENTATION_GAP_AUDIT_2026-12-18.md`.
