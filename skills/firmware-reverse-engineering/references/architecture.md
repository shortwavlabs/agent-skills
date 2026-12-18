# Architecture and disassembly

## Make a memory map before choosing a decoder

Use board photos, service documents and processor manuals; distinguish the exact chip revision from a family name. A private map should contain region ID, file offset and length in bytes, candidate loaded address, address space, word width, byte packing, access type, source evidence and confidence. Leave unknowns explicit.

A common trap is confusing storage units with processor units. A 24-bit program word may occupy three packed bytes, a padded four-byte slot or multiple interleaved ROMs. Word addresses are not file offsets. Test each hypothesis against reset vectors, documented bus wiring, instruction encodings, address bounds and known literals; an attractive opcode histogram is not enough. Harvard machines may give program, X and Y spaces overlapping numeric addresses. Establish overlays, boot transfers, banks and writable program stores independently.

| Region | Evidence to seek |
|---|---|
| Control program | Reset vector, interrupts, peripheral registers, display/MIDI interactions |
| DSP program | Documented load mechanism, execution entry and sample-frame loop |
| Coefficients or tables | Consistent word format, data references and range, not merely a smooth histogram |
| Sample memory | Addressing and sample encoding documented for the playback engine |
| Presets | Control schema and references; not signal-processing code |
| Unknown | Conflicting or insufficient evidence; retain it |

Do not infer that code is executable because byte values happen to decode. Data often decodes as plausible instructions.

## Decoder selection and known answers

Use an existing, approved offline tool only if the exact ISA, mode, word packing and addressing are supported. General-purpose disassemblers may not support obscure DSPs or custom microprogram formats. MAME's processor and disassembler sources can serve as secondary references; a skeleton machine driver is not an accurate emulator. Manufacturer manuals or openly licensed instruction decoders are preferable for checking encoding. Do not install tools automatically.

For a decoder, write original minimal test vectors from an independently documented instruction encoding. Verify at least:

- Reset/start address and file-offset mapping; alignment and word packing.
- Signed fractional operands, immediate values, branch target base and units.
- Parallel moves, accumulator destinations, condition flags, saturation and rounding.
- Illegal or reserved encodings: reported as unknown, not silently decoded.
- Highest/lowest valid addresses and truncated input.

Useful primary example: [NXP DSP56300 family documentation](https://www.nxp.com/products/DSP56362) lists a family manual, assembler reference and device data sheet. Its family manual describes 24-bit operands, 56-bit accumulators and separate address generation for X and Y spaces. Read the actual relevant revision before implementing a decoder. Do not assume that family-manual features apply to every board.

For an emulator, compare independent expected register/memory effects instruction by instruction on original fixtures; include branches, delay addressing, wrap, saturation, cycles and I/O models. Establish timing by a documented clock and execution schedule; do not equate emulator wall time with hardware cycles.

## Trace and report

A static call graph is a hypothesis. Identify the actual program entry and data flow with controlled original inputs when a validated executable model exists. Keep instruction addresses, decoder output, maps and traces private for third-party ROMs. Log tool version, input and configuration identity, missing implementation details and unsuccessful decodes. If control firmware never supplies the DSP program, retire the candidate as a binary study and retain the hardware lesson.
