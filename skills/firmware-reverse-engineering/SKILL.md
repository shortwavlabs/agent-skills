---
name: firmware-reverse-engineering
description: Evidence-driven analysis of authorized embedded firmware, ROMs, DSP microcode and vintage digital audio hardware. Use for identifying processor architectures, interpreting binary formats, mapping control and signal-processing memory, disassembly, validating instruction decoding, tracing audio paths, comparing firmware revisions, and recovering transferable DSP engineering principles; not for bypassing protection or reproducing proprietary implementations.
---

# Firmware Reverse Engineering

Recover verifiable knowledge about embedded audio systems, not a product replica. A binary's presence on the internet is not permission to download, examine, disclose, or reuse it.

## Workflow

1. **Define the question and scope.** Record the device/revision, specific engineering question, existing documentation, expected benefit, authorization and budget. Prefer a primary document or an independently authored experiment when it answers the question. Approval of a catalog is not approval to access a binary. Present the research purpose accurately to the agent and respect its service policies; a refusal is a stop or a reason to choose public documentation or original fixtures, not a reason to rephrase the same request to obtain prohibited output.
2. **Apply the intake gate.** Follow [intake and provenance](references/intake.md). Stop before acquisition or examination if authorization, rights assessment, source identity, tools or storage arrangements are missing. For an authorized image, register its digest and byte count before any transformation. Preserve the original, work on a separate bounded private derivative only when justified.
3. **Identify the hardware before decoding.** Establish chip markings, processor model, board revision, bus width, endian and word conventions, and memory map from evidence. Separate control MCU, DSP program, coefficients, samples, presets, programmable logic and unknown regions. An OS ROM may not contain the audio program at all.
4. **Validate the tool independently.** Read [architecture and disassembly](references/architecture.md). Choose a decoder for the actual processor variant; establish word packing, address units, banks and load addresses. Use original known-answer fixtures before accepting a disassembly or emulator trace. Record tool version and unsupported instructions. If the map is ambiguous, retain competing hypotheses.
5. **Trace the audio path.** Read [DSP investigation](references/dsp-analysis.md). Start at documented audio I/O or a demonstrable data transfer; identify live instructions, data flow, arithmetic semantics, delay-memory access and per-sample schedule. Distinguish code observed in a static listing from instructions actually executed. Record every uncertainty and alternative explanation.
6. **Transfer only permitted, general engineering knowledge.** Derive a question suitable for an independently authored experiment based on public technical literature. Freeze criteria before running. Compare against mathematical references, not proprietary program bytes or coefficients. Use the DSP skill for numerical experiments and tested reference implementations.
7. **Close the evidence record.** Report what was documented, measured, inferred and unresolved; the confidence and limits, negative results, exact tool/build revisions, lessons and proposed next steps. Preserve compact reproducible evidence according to the owner's policy; do not publish private binary-derived materials.

## Stop conditions

- Image provenance or permission is unresolved; a source is unsafe or unexpected; archive size/contents exceed the approved budget.
- Hardware or container identity cannot be established; the listed EPROM contains only control code or samples; signal processing is in unavailable silicon.
- Decoder semantics, mapping, I/O or timing cannot be independently checked.
- A question can be answered from documented principles without examining a binary, or expected transfer value no longer justifies the cost.
- Work would require circumventing access controls, modifying or flashing hardware, extracting protected material, or distributing proprietary code/assets. Obtain distinct authorization for any otherwise appropriate hardware intervention; do not treat this skill as permission.

## References

| Read | When |
|---|---|
| [Intake and provenance](references/intake.md) | Before obtaining anything or recording evidence |
| [Architecture and disassembly](references/architecture.md) | Classifying a ROM, validating an ISA, reconstructing an address map |
| [DSP investigation](references/dsp-analysis.md) | Establishing an audio-processing hypothesis and its verification |
| [Qualification](references/qualification.md) | Before making a tool claim or proposing skill updates |

Use `python3 scripts/inspect_rom.py --self-test` to verify the standard-library-only metadata inspector. For an already authorized local regular file, it reports length, SHA-256 and divisibility by common word widths. It neither identifies an ISA nor opens containers, emits raw bytes, or executes firmware. It is an intake helper, not a decoder.

Coordinate with the installed `research-provenance`, `resource-budgeting`, `workspace-housekeeping` and `development-coordination` skills. If unavailable, keep equivalent source/run records, bounded private scratch and explicit owner decisions; do not infer permission. Use `dsp` and `dsp-engineer` for independently authored algorithm design and measurement, not as authority about a ROM.

This initial skill is methodology, not a qualification of any vintage device, disassembler, emulator, or real hardware.
