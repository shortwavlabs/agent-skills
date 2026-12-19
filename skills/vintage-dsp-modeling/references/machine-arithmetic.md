# Machine Arithmetic

What is known about the arithmetic of vintage fixed-point machines, and how far each statement was checked. The rules
in general terms are in the `dsp` skill, in its reference on fixed-point arithmetic: five rules, integer loops, and how
to verify fixed-point code. This file adds what is specific to a machine, with the machine named.

Labels: VERIFIED is reproduced by a program on a model in the research record, never on hardware; REPORTED is what a
named source says; INFERRED is argued from evidence. **No statement here was checked on a device, and no model is a
device's implementation.**

## Word lengths and accumulators, as documented

| Machine | Arithmetic, as its source describes it | Source | Label |
|---|---|---|---|
| Alesis MIDIverb and MIDIFEX | A 16-bit accumulator and a 16-bit register. No multiplier: each value put on the bus is halved and added to the accumulator; the other operations clear it, negate, and read or write delay memory | The MIDIverb driver of the MAME project at a pinned revision. Secondary: its author calls it an educational tool, based on two videos | REPORTED; reproduced on a restated model, VERIFIED |
| Motorola DSP56300 family (Access Virus B and C) | 24-bit operands, 56-bit accumulators, separate address generation for X and Y | The family manual; an excerpt was read. Primary | REPORTED |
| Lexicon PCM 70, high-speed processor | A 32-bit microprogram word; 18 three-bit multiply-accumulates per cycle | The service manual. Primary | REPORTED |
| Roland DEP-5, reverb processor | 35-bit words in its own mask ROM | Secondary | REPORTED |
| Eventide H3000, TMS32010 family | 16-bit words and a 32-bit accumulator. A status bit, OVM, is the overflow mode: with it reset a result beyond the accumulator's range stays in it; with it set the accumulator is held at its largest or its smallest value, 7FFFFFFF or 80000000. A store of the high word shifts the whole accumulator by 0, 1 or 4 and takes the high-order bits. Rounding is not a mode of the machine: a programme that rounds adds one at shift 14 and then stores shifted by 1 | The First-Generation TMS320 User's Guide, SPRU013: pages 1-5, 3-8, 3-20, 3-25, 4-59, 4-65 and 5-35 to 5-48. Primary | REPORTED; five programmes written for that arithmetic, none a device's, run on a model under each setting: VERIFIED for them |

A model takes its word length, its accumulator width and its multiplier from such a row, and from nothing else. Where
no document was read, the arithmetic is not assumed; it is on the [research agenda](research-agenda.md).

## What the models showed

Each finding comes from one machine, and is to be checked in yours before it is relied on.

### The overflow mode and rounding, on the TMS32010

Five programmes written for the TMS32010's arithmetic, none of them any device's, were run under both settings of the
overflow mode and with and without the rounding the User's Guide programmes. A second interpreter, written from the
guide, gave the same outputs as the reference written from the datasheet.

- **A positive overflow, stored shifted by one, comes out as -1; a negative one as 0.** `7FFFFFFF` shifted left is
  `FFFFFFFE`, whose high word is `FFFF`; `80000000` shifted left loses its one. Where the previous sample's word is
  added back after a negative saturation, the output is that word. A model that saturates and then stores shifted by
  one wraps in the store, in the direction opposite to the overflow. VERIFIED on the model.
- **The setting changes a sum and an integrator, and nothing that does not reach the range.** VERIFIED.
- **Rounding is the programme's.** With one added at shift 14 before each store shifted by one, a one-pole filter's
  output moved by up to 4 and a gain's by 1; three programmes that put whole numbers in the high word did not change;
  and with the mode set, a half added after a saturation kept an integrator's stored word at -1 where it had stepped
  down. VERIFIED. A model takes the rule from the programme, not from the machine.
- **Which setting a device's programme runs under is in the programme.** None of the five sets it. The H3000's own
  programmes were not read, and no claim is made about them.

### The accumulator: width, guard bits, wrap and limit

- **A wide sum that wraps is exact where a limit on every partial sum is wrong.** On the synthetic processor, a sum
  of products whose partial sums pass full scale but whose total fits came out exact when the accumulator wrapped and
  when it had guard bits above the product. Twenty-one arithmetic vectors and five fixtures. VERIFIED.
- **A limit before rounding wraps.** An accumulator limited to 1 − 2⁻¹⁵ and then stored rounded half up gives −32768:
  the limit leaves 32767.99998, which rounds up to 32768 and wraps. Rounded first, the same value gives 32767. A model
  of a saturating filter that lacked the limit gave −15873 where the emulator gave −32768. VERIFIED.
- **Overflow inside a loop is a limit cycle, not a clipping.** On the MIDIverb model, a comb with a half in its loop,
  driven by a constant 30000, settles into a cycle of 16310 and −27381 where the ideal loop settles at 60000. When
  the drive stops it is exactly zero within 15 passes. With a limit to 32767 before each store it gives 32767.
  VERIFIED. Whether the hardware's accumulator saturates is unknown. The driver clamps at the output converter, at
  ±4095, where it says the hardware has saturation logic. REPORTED.

### Rounding inside a loop

- **Three halving rules part company on negative values.** The same MIDIverb comb was run with halving toward zero,
  with the driver's rule, and with halving toward minus infinity. They agree on positive values. The driver's rule
  halves an odd negative value toward zero and an even negative value one further: an impulse of −8192 enters the loop
  as −8190, its tail is one echo shorter, and its sum is −16356 against −16383 for a symmetric rule. VERIFIED on the
  model. Whether the hardware halves so is unknown; the driver's asymmetry may be a fault of the driver.
- **Halving toward minus infinity never returns to silence.** A residue of −1 halves to −1: a comb's tail sticks at
  −1, and a comb that subtracts through a one's-complement store alternates between 0 and −1 at every other echo. A
  rule that halves toward zero ends every tail exactly. VERIFIED.
- **A loop that truncates settles one step short of its fixed point.** Approached from below, y = 2000 + ½ y reaches
  3999 and stays, for an ideal 4000. VERIFIED.
- **Round against truncate.** On the synthetic processor, one feedback comb stored round-half-up and the same comb
  stored truncated toward minus infinity differ in every output sample. VERIFIED.

### Negation

The MIDIverb's negating store writes the one's complement, one below the negation, and it can only complement what is
in the register. A value comes back into the register only through two halves, which clear the last bit of an odd
value. A comb that subtracts through this store is not y = x − ½ y[n − L]: it gives twelve echoes where the ideal
gives fourteen, and differs from the ideal by up to 2 where a difference of 1 was predicted. VERIFIED. A model of such
a machine implements the store, not the negation.

### A gain quantized

In a comb of three quarters, quantization begins at the seventh echo: 1093 where the ideal is 1093.5. VERIFIED.

### A mode selected at run time

On the synthetic processor, a branch at each control tick on one bit of a parameter selects whether the accumulator
saturates. A model built from a description that did not say so was exact until a parameter write was pending, then
differed by up to 16895. VERIFIED. Where a source does not show the mode changing, the model fails there.

## Multiplierless gains

The MIDIverb, as the driver describes it, has no multiplier, so a gain is a sum of halves. Measured on the model:

| In the loop | Instructions, of the 128 per sample | Memory | An echo train falls 60 dB in |
|---|---|---|---|
| Nothing: a delay of any length | 3, the three fixed slots | one cell per sample of length | It does not decay |
| A half | 7: 4 beyond the fixed slots, three half-adds and a store | one ring | 9.97 passes |
| Three quarters | 10: 7 beyond the fixed slots | a second ring of the same length, for the stored half | 24.01 passes |

INFERRED for the hardware, from the driver; VERIFIED for these constructions on the model. Other constructions may
cost less; no minimum was established.

What this means for a model:

- **A coefficient of such a machine is a sequence of instructions, not a number.** Model what the machine forms: the
  loop of halvings, each one rounding as the machine does. The nearest ideal coefficient is a different machine.
- **Decay comes on a grid.** A loop with a half decays at one rate and one with three quarters at another. An ideal
  coefficient between them is not what such a loop forms.
- **A delay costs memory and no instruction.** The address wraps modulo the memory size and a delta reaches halfway
  round in either direction, so every cell is one hop from every other: the same comb uses seven instructions at
  lengths of 1, 7, 8000 and 16000 samples. VERIFIED on the model.
- **Another trade of a multiplier for steps.** The PCM 70's high-speed processor makes 18 three-bit multiply-accumulates
  per cycle. REPORTED; no model was built of it.
- Reverberators built without a multiplier in general are in the `dsp` skill's reference on reverberator design.

## Coefficients kept as words

Where a machine keeps a constant as a stored word, a model uses the word, at its word length, and not the ideal
value.

- The PCM 70's control store is such a place: the low 24 bits of each control-store word are writable, and a slave
  processor loads them. REPORTED. No coefficient of any device is in this repository.
- On the synthetic processor, the two data-ROM words of one fixture were assigned to its coefficients on an
  identification stimulus. VERIFIED.

## Choices to fix before a model is written

Each changed output samples in at least one model.

| Choice | Where it changed a sample |
|---|---|
| Accumulator width, guard bits, wrap or a limit on every partial sum | The synthetic processor's vectors; the MIDIverb overflow cycle |
| A limit before or after rounding | The synthetic processor's saturating filter |
| The rounding rule inside a loop: toward zero, to nearest, toward minus infinity | A tail that ends, sticks at −1, or alternates; 3999 for 4000 |
| Negation as a one's-complement store | The MIDIverb's negated comb |
| A mode selected by the control path | The synthetic processor's fifteenth programme |
| The overflow mode: reset, or set to hold at the largest or smallest value | The TMS32010 programmes' three-term sum and integrator |
| A half added by the programme before a store shifted by one | The TMS32010 programmes' one-pole filter and gain; with the mode set, its integrator |
| Which instruction pairs with which address update | The MIDIverb under two execution models: [architectures](architectures.md) |

## How to verify a model's arithmetic

1. A second implementation that shares no code with the model, compared sample for sample with `scripts/grade.py`.
2. Vectors worked out by hand and frozen before the model runs: full scale and one below it, odd and negative values,
   a value that overflows, silence after a signal.
3. Where the source leaves a rule open, run each candidate rule on the stimulus. If two rules differ, the stimulus
   tells them apart on the device; if they agree on it, it cannot, and the difference stays unknown until a stimulus
   is found that does.

## How far this goes

- One documented machine was modelled, from a secondary source; one synthetic processor; and the TMS32010's
  arithmetic, from its User's Guide, on five programmes that are no device's.
- Of the TMS32010, what the User's Guide states of the overflow mode, the output shifter and rounding is here. What
  the H3000's own programmes do with it is not: they were not read. Of the DSP56300, only the three facts in the
  table were read from a manual. Its rounding, saturation and overflow behaviour are not stated here.
- No hardware was measured, and no recording of a device was compared with a model.
- The MIDIverb's own programmes were not read: every programme run on its model was written for the research.
