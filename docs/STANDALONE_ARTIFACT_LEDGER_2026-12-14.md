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


## Additional builds observed on 2026-12-14 10:01 UTC

- Structured Chimera ISO artifact: [GitHub Actions ZIP](https://api.github.com/repos/amerhwitat/ChimeraIIOS/actions/artifacts/16738220545/zip), 653,626,241 bytes. Workflow [#49259259818](https://github.com/amerhwitat/ChimeraIIOS/actions/runs/49259259818) completed successfully. Artifact is large; direct download through the connected artifact downloader failed, so use the GitHub artifact endpoint above.
- ISO-Tool Windows x64 latest artifact: [GitHub Actions ZIP](https://api.github.com/repos/amerhwitat/ChimeraIIOS/actions/artifacts/16737072161/zip), 11,796,091 bytes. Workflow [#49259259579](https://github.com/amerhwitat/ChimeraIIOS/actions/runs/49259259579); Windows job passed.
- ISO-Tool Linux job remained in progress; macOS job was cancelled.
- Flash Tool Linux job remained in progress at the last poll of workflow #49259259579. Earlier successful artifact remains listed above.
- Desktop Compatibility CI and Chimera Mobile Build remained in progress.

## Latest ISO artifact caveat

The structured ISO workflow passed, but this is a candidate build artifact. BIOS/UEFI boot, installation, recovery, and native userspace acceptance must be evaluated separately. No production release or checksum is claimed here.
