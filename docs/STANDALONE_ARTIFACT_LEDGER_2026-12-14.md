# Standalone application build ledger — 2026-12-14

This ledger records artifacts that were actually emitted by GitHub Actions. An artifact ZIP is not a signed production release, and packaging success does not establish runtime/device compatibility.

## Chimera ISO-Tool

- Windows x64 artifact: [GitHub Actions ZIP](https://api.github.com/repos/amerhwitat/ChimeraIIOS/actions/artifacts/16736587733/zip)
- Workflow: [standalone-tools run](https://github.com/amerhwitat/ChimeraIIOS/actions/runs/49258287233)
- Extracted binary type: PE32+ Windows GUI, x86-64.
- Executable SHA-256: `a047e713e17758505af8d56d545dd13007eb337c74d3e5d588d1cba5ec19576b`
- Packaging passed. Interactive runtime validation and ISO boot validation remain separate.

## Chimera Mobile Flash Tool

- Linux x86-64 artifact: [GitHub Actions ZIP](https://api.github.com/repos/amerhwitat/ChimeraIIOS/actions/artifacts/16737226513/zip)
- Workflow: [standalone-tools run](https://github.com/amerhwitat/ChimeraIIOS/actions/runs/49258264463)
- Extracted binary type: ELF64 Linux x86-64, dynamically linked.
- Executable SHA-256: `e033af8ec2a9f1b6aa10eb200c3df01b5f5484b73a2bf16ae67cfef3598dd7d3`
- Packaging passed. Hardware/device flashing tests are not claimed.
- Windows/macOS native helper implementations remain outstanding.

## Pending platforms

- ISO-Tool Linux: queued at last inspection.
- ISO-Tool macOS: cancelled; retry blocked because GitHub reported the containing run as already running.
- Flash Tool Windows/macOS: not implemented.
- The above pending states must not be represented as downloadable binaries.

## Integrity

ZIP artifact hashes and extracted executable hashes differ. The executable hashes above were calculated from the extracted bytes in the inspection environment. No code signing or notarization is claimed.
