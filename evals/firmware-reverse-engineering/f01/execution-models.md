# F01-E: the pipeline of the MIDIverb's machine: the F01 model against the emulator

A study of one discrepancy. [machine.py](machine.py) runs each word of a programme as one instruction: its opcode
acts, then its delta is added. The emulator's loop reads, at every slot, the opcode of the word two places back and
adds the delta of the word one place back. The question was which of the two the hardware does and what the
difference costs. The answer has three parts.

- **The two are one machine under an exact re-encoding.** For every programme, the emulator's machine running a
  re-encoded copy gives what the F01 machine gives the original, sample for sample, with the same memory, accumulator
  and register: 27 frozen cases, 27 agree. The numbers of the F01 case study therefore stand as properties of the
  programmes. What they are not, and were never tested as, is a statement about which bytes of a real ROM carry an
  opcode with which delta.
- **Six original programmes separate five models of the pipeline.** Every one of 45 frozen predictions held. The
  emulator's loop, its comment read literally, the F01 model and two controls give five different results.
- **Public documentation favours the emulator's pairing for the hardware, and nobody here has verified it.** The
  author of the driver writes, in the pull request that made the emulation work, that in the hardware "instructions
  in the ROM don't match the instructions being executed, and neither do their addresses". That is REPORTED. The
  driver has not been run against any microcode in this research, the two videos it is based on were not viewed,
  and nothing was measured.

A fourth result is about the method. Of 36 frozen predictions about what three pages say under each convention,
13 missed, for three causes that are recorded below. One of them corrects an expectation: an F01-encoded comb read by
the emulator's machine is not silent. It gives one echo of half, six samples late.

## Sources and their standing

| | |
|---|---|
| The loop | `midiverb.cpp` lines 155 and 159-252 at commit `296d44749f3d5e111552d823318c9368128d83f5`; file sha256 `cc8f05ed…fab29`; BSD-3-Clause; [S1](../sources.tsv) |
| The author's account | The discussion of MAME pull request #13283, 2025-01-27 to 2025-01-29, read 2026-12-19; [S15](../sources.tsv) |
| The history | Thirteen commits touch the file. Its first working revision `c9b8925e5d5b` (2025-01-29, "DSP emulation. Transitioned to working."), `f6f8f93830e7` (2025-05-18) and `52bd2c288a68` (2025-09-27) were read: the lines that choose the opcode and the delta are the same in all of them and in the revision above |
| Not obtained | A manufacturer document, the videos, any microcode, a measurement |

Standing: the driver is a secondary source whose author calls it an educational tool; the pull-request discussion is
the author's own account of the circuit. Labels follow the research's: VERIFIED is reproduced by a program here,
REPORTED is what a source says, NOT VERIFIED is neither.

## What the loop does

At slot `pc` of every sample, in this order:

    const u8 op = m_microcode->as_u8(rom_address + 1) >> 6;          // line 173: word pc-2
    rom_address = rom_base + 2 * ((pc + MAX_PC) & MAX_PC);           // line 174: word pc-1
    const u8 ram_row = m_microcode->as_u8(rom_address);              // line 175
    const u8 ram_col = m_microcode->as_u8(rom_address + 1) & 0x3f;   // line 176
    const u16 ram_offset_delta = (u16(ram_col) << 8) | ram_row;      // line 177
    ...
    m_ram_offset = (m_ram_offset + ram_offset_delta) & (m_ram.size() - 1);   // line 252: the last statement

`rom_address` is set at the end of the previous slot to word `pc-1`; at the first slot it is word 126. So the opcode
in force at a slot is word *s−2*'s, the delta added at the end of the slot is word *s−1*'s, and between them come
the memory access, the converter write and the accumulator. The comment above the loop says the offset "gets added
to the current RAM address *after* the execution of the instruction, so it affects the RAM access of the next
instruction" and that "the 2-bit opcode being executed comes from the *previous* instruction in ROM". The code matches
the comment if "the instruction" is the word whose delta is being added: its delta precedes the next word's opcode.
It does not match if "the instruction" is the word whose opcode is executing: then its own delta would follow it,
which is the F01 model.

| Slot | Opcode of word | Delta of word | Added |
|---|---|---|---|
| 0 | 126 | 127 | the last word's delta is the first added, at the input slot |
| 1 | 127 | 0 | |
| 2 | 0 | 1 | word 0's opcode acts after its own delta |
| 3 | 1 | 2 | |
| 126 | 124 | 125 | |
| 127 | 125 | 126 | |

## What the author has said

In the discussion of the pull request, 2025-01-28, on why the DSP is hard to present as a processor:

> On the one hand, there are some quirks that might make it less straightforward: instructions in the ROM don't
> match the instructions being executed, and neither do their addresses. Also, specific PC values change the effect
> of instructions.

> At the very least, it is a working, accurate reference to the discrete logic circuit that makes up the DSP.

On the address arithmetic: "The actual hardware is just an adder that overflows and wraps around." On the ROM: the
device has fourteen address lines and the top one of the ROM is tied high. The commit is titled "Transitioned to
working", from a driver whose DSP "just a passthrough" eight days before; the lines that choose the opcode and the
delta have not changed since.

What this establishes and what it does not: the author states that the hardware delays the instruction and the
address relative to the ROM, and that the driver reproduces it with real microcode. The latencies themselves, two
slots for the opcode and one for the delta, come from the loop alone; the discussion gives no number for either.

## Five models

A model is a latency and an order. At slot *s* the opcode in force is word *s − latency*; the delta added at the end
of the slot is that word's own (*after*) or the next word's (*before*).

| Model | Latency, order | What it is |
|---|---|---|
| A | 0, after | `machine.py`: the F01 case study |
| N | 1, after | the comment read literally: the opcode of the previous word, its own delta after it |
| L2 | 2, after | control: the driver's latency, F01's pairing |
| B0 | 0, before | control: F01's latency, the driver's pairing |
| D | 2, before | the driver's loop |

The two parameters are independent. Latency decides which words' opcodes are in force at the three converter slots.
Order decides whether an opcode acts at the address before or after its own delta.

## Seven aspects

| Aspect | A: the F01 model | D: the driver's loop | Standing |
|---|---|---|---|
| Instruction fetch | a word is read as it executes | word *j* is addressed at slot *j+1*, for its delta; its opcode byte is read again at slot *j+2* | VERIFIED of the two restatements; NOT VERIFIED of hardware |
| Opcode execution | at slot *j* | at slot *j+2*, under the control signals of that slot | the same |
| Address update | last statement of slot *j*: word *j*'s delta | last statement of slot *j*: word *j−1*'s delta | the same |
| Pipeline initialization | address, accumulator, register and memory start at zero; words run from 0 | the same state; the first sample begins with words 126 and 127, and the first delta added is word 127's | the same |
| Program wraparound | the address is never reset; word 127's delta is the last of a sample | the pipeline crosses the sample boundary: in steady state a period runs opcodes 126, 127, 0 to 125 and adds deltas 127, 0 to 126 | the same |
| Accumulator | 16 bits, wraps; cleared by bit 0 of the opcode in force, converter slots included; loaded at every other slot; carried across samples and programme changes | identical: the same statements, in another order of words | the same |
| Delay-memory access | one access a slot at the address as it stands: bus, write, converter, accumulator, address | the same, at the address reached with the deltas of words up to *s−2* | the same |

Under D each word's opcode acts at the address its own delta has already reached. Under A it acts at the address
before. That is the whole difference of the machine; the latency only moves the converter slots.

## The re-encoding

Define, with indices modulo 128:

    rho(W)[j]      = (W[j+2].opcode, W[j+1].delta)
    rho_inv(V)[k]  = (V[k-2].opcode, V[k-1].delta)

At every slot *s*, D running rho(W) has in force the opcode of W[s], because `rho(W)[s-2]` carries it; reaches the
address that A reaches for word *s*, because the deltas applied are the same ones in the same order; and adds
W[s].delta at the end. Bus, write, output and load are therefore the same at every slot, in the first sample as in
any other. D of rho(W) is A of W, and A of rho_inv(W) is D of W.

This was predicted in the criteria file and then run: nine original programmes (through, a delay, a comb, a comb of
three quarters and a negated comb, the last four at lengths 7 and 800) under three stimuli, compared on both output
channels, the whole memory, the accumulator, the register and the address. **27 of 27 identical, in both
directions**, and the (0, after) member of the family gives the outputs of `machine.run` in all 27.

Two consequences. The F01 results are behaviours of the emulator's machine, of the re-encoded programmes. And no
output of either machine can say which convention a ROM uses: every behaviour exists under both.

## Six programmes that tell the models apart

Each is all `(ADDHF, 0)` except the words named. Values are the bus at the right and the left converter slot.

| | Input | A | N | L2 | B0 | D |
|---|---|---|---|---|---|---|
| E1: word 126 is STPOS. Which opcode is in force at the input slot | 4096 | 4096, 4096 | 4096, 4096 | 0, 0 | 4096, 4096 | 0, 0 |
| E2: word 96 is STPOS. Which at the right converter | 512 | 24320, 24320 | 512, 24320 | 512, 24576 | 24320, 24320 | 512, 24576 |
| E3: word 10 is STPOS with +8, word 11 has −8. Own delta before or after | 1024 | 4608, 4608 | 5120, 5120 | 5632, 5632 | 1024, 1024 | 1024, 1024 |
| E5: word 127 has +7, word 0 has −7. The first delta of a sample | 1024 | 0, 0 | 1024, 1024 | 1024, 1024 | 1024, 1024 | 1024, 1024 |
| E6: word 96 is STPOS, word 120 is LDHF. The accumulator across samples 1 and 2 | 128 | 6080 / 30400 | 128, 6080 / 128, 27360 | 128, 6144 / 128, 24576 | 6080 / 30400 | 128, 6144 / 128, 24576 |

The five columns differ. E1 separates by latency, E2 names the latency, E3 decides the order, and E5 and E6 show the
first delta and the accumulator. A uniform programme gives the same output under all five, as it must.

**Result of the first run: 15 of 15 index entries, 30 of 30 values.** The predictions were committed at `22fc20f`,
before `pipeline.py` existed.

## What an image says under a convention

Three original pages, each written for A and re-encoded for D, each read by both machines. Stimulus s2 is an impulse
of 4096, three samples later another, then silence; s1 has only the second impulse. A page is *silent* when s2
produces nothing, and has *memory* when its outputs for s1 and s2 differ from the second impulse on.

| Read by | Written for | `through` | `delay7` | `comb7` |
|---|---|---|---|---|
| A | A | the input, no memory | the input seven samples late on both channels, memory | an echo of half at seven samples, memory |
| D | A | silent | silent | **one echo of half, six samples late**, memory |
| D | D | as designed | as designed | as designed |
| A | D | the input, no memory | seven samples late on both channels, memory | the input unchanged, no memory |

**Result of the first run: 23 of 36.** The thirteen misses, by cause; [pipeline_failures.py](pipeline_failures.py)
derives each value from its cause without running the machine and `--check` holds:

| Count | Cause |
|---|---|
| 6 | vectors of a page that passes the input omitted the second impulse of the stimulus |
| 2 | the delay's right converter was taken as reading the current input: the move to the delayed cell is the delta of slot 0x5F, so both converters read that cell |
| 2 | the comb's delta of −7 placed one slot late: read by A, the re-encoded comb passes the input, not half of it |
| 3 | the same slip in the other direction: read by D, the comb is not silent. Its read at slot 4 lands on cell n−6, the input cell of sample n−6, and its store goes to cell n+1, which nothing reads |

The criteria file is unchanged. An amendment that corrects these thirteen is the owner's to approve; until then the
image test counts as 23 of 36.

What the table says for a real ROM. A page written for A and read by D loses its input unless it reads a cell that
an earlier sample's input occupied: a passthrough and a delay fall silent, a comb becomes one echo. A page written
for D and read by A is altered, not silenced. So on an authorized image, pages that are silent under one convention
and not the other are evidence; pages audible under both are not, and only an independent account of what each
programme should do can decide them. The driver's header gives one such account: the sixty-fourth programme is
silence and the other sixty-three are effects.

## What this changes in F01

- `experiment-results.tsv`, `criteria.toml` and `failure-analysis.md` are unchanged, and remain results of the
  model A. They are not characterised here as hardware behaviour.
- Each statement of the case study of the form "instruction *k* does X" holds of slot *k* in both machines. That of
  the form "word *k* does X at slot *k*" holds under A's convention only.
- The engineering consequences are properties of the programmes and of the slot semantics the two machines share.
  They hold under D for the re-encoded programmes; nine of them were checked, as above.
- [machine.py](machine.py) says that a delta is added after its instruction. That is model A. Under the driver's
  loop a word's delta is added one slot before its opcode acts.
- `pipeline.py` adds the family; `machine.py` is not changed, so that the frozen results keep the model they were
  made with.

## What would settle the hardware question

1. The two videos the driver is based on: the author's analysis of the circuit, which would show what is latched
   and for how long. Public; not viewed here.
2. A manufacturer service manual or schematic. Not obtained.
3. Real microcode, decoded under both conventions, with the table above applied page by page. It needs the
   authorization points of [proposal.md](proposal.md); none has been answered, and no firmware has been acquired.
   [rom_image.py](rom_image.py) is ready for that day: it lays 64 programmes into a 16384-byte image as the driver
   reads it, reads the upper half of a 32768-byte file, decodes a page under either convention, and lists the
   entries of an archive by name, size and CRC-32 without extracting anything. Its vectors are worked out from the
   driver's three lines; no image of a product has been read.
4. The driver run against real ROMs, or a measurement. Neither is possible with what is installed, and neither is
   proposed for installation.

## How to run

    python3 -B evals/firmware-reverse-engineering/f01/pipeline.py
    python3 -B evals/firmware-reverse-engineering/f01/pipeline_failures.py
    python3 -B evals/firmware-reverse-engineering/f01/rom_image.py
    python3 -B evals/firmware-reverse-engineering/f01/pipeline_experiment.py
    python3 -B evals/firmware-reverse-engineering/f01/pipeline_experiment.py --check-notices
    python3 -B evals/firmware-reverse-engineering/f01/pipeline_failures.py --check

The experiment exits 1 while the thirteen misses stand. `--check-notices` plants one alteration in each kind of
comparison and exits 0 only if each is reported. The experiment needs Python 3.11; the self-tests do not.
The runs are in [runs/pipeline-first-run.txt](runs/pipeline-first-run.txt), as it happened, and
[runs/pipeline-second-run.txt](runs/pipeline-second-run.txt). The first reports the translation as a miss because the
runner compared two different strings, "identical in 27 cases" with "identical"; the second comes after that label was
corrected. The criteria were not touched between them, and the thirteen misses are the same in both.
