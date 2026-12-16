# ISA.csv format and provenance

`ISA.csv` is a deterministic export of the canonical `isa/isa_database.json`.
It currently contains 154 instruction-form rows across the families represented
by the canonical instruction table. The architecture inventory contains 104
architecture records, but many are inventory-only and have no verified forms.

## Columns

- `architecture`, `isa_class`, `family`, `word_bits`, `architecture_status`,
  `encoding_model`: architecture-level identity and encoding model.
- `mnemonic`, `form_id`, `operands`, `optional_operands`, `syntax`:
  instruction form and operand contract. `optional_operands` is populated only
  when a unique architecture-family/mnemonic match exists in `isa/catalog.json`;
  otherwise it remains blank rather than guessed.
- `length_bits`, `encoding_value_binary`, `encoding_mask_binary`:
  canonical bit strings from the source database.
- `encoding_value_hex`, `encoding_mask_hex`: nibble-padded hexadecimal
  representations of those bit strings. These values are not necessarily full
  instruction byte streams, and variable operand bits remain represented by
  the mask.
- `catalog_id`, `encoding_fields`, `catalog_sample_assembly`,
  `catalog_sample_binary`, `catalog_sample_hex`: optional enrichment from a
  unique matching record in `isa/catalog.json`.
- `encoding_status`, `source_id`, `source_url`, `database_version`:
  provenance and review state.
- `execution_status`: deliberately not asserted by the catalogue exporter.
  Presence in a catalogue does not mean that an encoder, decoder, emulator or
  hardware backend implements the instruction.

## Reproducibility

Run:

```sh
python3 tools/isa/export_isa_csv.py
python3 -m unittest discover -s tests/isa -p 'test_*.py' -v
python3 tools/isa/isa_catalog.py architectures
```

CI regenerates the CSV and compares it byte-for-byte with the committed file.

## Source families

The canonical source registry points to the official or primary reference
families used by the database, including Intel SDM, AMD64 Architecture
Programmer's Manual, Arm Architecture Reference Manual, RISC-V ratified
specifications, OpenPOWER ISA, MIPS architecture manuals, Oracle SPARC V9,
IBM z/Architecture, Microchip AVR and legacy processor documentation archives.

Examples of current authoritative online references:

- RISC-V Unprivileged ISA, official release 20260120: https://docs.riscv.org/reference/isa/unpriv/unpriv-index.html
- Arm A-profile A64 ISA, latest 2026-09 revision: https://support.arm.com/documentation/ddi0602/2026-09/
- Intel SDM (latest page update 2026-10-09; includes the complete instruction-set reference and extension specifications): https://www.intel.com/content/www/us/en/developer/articles/technical/intel-sdm.html
- AMD64 Architecture Programmer's Manual, Volumes 1-5, revision 4.09 (2026-03-09): https://docs.amd.com/v/u/en-US/40332_4.09_APM_PUB
- OpenPOWER ISA 3.1c (2024-05-26): https://openpowerfoundation.org/specifications/isa/
- SPARC-V9 instruction set and mappings: https://docs.oracle.com/cd/E19455-01/806-3774/6jctamguu/index.html

Pin a manual revision and exact CPU profile before promoting any record to
source-verified executable encoding status. Proprietary or generation-specific
GPU/DSP encodings remain inventory-only until a public, versioned source is
available. Do not copy proprietary opcode databases without reviewing license
terms.
