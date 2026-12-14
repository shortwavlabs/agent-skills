# Four case studies

Each study asks one engineering question that the `dsp` skill does not answer today, reads what a primary source says,
predicts numbers, and runs an experiment written for this study. 45 predictions were committed before the programs
ran (`c5e33e4`) and 2 more after the first run and before the second (`d195305`); the results are in [experiment-results.tsv](experiment-results.tsv) and repeat with
`python3 evals/dsp/experiments.py --check`. Classes of evidence are those of [methodology.md](methodology.md).

No firmware was read for any of this. Every experiment is this study's own code, in [experiments/](experiments).
All timings are from one desktop computer (Apple silicon, macOS). **Nothing was measured on embedded hardware.**

47 predictions were made; 45 held. The two that did not are reported where they belong, and one measurement error
of the first run is described in study 2.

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
   the one choice that is wrong even when the answer fits.
2. A recursive average with a shift has a dead band of one step divided by the coefficient, on one side only. Keep
   the discarded bits, or widen the state by the shift.
3. Rounding is the more accurate quantizer and leaves limit cycles in recirculating structures. Truncation toward
   zero ends them and costs a few decibels of error. Choose by whether silence must be silent.
4. In direct form the quantity that places a low cutoff, `1 + a1 + a2`, shrinks with the square of the cutoff:
   two more coefficient bits for every halving (arithmetic, not swept here). Measured at two points only: 14
   fraction bits place 1 kHz and cannot place 20 Hz. For low cutoffs use more bits or another form.

**For the skill.** A fixed-point reference with these four rules, each with a runnable example and its number.
**Contemporary relevance, not demonstrated.** A current microcontroller with a floating-point unit meets these rules
in its converters and in any 16- or 32-bit integer path; that is reasoning, not a measurement.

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
   the sample rate, varying with the fraction, which is heard as a moving dullness.
3. The all-pass keeps the level flat and beats linear in motion at this depth (half a semitone), with the right
   coefficient. With the simpler coefficient its delay is wrong and it is worse than linear at 1 kHz.
4. For a delay that is swept, a four-point polynomial; nearest-sample is 14 dB worse than linear in motion.
   *Inferred, not tested:* for a fixed or slowly tuned delay inside a feedback loop, the all-pass, because a level
   loss that depends on the fraction is multiplied at every pass. No interpolator was run inside a loop here.

**For the skill.** The table above as a decision table, the pitch rule in place of the false claim, and tested
interpolators. **Contemporary relevance, not demonstrated:** the reads and multiplies per sample are countable for
any platform; their cost on a given microcontroller was not measured.

## What was not done

- No manufacturer manual of a processor family was read, only an application note.
- Schroeder, Moorer, Jot, Laakso, Lipshitz, Jackson and Smith (L2 to L7, L11) remain unread; nothing is cited to them.
- Pitch shifting as an effect (splicing two moving taps) was not studied.
- No listening test. Every criterion here is numerical.
- No embedded measurement of any kind.
