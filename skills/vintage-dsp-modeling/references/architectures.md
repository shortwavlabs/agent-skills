# Architectures

What is documented about the machines the research read, and what a model takes from each. Every row is REPORTED: what
the named source says. Nothing was measured, and no programme of any of these machines was read.

## What a firmware image holds

Before a model can be built, the input has to say what kind of thing the device's signal processing is. Four answers
were found among the devices surveyed, each from a secondary source:

| Relation | Device | What the source says |
|---|---|---|
| The algorithm is a ROM of its own, read by hard-wired logic | Alesis MIDIverb, MIDIFEX | A controller handles buttons, display and MIDI and selects a programme. A processor built from discrete logic loops over 128 two-byte instructions per sample. The MIDIFEX is the same hardware with a different DSP ROM |
| One image holds control code and DSP code | Access Virus B, C | One flash chip, bank-switched into an 8051-family controller; some banks hold DSP56300-family code and data, which the controller uploads at start |
| The algorithm is inside a DSP chip | Roland DEP-5 | A reverb processor runs from its own mask ROM; the EPROM is control firmware. That the entry does not contain the reverb is INFERRED |
| Unknown | Several Ensoniq machines and others in the survey | The control processor is identified; where the effect programs live was not read |

An EPROM image is control firmware by default. A model can be EXACT only where the programme is recovered; where the
algorithm is inside a chip with a mask ROM, a model is DERIVED from documentation at best, unless the programme is
recovered from the chip.

## Documented machines

| Machine | Processors | Schedule and rate | Delay memory | Control |
|---|---|---|---|---|
| Alesis MIDIverb, MIDIFEX | An 80C31 controller; a processor of discrete logic running custom microcode | 128 instructions per sample, the same for every programme; each two bytes, a 2-bit opcode and a 14-bit offset delta. A 6 MHz clock, two cycles per instruction: 23,437.5 samples per second. Instruction 0 reads the converter; 0x60 writes the right output and 0x70 the left | 16,384 words of 16 bits, addressed by deltas modulo the size | The controller selects the programme, the top six bits of the microcode address. The 64th programme is silence, and it runs temporarily while effects are switched |
| Eventide H3000 | Three processing elements, each a TMS32010 with a pair of PROMs that fix its number; a brain processor | The sample clock is 44.1 kHz. An element's clock is given as about 18.6 MHz on one page of the manual and 18.35 MHz on another, divided by four into instruction cycles; the two disagree | A "64 K word array" of 64K by 4 DRAMs, a delay of up to 1.5 s, addressed through address registers that increment | Three 16-bit mailboxes, each a pair of octal latches, among the brain and the elements; a reset is asserted in an element whenever the brain loads a programme. One converter is written asynchronously for pitch shifting |
| Lexicon PCM 70 | A master processor, a slave processor, a high-speed processor | The high-speed processor runs a 32-bit microprogram in 128 steps of 230 ns, with 18 three-bit multiply-accumulates per cycle | Addressed by position minus offset | The low 24 bits of each control-store word are writable; the slave processor loads them |
| Access Virus B, C | Virus B: an 8051-type controller at 12 MHz and a DSP56311. Virus C: an 8051-type controller at 24 MHz and a DSP56362 at 120 MHz | Not read | Three SRAM parts of about 128 kwords, with program, X and Y spaces mapped to the same memory | The controller uploads the DSP code and data at start |
| Ensoniq VFX, VFX-SD, EPS, SD-1, SQ-1; ASR-10 | An ES5505 for voices and an ES5510 for effects; the ASR-10 has a 68302, an ES5506 and an ES5510 | Not read | Not read. The effects processor's registers are in the memory map | Not read |
| Ensoniq DP/4+ | Four ENSONIQ Signal Processor chips with 16-bit converters | Not read | Not read | A new algorithm is loaded into the chips when a preset is selected. In one pitch-shift algorithm, one chip is given to zero-crossing detection for splice synchronization, from 55 to 555 Hz |
| Roland DEP-5 | An MB87126 reverb processor | 160 steps per 32 kHz frame, from 35-bit words | Not read | The reverb programme is in the processor's own mask ROM |

Sources and their standing:

- **MIDIverb.** The MAME project's driver at a pinned revision. Secondary; an educational tool by its author's
  description. Its schedule is reproduced on the restated model.
- **H3000.** The manufacturer's service manual, primary: Clock generator and PEL synchronization p. 26 and 27,
  Processing Elements p. 30, Global Control Circuitry p. 36 and 37, Brain Processor p. 28, Bulk Memory p. 37, Output
  Section p. 42. The attribution of p. 28 and p. 42 is by section title; the others were read. For the instruction
  cycle, the TMS32010's User's Guide, primary.
- **PCM 70.** The manufacturer's service manual, primary: circuit description §4.3 and Writable Control Store §5.3.4.
- **Virus.** A MAME driver, secondary, for the board; the DSP56300 family manual, primary, an excerpt, for the
  arithmetic: 24-bit operands, 56-bit accumulators, separate address generation for X and Y.
- **Ensoniq VFX family and ASR-10.** Two MAME drivers, secondary. The ES5510's instruction, as the emulator's recent
  decoder describes it: 48 bits, the top 45 used, four 24-bit operand register addresses and an ALU opcode. That
  decoder was written in 2026 and corrected once; it is the emulator's account, not a manual's.
- **DP/4+.** The manufacturer's reference manual, primary (p. 30 for the loading of an algorithm). For the DP/4+ only:
  its statements are not carried to the DP/4 or the DP/2 without their manuals.
- **DEP-5.** Secondary.

The ES5510 has no document in the research record: its arithmetic is not stated in this skill. The TMS32010's is,
from its User's Guide, in [machine arithmetic](machine-arithmetic.md). What the H3000's own programmes do with it is not
known: they were not read.

## Three constraints, and what they did to the designs

- **A fixed number of steps per sample is a real-time budget stated in the hardware.** 128 instructions in the
  MIDIverb, 128 steps in the PCM 70's high-speed processor, 160 in the DEP-5's reverb processor. An algorithm either
  fits or does not exist. REPORTED. On the MIDIverb model, 125 instructions remain beyond the three fixed slots.
  VERIFIED for the model.
- **Delay memory was the scarce resource and the main state** of the two reverberation machines read. REPORTED for
  the sizes; INFERRED for the scarcity.
- **Work passes between processors at a rate of its own.** Mailboxes in the H3000, a control store loaded by a slave
  processor in the PCM 70, an algorithm loaded per preset in the DP/4+, a programme selected by a controller in the
  MIDIverb. Each is REPORTED; that they form one pattern is INFERRED. [Modeling](modelling.md) says what it means.

## What a model takes from a row

- **The rate.** Run the model at the machine's own sample rate. The MIDIverb's 23,437.5 Hz is 6 MHz over two cycles
  and 128 instructions.
- **The schedule.** A fixed step count bounds the programme. A model of a programme written for such a machine should
  fit the count, or say why it does not.
- **The memory.** The size of the delay memory is the longest delay; where the address wraps modulo the size, every
  cell is reachable in one step.
- **The control path.** How, and how often, a parameter reaches the signal path: a mailbox, a control store, a reload.

## An emulator's driver as a source

A driver is a secondary source. Its account of the discrete logic can be the best there is, and a model built from it
is DERIVED, with the driver's limits.

- **Read what the author says of it.** The MIDIverb driver's header says it is based on two videos and "intended as
  an educational tool"; in the project's discussion the author writes that it is "a working, accurate reference to
  the discrete logic circuit". Both matter for what the model may be said to be.
- **The driver's loop and a restated model can differ, and be one machine.** The driver's loop executes at each slot
  the opcode of one instruction and applies the delta of another; the restated model pairs each instruction's opcode
  with its own delta. The two are one machine under an exact re-encoding of the programme, checked on 27 programmes
  and stimuli in each direction: outputs, memory, accumulator and address all agree. So the restated model's results
  hold for the re-encoded programmes, and no output says which convention a real ROM uses.
- **Separate the members of a family with frozen programmes.** Six original programmes, with predictions frozen before
  the run, told five pairing models apart. Thirteen of 36 predictions missed, each since accounted for by its cause.
  The method is in the `firmware-reverse-engineering` skill's reference on qualification.

What would settle the MIDIverb's pairing is the device's own microcode, or a measurement, or its manual; none of the
three is in hand. The real microcode needs the authorization described in the research record.

## How far this goes

- Two service manuals and one reference manual were read, in part, for the rows above; the DSP56300 family manual as
  an excerpt. The rest is secondary.
- The survey of architectures holds a list of statements from memory that were not checked. None is used here.
- No machine in the table was measured, and no model of one runs at its documented rate on a target.
