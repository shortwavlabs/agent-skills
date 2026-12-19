# F01: the Alesis MIDIverb processing architecture

A first architectural case study. It documents a processing architecture from a public secondary source, derives the engineering consequences of that architecture, and tests them with **original microcode** on a restated model of the documented machine. No firmware was downloaded, opened or executed, and no microcode of any product is used or reproduced. The programmes here are an independently developed model made to learn the principles; they are **not** the device's implementation, and nothing below says what the device's sixty-three programmes do.

## Source and its standing

| | |
|---|---|
| Document | The MIDIverb driver of the MAME project: `src/mame/alesis/midiverb.cpp` |
| Revision | Commit `296d44749f3d5e111552d823318c9368128d83f5`; file sha256 `cc8f05ed3359ad4729f4c8f59ad571da3fa4ea0227eaf28bef4f62acad1fab29`; read 2026-12-18 |
| Licence | BSD-3-Clause |
| Standing | **Secondary.** Its author states that it is based on two videos and is an educational tool |
| Not obtained | A manufacturer service manual or schematic. The two videos were not viewed |

## The documented architecture

| Aspect | As the driver describes it |
|---|---|
| Control | An 80C31 microcontroller reads the buttons, drives the displays, listens to MIDI and selects the programme |
| Processor | Discrete logic running custom microcode; no microprocessor |
| Instruction | Two bytes: a 2-bit opcode and a 14-bit memory offset delta |
| Schedule | 128 instructions per sample, the same for every programme; the programme number is the top six bits of the microcode address |
| Fixed slots | Instruction 0 reads the converter; 0x60 writes the right output, 0x70 the left |
| Arithmetic | A 16-bit accumulator and a 16-bit register. `ADDHF` adds half of a memory word; `LDHF` clears the accumulator and loads half; `STPOS` stores the register; `STNEG` stores its complement |
| Memory | Four 16K by 4-bit dynamic RAM parts: 16384 words of 16 bits |
| Addressing | After each instruction its delta is added to the memory address, modulo 16384 |
| Pipeline | As the driver's loop has it, each slot executes the opcode of instruction i−2 and applies the delta of instruction i−1. The restated model pairs an instruction's opcode with its own delta and applies the delta after it. The two are one machine under an exact re-encoding; [execution-models.md](execution-models.md) establishes what differs, and what the author has said |
| Timing | 6 MHz clock, two cycles per instruction: 23,437.5 samples per second |
| Conversion | A 12-bit converter of the digital-to-analogue and successive-approximation kind, in the driver's account. The driver gives the processor 13-bit odd input samples and clamps its output at ±4095, where it says the hardware has saturation logic |

## Engineering consequences

Each follows from the documented model. None was read from the device.

1. **Delay length costs memory, never instructions.** The address wraps modulo the memory size and a delta reaches halfway round in either direction, so every cell is one instruction from every other. A delay of any length up to 16,383 samples (699 ms) is one hop. Measured: the same comb uses seven instructions at a length of 1, 7, 8000 and 16000 samples.
2. **The budget is 125 instructions beyond the three fixed slots, and a loop is cheap.** A comb with a half in its loop takes four more instructions: three half-adds and a store.
3. **Nothing survives to the output slot.** Every instruction between the input slot and the output slots changes the accumulator and the register, and no instruction clears the accumulator without loading a half into it. A computation starts right after the input slot, ends in a store, and the output slots read memory.
4. **Coefficients are sums of halves.** A half costs one instruction. Three quarters needs a second ring of memory for the stored half and seven instructions. Decay therefore comes on a grid: with a half in the loop an echo train falls 60 dB in 9.97 passes, with three quarters in 24.01.
5. **The accumulator wraps.** In the driver's model a sum above 32767 does not saturate. A comb driven by a constant 30000 settles into a cycle between 16310 and −27381 instead of the 60000 an ideal loop would give. The output converter clamps, by the driver's account; the loop does not.
6. **Negation is a one's-complement store.** `STNEG` writes the complement, one below the negation, and it can only complement what is in the register. An output comes back into the register only through two halves, which clear the last bit of an odd value. A comb that subtracts through this store is not y = x − ½ y[n − L].
7. **The halving rule matters, and it is not known.** Three rules were tried. They agree on positive values and part ways on negative ones.

## Experiments

The criteria were worked out by hand and committed (`88fce42`) before [machine.py](machine.py) had ever been run. [criteria.toml](criteria.toml) is unchanged since. The result is [experiment-results.tsv](experiment-results.tsv): **86 values with limits frozen beforehand, 62 inside and 24 outside**, and one value with no limit (below).

| Experiment | What it shows |
|---|---|
| through, delay | The model passes samples exactly; a delay of any length takes three instructions |
| comb | y = x + ½ y[n−7] under an impulse: fourteen echoes, 8192 down to 1, then exactly zero; equal to the integer recurrence |
| comb_three_quarters | Twenty-eight echoes to zero; quantization begins at the seventh (1093 for 1093.5) |
| half_rules | The same comb under an impulse of −8192: toward zero gives fourteen echoes; the driver's rule gives thirteen and scales the input too; halving toward minus infinity never returns to silence |
| negated_comb, negated_rules | The one's-complement comb: a shorter tail than the design intended; with halving toward minus infinity, 0 and −1 alternate forever |
| overflow | The cycle of a loop driven beyond full scale |
| dc_gain, response | A gain that settles at 3999 for an ideal 4000; 1334 against −1333 where the ideal is 1333.3 |
| decay, density, reach | Numbers from the architecture: passes to −60 dB, echoes per second for four ideal combs, the longest delay |

## What the frozen predictions showed

**The first run missed 46 of 86.** I had misread one instruction. `LDHF` is a *load* of a half, as its name says; I took it for a store of zero and used it as a clear away from the input slot. Every programme built on it had an unintended extra tap: the comb with a half was a two-tap loop. The machine's code followed the driver; my prose and my microcode did not.

**The second run missed 29.** The corrected programmes follow the intended recurrences. A second error remained in the negated comb: it stored the complement into the output's own cell before the output slots read it, so the converters emitted the complement. The remaining misses were no longer about the construction.

**The third run missed 24**, and that is the result.

The table each run printed is kept as it was: [first-run.txt](runs/first-run.txt), [second-run.txt](runs/second-run.txt) and
[third-run.txt](runs/third-run.txt), each of 86 values under the programmes of that run. The programmes of the first two are
not those of [experiment-results.tsv](experiment-results.tsv); the criteria were the same file throughout. The committed
table has one row more than the third run's: `rebuild_mismatches`, with no limit. It was added to the experiment after
the third run to test why the negated comb missed, so it confirms an explanation and is not a prediction; it cannot
fail, and it is counted with neither the 62 nor the 24. The two tables agree on the 86 values they share.

| Why the 24 missed | Count |
|---|---|
| The misread instruction had inflated the frozen cost of three programmes | 5 |
| The frozen ideal for the negated comb assumed an exact complement; the instruction set cannot store one | 9 |
| Arithmetic slips in my criteria: a logarithm, a division, a conversion, a sum, and the asymmetric rule applied to the input path as well | 7 |
| A truncating loop settles one step below its exact fixed point: 3999 for 4000 | 3 |

[failure-analysis.md](failure-analysis.md) accounts for each of the 24 with the rule that gives the measured value,
derived after the fact and labelled so; [failures.py](failures.py) holds every rule to the committed table.

Three findings came out of the misses:

- **A loop that truncates stalls short of its fixed point.** Approached from below, y = 2000 + ½ y reaches 3999 and stays: 2000 + half of 3999 is 3999. Both an even and an odd input give 3999.
- **The driver's halving rule is asymmetric.** It halves an odd negative value toward zero and an even negative value one further. Under it an impulse of −8192 enters the loop as −8190, the tail is one echo shorter, and its sum is −16356 against −16383 for a symmetric rule. A symmetric signal would come out with a small offset.
- **A complement of a rebuilt value.** The negated comb gives twelve echoes, not fourteen, and differs from the ideal ±½ comb by up to 2, where 1 was predicted. The machine equals the recurrence the instruction set allows (`rebuild_mismatches` is 0).

And two that were predicted and held:

- **Halving toward minus infinity never returns to silence.** A negative residue of −1 halves to −1: the comb's tail sticks at −1, and the one's-complement comb alternates between 0 and −1 at every other echo. A rule that halves toward zero ends every tail exactly.
- **Overflow is a limit cycle, not a saturation.** 30000 into the comb gives a cycle of 16310 and −27381.

## Principles worth transferring

General statements, each demonstrated here on the model and each to be checked before use elsewhere.

- Address arithmetic that wraps modulo the memory size makes delay length free in instructions. Cost then sits in the coefficients, and only in the coefficients.
- When every instruction changes the accumulator, the shape of a programme is forced: compute, store, read back. Count the stores.
- Multipliers built from shifts give a grid of decay times, and each step of the grid costs instructions and memory.
- The rounding rule inside a feedback loop decides whether a tail ends. Toward zero it always does; toward minus infinity small residues do not die.
- A truncating recurrence can settle one step away from its own fixed point.
- A one's-complement negation is an error of one, and it compounds with any loss of a least significant bit before it.
- An accumulator that wraps turns overdrive into a large oscillation. Where saturation is wanted it must be built.
- Freeze predictions before running. Forty-six wrong values in the first run were worth more than a passing table: they found a misread instruction in a few seconds.

## Limits and open questions

- **One secondary source.** Whether the hardware halves as the driver does, whether its accumulator saturates, and what its real programmes do are unknown. The driver's asymmetry on even negative values may be a fault of the driver.
- **The restated model is not the driver's machine.** The model pairs an instruction's opcode with its own delta; the driver's loop executes the opcode of instruction i−2 with the delta of instruction i−1. Every result here is for the model. [execution-models.md](execution-models.md) shows that the two are one machine under an exact re-encoding, so these results are also what the driver's machine gives the re-encoded programmes; what they do not say is which bytes of a real ROM pair an opcode with which delta. The author of the driver states that the hardware delays the instruction and its address as the loop has it. That is REPORTED: no microcode has been read.
- **One construction per structure.** The instruction counts here are what these programmes use, not a minimum.
- **No multi-branch structure was built.** Summing several combs is awkward on this machine because every store changes the accumulator; what it costs is an open question.
- **No allpass, no measurement of hardware, no listening.**
- The wrong limits are in the frozen file and stay there. [failure-analysis.md](failure-analysis.md) says what each should have been and why it was not.

A binary study of the microcode ROM is proposed, not begun: [proposal.md](proposal.md) states the questions that remain, which of the device's two stores answers each, the image, the authorization it needs and its budget. Nothing has been acquired.

## How to run

    python3 evals/firmware-reverse-engineering/f01/experiments.py
    python3 evals/firmware-reverse-engineering/f01/experiments.py --check
    python3 evals/firmware-reverse-engineering/f01/failures.py --check
    python3 -B evals/firmware-reverse-engineering/f01/pipeline_experiment.py

The pipeline study's own commands are at the end of [execution-models.md](execution-models.md). Each of `machine.py` and `microcode.py` has a `--self-test`. Python 3.11 or later is needed for the criteria file. Standard library only.
