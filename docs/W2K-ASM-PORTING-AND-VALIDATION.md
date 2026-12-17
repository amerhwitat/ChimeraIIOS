# W2K-ASM integration: source-gated implementation contract

**Status: source document not yet available; implementation requirements are provisional.**

The requested source is named `W2K-ASM - Notepad.pdf`. Searches of the connected OneDrive and Notion indexes on 2026-12-17 did not return that file or a confirmed equivalent. Consequently this document is an engineering contract and gap register, **not** a claim that the PDF was extracted or that its requirements are known. Do not infer the ISA, syntax, ABI, target OS, or license from the filename.

## Source intake and traceability

Before implementing W2K-specific semantics:
1. Acquire the original PDF and record byte size, SHA-256, page count, metadata, and extraction tool/version.
2. Preserve the original unchanged in a documented source-artifact location; do not commit a 26+ MB binary to ordinary Git history. Prefer Git LFS or a release artifact after repository policy and licensing are checked.
3. Extract text and page-labelled images/tables; OCR only scanned pages and retain page provenance.
4. Create a requirement ledger with: requirement ID, exact quotation/paraphrase, page, target architecture, syntax, expected behavior, implementation path, test ID, status, and unresolved ambiguity.
5. Mark each item `confirmed`, `inferred`, or `not specified`. No inferred item may silently become a W2K compatibility guarantee.

## Shared assembler architecture

The cross-platform design should share only architecture-neutral components:
- lexer/parser and source-location diagnostics;
- typed expression AST and checked integer arithmetic;
- section/symbol model with local/global/weak/extern binding;
- two-pass symbol resolution and explicit unresolved-symbol diagnostics;
- relocation IR carrying kind, width, addend, place/PC-relative semantics, overflow policy and target;
- object writer/reader interfaces and canonical disassembler IR;
- deterministic diagnostics, reproducible output and fuzzable parser boundaries.

ISA-specific instruction selection and encoding must be driven by a versioned target description. Do not reuse the current experimental 16-byte CHM record encoding as x86/Windows machine code.

## Platform backends and ABI boundary

| Target | Toolchain/reference implementation | Object / executable | ABI contract |
|---|---|---|---|
| Linux x86-64 | GNU binutils GAS/ld; LLVM MC/lld; NASM | ELF64 relocatable / ELF executable or PIE | System V AMD64 ABI |
| Windows x64 | MASM + LINK; LLVM MC/lld-link; NASM | AMD64 COFF object / PE32+ image | Microsoft x64 ABI |
| Windows x86 (only if source confirms) | MASM, LLVM MC, NASM | i386 COFF / PE32 | Explicitly selected cdecl/stdcall/fastcall; never assume |
| Chimera native ISA | Existing CHM ISA specification and target runtime | Versioned CHM object/container, only after ABI is specified | Native CHM ABI must be defined independently of host ABI |
| LinuxKoronos hosted runtime | Linux-provided process and toolchain services | Host ELF executables | Linux ABI; no BIOS/UEFI or native CHM execution claim |

Reference documentation:
- Microsoft PE/COFF: https://learn.microsoft.com/en-us/windows/win32/debug/pe-format
- Microsoft x64 calling convention: https://learn.microsoft.com/en-us/cpp/build/x64-calling-convention
- NASM output formats: https://www.nasm.us/doc/nasm09.html
- LLVM code generation / MC architecture: https://llvm.org/docs/CodeGenerator.html
- System V AMD64 ABI project: https://gitlab.com/x86-psABIs/x86-64-ABI

A backend may delegate standard x86 assembly to installed, version-checked GAS/NASM/LLVM MC/MASM rather than reimplementing x86 encodings. The wrapper must identify the selected backend, target triple, object format, ABI, tool version and exact command; it must not shell-interpolate source-controlled arguments.

## Required validation gates

- **Encoding/decoding:** golden vectors per instruction, round-trip canonicalization, invalid opcode/register/width rejection, endian and boundary tests.
- **Symbols:** local/global/weak/extern, forward/backward references, duplicate and undefined symbol diagnostics, deterministic symbol ordering.
- **Relocations:** absolute and PC-relative forms, addends, signed/unsigned overflow, relocation pairing, unsupported relocation rejection.
- **Object/link:** ELF and COFF header/section/symbol/relocation inspection with readelf/objdump/llvm-readobj/dumpbin; link and execute only host-native test fixtures in isolated CI.
- **ABI:** register preservation, stack alignment, argument/return values, unwind metadata and calling-convention-specific fixtures.
- **Execution boundary:** reject wrong machine IDs; never execute CHM bytes as host instructions or host ELF/PE as CHM code; require explicit opt-in for execution tests and run them in a sandbox.
- **Cross-platform:** Linux CI plus Windows CI; compare normalized IR and expected object metadata, not byte-identical objects where formats differ.
- **Fuzzing:** bounded parser input, malformed object corpus, sanitizer builds, time/memory limits.

## Repository-specific status and known gaps

### ChimeraIIOS
Existing `tools/chimera-asm/chimera-as.cpp` is a small fixed-record prototype: it emits 16-byte records, has no label/symbol/relocation/object model, and does not validate operand arity or provide a complete decoder. `chimera_isa.json` advertises broader concepts than the current assembler implements. The NCB1 bridge README explicitly marks labels, relocations, imports, C/C++ backend and kernel execution as unsupported. These are gaps, not completed features.

Next implementation boundary: preserve CHM as its own machine target; define its normative encoding/ABI before extending the encoder. Add a separate host-toolchain adapter for ELF/COFF rather than conflating host machine code with CHM records.

### OctavianOS
The vendored Chimera toolchain must be source-synchronized with the authoritative Chimera implementation and tested against the same golden corpus. Do not fork encoding rules or copy a partial backend as if it were complete. Host-side developer tooling may use Linux/Windows toolchains, but freestanding kernel builds must not link host libraries.

### LinuxKoronos
This repository is a Linux-hosted process runtime. Linux owns process execution, memory, filesystem, scheduling and drivers. Any assembler integration here is a host tool adapter invoking explicitly configured Linux tools; it is not a bare-metal assembler service, BIOS/UEFI implementation, or native Koronos execution engine.

## Merge / release rule

Do not claim W2K-ASM compatibility, publish a production assembler, or merge a W2K implementation until the original source has been ingested, every applicable requirement has a page reference and test, Linux and Windows CI pass, and the relevant native-OS boot/session acceptance gates pass. This contract itself is documentation-only and does not satisfy those gates.


## Existing project and library references reviewed (2026-12-17)

These are related engineering references, not the missing W2K-ASM source PDF:

### Connected Notion library
- [Chimera II OS — Comprehensive Technical Re-Design Document](https://app.notion.com/p/3481509d18fb41f4a5be6bddcf3aa8c1): architecture, toolchain and platform integration context. Workspace page is marked unverified; use as design context, not a normative ISA specification.
- [Current Priorities & Next Steps — October 2026](https://app.notion.com/p/3f036c4bfc0781c9b0f1dd326ba02cce): identifies outstanding build/boot validation and Windows SDK limitations in earlier work. Historical status only; re-check current CI before relying on it.

### ChimeraIIOS repository
- [Toolchain reference matrix](https://github.com/amerhwitat/ChimeraIIOS/blob/main/docs/TOOLCHAIN_REFERENCE_MATRIX.md): Linux assembler/disassembler references include GNU as/binutils, NASM, YASM, FASM, LLVM MC, objdump, llvm-objdump, GDB/LLDB and Capstone; target requirements include ELF/COFF emitters, relocations, DWARF and ABI validation.
- [Machine-code toolchain contract](https://github.com/amerhwitat/ChimeraIIOS/blob/main/tools/isa/MACHINE-CODE-TOOLCHAIN.md): Clang/LLVM MC object generation, GNU/LLVM disassembly, recognized format identification and explicit refusal of unknown formats; compilation/provider discovery are not proof of target conformance.
- [Command and ISA provider audit](https://github.com/amerhwitat/ChimeraIIOS/blob/main/docs/research/COMMAND_ISA_PROVIDER_AUDIT_2026-11-09.md): architecture smoke tests and target-triple/ABI provenance rules.

### LinuxKoronos repository
- [Linux userspace and cross-platform command mapping](https://github.com/amerhwitat/LinuxKoronos/blob/main/docs/COMMAND_AND_USERSPACE_MAPPING.md): hosted process/runtime boundary, POSIX/Linux versus Windows CMD/PowerShell distinctions, licensing and per-provider acceptance evidence.
- [Firmware boot map](https://github.com/amerhwitat/LinuxKoronos/blob/main/docs/FIRMWARE-BOOT-MAP.md): separates firmware services and native kernel interrupt mapping from the Linux-hosted runtime.
- LinuxKoronos remains a Linux-hosted process runtime. Its assembler adapters, if added, must invoke explicit host toolchains and must not claim freestanding Koronos execution.

### Source availability and build status
- OneDrive searches for `W2K-ASM`, `W2K ASM Notepad`, and assembler/Windows 2000 variants returned no results. No source PDF or verified 26 MB artifact was available to extract.
- Consequently this document records reference mapping only. The PDF-specific requirement ledger, instruction semantics and compatibility certification remain blocked on the source artifact.
