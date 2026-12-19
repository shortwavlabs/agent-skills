# Four case studies

Each study asks one engineering question that the `dsp` skill does not answer today, reads what a primary source says,
predicts numbers, and runs an experiment written for this study. 45 predictions were committed before the programs
ran (`c5e33e4`) and 2 more after the first run and before the second (`d195305`); the results are in [experiment-results.tsv](experiment-results.tsv) and repeat with
`python3 evals/dsp/experiments.py --check`. Classes of evidence are those of [methodology.md](methodology.md).

No firmware was read for any of this. Every experiment is this study's own code, in [experiments/](experiments).
All timings are from one desktop computer (Apple silicon, macOS). **Nothing was measured on embedded hardware.**

47 predictions were made; 45 held. The two that did not are reported where they belong, and one measurement error
of the first run is described in study 2. A follow-up to study 4, which the owner asked for, added 42 predictions
(`d340e75`, before its first run); all 42 held.

**How far these go.** Each principle below is a finding about the structures, word lengths, signals and measures
that were tested, and says which. None is a universal rule. Every criterion is numerical: a better number is not
shown to be a better sound.

## 1. Fractional fixed-point arithmetic

**Problem.** An agent writing for a processor without floating point must choose word lengths, what happens on
overflow, and how to round. The skill gives no guidance.

**Primary source, documented.** A manufacturer's application note on two generations of a 24-bit audio processor
family (L13, read in full). It states: a multiplier-accumulator of 24 x 24 + 56 -> 56 bits and two 56-bit
accumulators, so 8 bits above a 48-bit product; a choice of convergent or two's-complement rounding by a status bit;
a saturation mode that limits results to 48 bits "for algorithms that do not recognize or cannot take advantage of
the extension accumulator"; a sixteen-bit arithmetic mode; scaling bits and a limit flag. The family manual itself
(L8) was **not** retrieved: the manufacturer's site refused a plain client, and that was not worked around.

**Historical constraint, documented.** Dattorro (L1, section 1.3.3 and 1.3.4, read) gives coefficients as 24-bit
fractions, and describes delay memory of 16 or 24 bits as a design variable that decides how much care the
recirculating parts need.

**Experiments and results** ([fixed_point.cpp](experiments/fixed_point.cpp)), measured:

| Question | Result |
|---|---|
| A sum of 64 products whose partial sums pass full scale but whose total fits | Guard bits: exact. Plain wraparound: exact. Saturating every partial sum: wrong by 0.92 of full scale |
| The same when the total (1.2) does not fit | Guard bits, then one saturation: 1.0, the nearest value. Wraparound: -0.8 |
| A 16-bit one-pole smoother `y += (x - y) >> 8` | Stops 255 steps short when rising and reaches its target when falling. Rounded: 127 short. With 8 more bits of state: 1 short |
| A recirculating all-pass with 16-bit stored values, after its input stops | Rounding: stored values cycle at 1 step for ever. Truncation toward zero: exactly 0 |
| The cost of truncating toward zero while a sine plays | 3.9 dB more error than rounding. The paper says "from 0 to 6 dB" |
| Poles of a second-order lowpass in direct form, coefficients rounded to a word | 20 Hz at 48 kHz: cannot be placed with 14 fraction bits (error 100%), 0.004% with 30. At 1 kHz: 0.26% with 14 |

*A prediction that failed.* The limit cycle was predicted to be at least 1 step at the output. It is 1 step in the
stored values and 0.3 of a step at the output, which is the stored value plus 0.7 times the next. A rounded output
would hide it; the memory still holds it, and a larger network recirculates it.

**Transferable principles** (inferred from the above; each has its experiment):

1. Sum in a register wider than the product, or let the sum wrap; saturate once, at the end. Saturating each step is
   the one choice that is wrong even when the answer fits. Wrapping means arithmetic in which it is defined: an
   unsigned integer, or a processor's accumulator. In portable C++ the overflow of a signed integer is undefined,
   and this is not permission to rely on it.
2. A recursive average with a shift has a dead band of one step divided by the coefficient, on one side only. Keep
   the discarded bits, or widen the state by the shift.
3. Rounding is the more accurate quantizer and leaves limit cycles in recirculating structures. Truncation toward
   zero ends them and costs a few decibels of error. Choose by whether silence must be silent. Measured in one
   all-pass section and one shifting loop with 16-bit stored values; other topologies, word lengths and rounding
   points were not tried, and what a limit cycle does there may differ.
4. In direct form the quantity that places a low cutoff, `1 + a1 + a2`, shrinks with the square of the cutoff:
   two more coefficient bits for every halving (arithmetic, not swept here). Measured at two points only: 14
   fraction bits place 1 kHz and cannot place 20 Hz. For low cutoffs use more bits or another form.

**For the skill.** A fixed-point reference with these four rules, each with a runnable example and its number.
**Contemporary relevance, not demonstrated.** A current microcontroller with a floating-point unit meets these rules
in its converters and in any 16- or 32-bit integer path; that is reasoning, not a measurement.

## 1b. Follow-up: integer loops, from the firmware research

**Added 2026-12-18, on a branch of its own with a draft pull request.** A second research initiative, into vintage digital
audio firmware (`evals/firmware-reverse-engineering`), measured three things about integer loops that the skill did
not say. Its evidence stays there: study F00 (nineteen original programmes of a synthetic processor, expectations
frozen before analysis) and study F01 (a comb on a restated model of a documented architecture, criteria frozen
before the run). No firmware was read for any of it. This entry records what the skill took, and what the skill's own
check reproduces.

| Finding | Where it was measured | What the check of the block reproduces |
|---|---|---|
| The stored word ends a tail; the gain decides when | F01: fourteen echoes with ½ in the loop, twenty-eight with ¾ | The same, from the block's comb in C++: 8192 down to 1, then exactly zero; 78.27 dB of range; −90.3 dB at the last step |
| −60 dB comes at 9.97 passes with ½ and 24.01 with ¾ | F01. The frozen limit for the second did not hold (24.0111 to 24.0114 was written) | 9.9658 and 24.0118: arithmetic, not a measurement |
| Overflow is a limit cycle | F01: 16310 and −27381 from a drive of 30000 | The same two values; exact zero 15 passes after the drive stops; 32767 with a limit at the store |
| A limit before rounding wraps | F00: the frozen output of `firsat`, where −32768 comes out where a wrapping sum gives −15873 | −32768 from an accumulator limited to 1 − 2⁻¹⁵ and stored rounded half up; 32767 rounded first |
| A second integer implementation agrees sample for sample | F00: the prediction check, fourteen programmes of fifteen | Nothing: a statement about method, with its one exception named in the reference |

**Predictions.** The nineteen limits of the block's check were written before it ran, each by hand for the code of the
block (`checks/criteria.toml`, the entry `fixed-point.integer-loops-tails-overflow-and-saturation.1`). All nineteen
held on the first run, and the block was clean under the sanitizers.

**Can the check fail?** The block was changed six ways in a scratch copy, each a mistake a programmer could make, and
the check was run on each. Five were reported: `>>` for `/` in the loop moves the cycle to 16309 and −27382 and
leaves the state at −1 for ever (rule 4); ¾ as one truncation gives twenty-nine echoes, not twenty-eight; a limit
applied after the store gives −27381; a limit at 32768 gives −32768; an accumulator rounded before it is limited
gives 32767. The sixth, the unsigned reduction of the sum replaced by a signed remainder, gave every number the
same: it differs in what the language defines, not on this compiler. That run is not in the repository; this
description is what there is to repeat it by.

**Rebased on 2026-12-19**, onto the corrected research branch (`research/f01-execution-models`). Three of the rows were
measured on the restated model of F01. That model was shown on the same day to be the emulator's machine under an
exact re-encoding (`evals/firmware-reverse-engineering/f01/execution-models.md`): the numbers above are unchanged,
and they are still properties of the programmes, not a measurement of hardware. On the rebased revision the skill's
harness was run again: 90 blocks, 0 with a value outside its limit; `--check`, `--strict` and `--self-test` passed;
the block ran clean under the sanitizers.

**How far it goes.** One comb, 16-bit stored values, halving toward zero, one impulse and one constant. No second-order
section was driven into overflow, so nothing here says whether one recovers. Nothing was measured on hardware.

## 2. Reverberation without a multiplier

**Problem.** What can be built when the only arithmetic is adding and halving, and what does it teach about cost?

**Historical anchor, documented from a secondary source only.** An emulator's source (S2; the figures below re-read in the saved file) describes an early
low-cost reverberator whose sample processor is built from discrete logic: each instruction is a 2-bit operation and
a 14-bit memory offset, 128 instructions run per sample at 23,437.5 Hz, the accumulator is 16 bits, and a value read
from memory enters the sum halved. One search found no manufacturer document for that unit; nothing here is a
finding about the device beyond what that source states.

**The study's own machine.** A loop that can add, subtract and halve. Nothing of any product is in it.

**Experiments and results** ([multiplierless.cpp](experiments/multiplierless.cpp)), measured:

| Question | Result |
|---|---|
| Decay of a loop of 1000 samples at 32 kHz whose gain is built from k halvings (1 - 2^-k) | 0.31 s, 0.78 s, 1.6 s, 3.4 s for k = 1 to 4: each the prediction `-3 D / log10(g)` rounded up to a whole pass |
| An all-pass section with coefficient one half | All-pass within 2e-7 dB |
| The same loop in 16-bit integers, halving by an arithmetic shift, after a negative impulse | Never reaches zero: stays at -1 with one halving, at -5 with two. After a positive impulse: 0 |
| Halving toward zero instead | 0 in every case |

*A prediction that failed.* With two halvings the stuck value was predicted between -3 and -1; it is -5. The more
shifted terms a gain has, the larger the value that maps to itself.

*A measurement error.* The first run reported 0 for the stuck values. The program read the last sample of the run,
and the impulse sits in another of the loop's thousand positions. It now reads the whole last pass. The limits were
not changed.

**Transferable principles.**

1. The cost of a coefficient is the number of add-and-shift terms it needs, and decay time follows from loop length
   and that gain: a long decay costs either memory (a longer loop) or operations (more terms).
2. An all-pass section needs no multiplier: with a coefficient of one half it is still all-pass. Whether one half
   diffuses well enough was **not** tested; the section is all-pass for any coefficient.
3. An arithmetic shift rounds toward minus infinity. In a recirculating loop that leaves a constant negative value
   for ever: a DC offset, and the reason "the tail never ends" in integer code. Halve toward zero in feedback paths.

**For the skill.** Rule 3 belongs in the fixed-point reference; rules 1 and 2 in the reverberation section as a way
to count cost. **Contemporary relevance, not demonstrated:** the same counting applies to any fixed-point delay
network; no current platform was measured.

## 3. Reverberator structure under a memory and processing budget

**Problem.** Given a fixed amount of delay memory, which structure gives the decay asked for and a dense tail?

**Primary source, documented.** Dattorro (L1, sections 1.3 to 1.3.5, read from the text of the paper; the figures did
not survive text extraction and were not used). The paper states that a bandwidth of reverberation was once held to
need about 64K words of delay memory, that an early commercial unit had 16K words at 20 kHz, and that its own
network runs in about 22K words at about 30 kHz; that density comes from all-pass "diffusers" ahead of and inside a
recirculating "tank"; that all-pass lattices are insensitive to coefficient quantization and clip early at internal
nodes. A current effects chip's datasheet (L10, read) gives 32K words of delay memory, 1 s at 32.768 kHz, and 128
instructions per sample: the same budget terms, three decades on.

**Experiments** ([reverb_budget.cpp](experiments/reverb_budget.cpp)): three structures written here, each given
8052 words at 32 kHz (a quarter of a second) and a target decay of 1.5 s. Mixing time is when the share of samples
beyond one standard deviation, in 20 ms windows, first reaches 0.9 of a Gaussian's.

| Structure | Decay over target | Mixing time | Desktop time per sample |
|---|---|---|---|
| Four parallel recirculating delays | 1.03 | never in 3 s | not timed |
| The same, then two all-pass sections | 0.98 | never in 3 s | 12 ns |
| Four delays through an orthogonal matrix | 0.99 | 2320 ms | 10 ns |
| Two all-pass-and-delay sections in a ring | 1.13 | never in 3 s | 3 ns |
| The matrix network behind four all-pass sections (942 more words) | 1.00 | 160 ms | not timed |

Also measured: the matrix network without loss keeps its energy to 2e-16 over 10 s.

**Transferable principles.**

1. Decay and density are separate jobs. Loop gains `10^(-3 D / (T60 fs))` set the decay to within 3% in every
   structure where each loop decays alone or through an orthogonal matrix. Density comes from somewhere else.
2. With these lengths and this measure, none of the four-line structures was dense in time to matter: the matrix
   network mixed after its tail had decayed. Four all-pass sections ahead of it cut the mixing time fourteen-fold
   for 12% more memory. Not varied: the number of lines, other lengths, the same memory in more and shorter lines. That was a follow-up prediction, written after the first run and before its own (at most half; it gave
   0.07).
3. All-pass sections inside the loop store energy for a time that depends on frequency, so the simple gain rule is
   13% off for the ring: there the decay must be measured, not computed.

   All of this holds for the structures, delay lengths and memory budgets tried, and for one measure of density
   (how Gaussian short windows of the response are). It does not rank reverberators in general, and the measure is
   not a judgement of how one sounds.
4. An orthogonal feedback matrix is a property that can be tested: without loss, energy is kept.

**For the skill.** A reverberation section that starts from the budget (words, operations) and the two jobs, with
the decay formula, the diffusion step and the lossless test, and one tested network. The sibling language skills
already carry a four-line network as an example; this adds the reasons. **Contemporary relevance, not
demonstrated:** the desktop timings say only that these are small; they are not embedded figures.

## 4. Fractional delay, at rest and moving

**Problem.** Which interpolator for a delay line, and what happens when the delay time changes? The skill's delay
says a changing delay time gives no pitch artifacts, which the audit shows to be false.

**Primary source, documented.** Dattorro, part 2 (L12; sections 4.2 to 4.6, Fig. 23 and section 5.3 to 5.5 read). It
gives the linear and the all-pass interpolation formulas, analyses the high-frequency loss of linear interpolation,
and concludes that all-pass interpolation "minimizes amplitude distortion" while transient distortion limits its
useful range "to about plus or minus one semitone".

**Experiments** ([fractional_delay.cpp](experiments/fractional_delay.cpp)), measured at 48 kHz. "Moving": the delay
swings 1 ms each way five times a second under a steady sine; the figure is signal over error against the sine an
ideal moving delay gives.

| Interpolator | Reads per sample | Gain at 12 kHz, half-way between samples | Moving, 1 kHz | 5 kHz | 10 kHz |
|---|---|---|---|---|---|
| Nearest sample | 1 | not measured | 29 dB | 15 dB | 9 dB |
| Linear | 2 | -3.0 dB (-10.2 dB at 19.2 kHz) | 56 dB | 28 dB | 17 dB |
| Four-point Lagrange | 4 | -1.1 dB (-7.0 dB at 19.2 kHz) | 106 dB | 51 dB | 28 dB |
| Four-point Hermite | 4 | -1.1 dB | 92 dB | 48 dB | 27 dB |
| All-pass, coefficient (1 - f) / (1 + f) | 2, and one state | 0.0 dB | 61 dB | 42 dB | 25 dB |
| All-pass, coefficient 1 - f | 2, and one state | 0.0 dB | 36 dB | 23 dB | 19 dB |

Also measured: the all-pass with coefficient `1 - f` delays by a third of a sample where a half was asked; and the
output's pitch rises by 0.0313 at the steepest point of the swing, where the slope of the delay is 0.0314.

**Transferable principles.**

1. A moving read position is a pitch shifter: the pitch ratio is one minus the slope of the delay, whatever the
   interpolator. Interpolation decides how clean the shifted signal is, not whether it shifts.
2. Each step up the table buys about 14 to 22 dB at 5 kHz. Linear is one multiply and loses 3 dB at a quarter of
   the sample rate, varying with the fraction. How that sounds was not tested.
3. The all-pass keeps the level flat and beats linear in motion at this depth (half a semitone), with the right
   coefficient. With the simpler coefficient its delay is wrong and it is worse than linear at 1 kHz.
4. For the sweep tested here, the four-point polynomials left the least error. That does not make them the best
   read for every modulated delay: depth, rate, the cost of four reads and the sound wanted all bear on it, and
   only one sweep was measured. Nearest-sample was 14 dB worse than linear in motion; where a stepped or degraded
   sound is the aim, that is the effect and not a defect.
5. Inside a feedback loop a level loss that depends on the fraction is multiplied at every pass. This was an
   inference when the study was written; the follow-up below measures it for one loop.

**For the skill.** The table above as a decision table, the pitch rule in place of the false claim, and tested
interpolators. **Contemporary relevance, not demonstrated:** the reads and multiplies per sample are countable for
any platform; their cost on a given microcontroller was not measured.

## 4b. Follow-up: the same interpolators inside a feedback loop

**Asked for by the owner** after the second checkpoint. Study 4 measured each interpolator once through; here each
reads its own output again and again.

**Experiment** ([loop_interpolation.cpp](experiments/loop_interpolation.cpp)), measured. A comb loop,
`y[n] = x[n] + 0.999 y[n - D]`, at 48 kHz, in double precision, with nothing else in the loop. One impulse in. Two
loop lengths 19 cents apart: 36.5 samples, where the read falls half-way between samples, and 36.1. The gain alone
would make every partial decay at 11.4 and 11.6 dB a second. The predictions came from each interpolator's
frequency response; the figures are from the simulated loop. First figure at 36.5, second at 36.1.

| Read | Pitch error, cents | Fundamental (1.3 kHz) decays at, dB/s | Fifth partial (6.6 kHz) decays at, dB/s | Fifth partial against five times the fundamental, cents |
|---|---|---|---|---|
| Nearest sample | -23.6, +4.8 | 11.3, 11.6 | 11.3, 11.6 | 0.0, 0.0 |
| Linear | 0.00, +0.02 | 53.8, 27.3 | 1104, 394 | -0.03, +0.42 |
| Four-point Lagrange | 0.00, 0.00 | 11.7, 11.6 | 150, 58 | 0.00, +0.06 |
| Four-point Hermite | 0.00, +0.02 | 11.7, 11.6 | 150, 30 | 0.00, +0.42 |
| All-pass, coefficient (1 - f) / (1 + f) | -0.04, -0.01 | 11.4, 11.6 | 11.4, 11.5 | -1.10, -0.31 |

**What this loop showed.**

1. The linear read made the fundamental die 4.7 and 2.4 times faster than the loop gain asks, so two notes 19
   cents apart decayed at rates a factor of two apart. The decay was set by the fraction, not by the gain.
2. The four-point reads kept the fundamental within 2.1% of the designed decay and took the upper partials away: the
   fifth died 13 times faster than designed half-way between samples, and 5 times (Lagrange) or 2.6 times
   (Hermite) faster at 36.1.
3. The all-pass kept every measured partial within 0.3% of the designed decay and the pitch within 0.05 cent. Its
   price is delay that varies with frequency: the fifth partial sat 1.1 cents flat at worst.
4. The nearest sample kept the decay and lost the pitch: 23.6 cents flat at 36.5.

**How far it goes.** One loop gain, two lengths near 1.3 kHz, a fixed length, floating point, no other filter in
the loop. Not measured: a loop whose length changes while it sounds, where the all-pass carries state and Dattorro
reports transient distortion; fixed-point arithmetic; low notes, where every read loses less because the partials
sit lower against the sample rate; a loop that already holds a lowpass, where the read's loss may be small beside
it. Whether a faster or darker decay is a fault depends on the instrument: the finding is that with a polynomial
read it varies with the note, not that it must be avoided.

**For the skill.** In a tuned loop the choice of read sets the decay and the tuning, and the table says by how
much in this case. The guidance names the trade and the case it was measured in.

## What was not done

- The interpolators in a loop whose length moves, or in fixed point, were not studied.
- In integer loops (1b): no second-order section was driven into overflow, and no saturating instruction of a
  processor was exercised.

- No manufacturer manual of a processor family was read, only an application note.
- Schroeder, Moorer, Jot, Laakso, Lipshitz, Jackson and Smith (L2 to L7, L11) remain unread; nothing is cited to them.
- Pitch shifting as an effect (splicing two moving taps) was not studied.
- No listening test. Every criterion here is numerical.
- No embedded measurement of any kind.
