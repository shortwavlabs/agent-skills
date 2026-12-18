# Architecture and disassembly

## Identify the processor before decoding anything

Evidence in descending order of weight: chip markings and board photos; the manufacturer's service documentation; the
processor manual for that exact part and revision; an emulator's source for the machine; opcode statistics last. A
histogram that looks like code is not an identification, and a family name is not a part: a feature of a family manual
may be absent from the part on the board. Record the candidate, the evidence and what would refute it.

A device often has more than one processor with separate stores: a control microcontroller for the panel and MIDI,
signal processors for audio, converters with their own timing. An OS ROM may hold no audio programme at all. Establish
from documentation which store would hold the audio programme and how it is loaded; if control firmware never supplies
it, retire the candidate as a binary study and keep the hardware lesson.

## Storage units are not processor units

A 24-bit program word may occupy three packed bytes, a padded four-byte slot, or several interleaved parts; word
addresses are not file offsets. Take each hypothesis about width, byte order, padding and interleave and test it against
things that must be true:

- The file's length agrees with the sizes the header states, and the entry lies inside program space.
- Reset and interrupt vectors, branch targets and jump tables land on instruction boundaries of the image.
- Literals are plausible: addresses within the memory size, delays consistent with the sample rate.
- With a padded slot, the pad byte is what the format says in every slot.

Keep the competing hypotheses while more than one survives. A header is evidence, not truth: when it disagrees with
the file by one byte, report the image as truncated or the header as inconsistent and decode nothing. A headerless
image can be mapped by finding where its code closes, provided control never runs off the end of program space.

## Harvard machines and custom microprograms

Harvard processors give program, data and coefficient spaces numeric addresses that overlap. Build a map with, per
region: file offset and length in bytes, loaded address, address space, word width, packing, access type, the evidence
and its confidence. Data ROM may sit at the top of a data address space; an address register with a base and a modulus
may make a linear store circular.

Some vintage machines are not microprocessors at all. A microprogram may be a wide control word whose fields are
control signals, with a fixed number of steps per sample and fixed step numbers for the converter reads and writes,
and with addressing done by a delta added after each step. Such a machine needs its own decoder written from its
documentation; no general disassembler will have it.

## Executable code, coefficients, samples, presets and control data

Data often decodes as plausible instructions, so decodability proves nothing.

| Kind | What tells it |
|---|---|
| Instructions | Reachable from an entry; extension words never decode as instructions; a consistent control flow |
| Coefficients or tables | Read in every frame and written once, or never written; a consistent word format; referenced by the arithmetic |
| Delay lines | Rewritten as a pointer goes round; read with a fixed delay since the last write |
| Samples | High entropy, a smooth histogram, addressed in blocks by a playback engine |
| Presets | A control schema that refers to them; no arithmetic reads them |
| Control data | Read by panel, display and MIDI code; not by the per-sample loop |

Words that decode but are not reachable are reported as such, with what they would decode to. They are not called code.

## Documentation and firmware versions

A manual or an emulator describing a machine is not proof of what is inside an archive. Use the service manual's
section map to find the theory of operation, the memory and I/O maps, and the software revision history; cite
sections, not whole manuals. Correlate a ROM label or checksum with the revision history before comparing two images,
and say which revision any statement is about. Read the relevant pages yourself: an index entry or a snippet is a
pointer to evidence, not evidence.

## Decoder selection and known answers

Use an existing, approved offline tool only if the exact instruction set, mode, word packing and addressing are
supported, and see [tools and compatibility](tools.md) for what is listed and what was actually run. A supported-target
list is a claim by the tool's authors. Write original known-answer vectors from an independently documented encoding
and verify at least:

- Entry address and file-offset mapping; alignment and word packing.
- Signed fractional operands, immediate values, branch target base and units.
- Accumulator forms whose destination field is the same bits as a register.
- Parallel moves, condition flags, saturation and rounding.
- Invalid and reserved encodings: reported as unknown, never silently decoded.
- Highest and lowest valid addresses, and truncated input.

For an emulator, compare register and memory effects instruction by instruction on original fixtures: branches,
delay addressing, wrap, saturation, cycles and the I/O model. Establish timing from a documented clock and schedule.
An emulator's wall time is not hardware cycles, and a skeleton machine driver is not an accurate emulator.
