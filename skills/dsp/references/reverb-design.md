# Designing a Reverberator from a Budget

A reverberator is delay memory and arithmetic arranged to do two separate jobs: make the sound **decay** over the
time asked for, and make the decay **dense** enough to be heard as a room and not as echoes. This page starts from
what there is to spend. A tested network: [`../examples/fdn_reverb.hpp`](../examples/fdn_reverb.hpp).

## Contents

1. [The budget](#the-budget)
2. [Decay](#decay)
3. [Density](#density)
4. [Structures compared](#structures-compared)
5. [Choosing](#choosing)
6. [Tone, stereo and silence](#tone-stereo-and-silence)
7. [How to verify a reverberator](#how-to-verify-a-reverberator)
8. [How far this goes](#how-far-this-goes)

## The budget

| Resource | What it buys | How to count it |
|---|---|---|
| Delay memory, in words | Length of the loops: modes per hertz, and how long before the pattern repeats | Sum of all delay lengths. Dattorro (1997) reports about 22K words at about 30 kHz for his network, against 64K once thought necessary; a current effects chip offers 32K words, one second at 32.768 kHz |
| Operations per sample | Number of lines, matrix size, filters in the loop | Reads, writes, multiplies and adds. A coefficient that is a sum of shifted terms costs one add per term and no multiplier; a decay built that way costs either memory (a longer loop) or operations (more terms) |
| Word length | Noise floor of the tail | See [fixed-point.md](fixed-point.md): a recirculating store requantizes at every pass |

Write the three numbers down before choosing a structure. A structure that does not fit is not a candidate.

## Decay

For a delay of `D` samples to lose 60 dB in `T60` seconds its loop gain is

```
g = 10^(-3 D / (T60 * sampleRate))
```

Give every loop the gain for its own length and all of them decay together. This held within 3% in every structure
measured where each loop decays alone or through an orthogonal matrix. It did **not** hold where all-pass sections
sit inside the loop: they store energy for a time that depends on frequency, and the ring measured decayed 13% slow.
There the decay must be measured, then trimmed.

A lowpass in each loop makes high frequencies decay faster, as air and walls do. Its gain at low frequencies should
be one, so that `T60` still means what it says there.

## Density

Loop gains do not make a tail dense. In the measurement behind this page, four delays through an orthogonal matrix
took 2.3 s to become dense, longer than the 1.5 s decay: the tail had gone before it mixed. Four parallel combs never
did. Four all-pass sections *ahead of* the same matrix network brought that to 160 ms for 12% more memory.

So: put diffusion (short all-pass sections with unequal lengths) before the recirculating part, or use more and
shorter lines, or both. An all-pass section is all-pass for any coefficient, including one half, which needs no
multiplier; how well one half diffuses was not tested.

## Structures compared

Each given 8052 words at 32 kHz and asked for 1.5 s. Mixing time: when short windows of the response first look
Gaussian (the share of samples beyond one standard deviation reaches 0.9 of a Gaussian's).

| Structure | Decay over target | Mixing time | Desktop time per sample |
|---|---|---|---|
| Four parallel recirculating delays | 1.03 | never in 3 s | not timed |
| The same, then two all-pass sections | 0.98 | never in 3 s | 12 ns |
| Four delays through an orthogonal matrix | 0.99 | 2320 ms | 10 ns |
| Two all-pass-and-delay sections in a ring | 1.13 | never in 3 s | 3 ns |
| The matrix network behind four all-pass sections (942 more words) | 1.00 | 160 ms | not timed |

The timings are from one desktop computer and say only that these are small. They are not embedded figures.

## Choosing

| Situation | Start from | Why | What it costs |
|---|---|---|---|
| A general-purpose reverberator with a set decay time | Delays through an orthogonal matrix, diffusion ahead of it (the example) | Decay follows the formula; the matrix is a property that can be tested; density is bought separately | A matrix multiply per sample: for four lines with a Householder matrix, one sum and four subtractions |
| Very little arithmetic, memory to spare | A ring of all-pass-and-delay sections | Cheapest per sample of those measured | Decay off the formula: measure and trim. Sparse unless long |
| No multiplier at all | Loops with gains of `1 - 2^-k` and all-pass sections with coefficient one half | Only adds and shifts | Decay times in coarse steps (0.31, 0.78, 1.6, 3.4 s for k = 1 to 4 in the loop measured); halve toward zero or the tail never ends |
| A particular real room | Convolution with a measured response ([effects.md](effects.md)) | It is that room | Memory and arithmetic in proportion to the length of the response; no decay knob |
| A character: plate, spring, early digital | A published or studied network of that kind | The character is the structure | Outside what was measured here |

Four parallel combs with all-pass sections after them (the classic arrangement) reached the right decay and, at
this size and by this measure, never became dense. Whether more combs, other lengths or more all-pass sections
change that was not measured.

More lines (8, 16) are the usual way to make a matrix network denser and smoother. That was not measured here; the
same memory in more and shorter lines is a trade to test, not to assume.

## Tone, stereo and silence

- **Delay lengths that share no common factor** keep echoes from different lines off the same samples. This is
  the usual design convention and what the example does; its effect was not measured here.
- **Two outputs** are two different mixes of the lines. The example takes orthogonal mixes that each sum to zero, so
  what the lines share cancels; its outputs correlate near zero.
- **The tail must end.** In floating point a decaying loop passes through subnormal values (slow on many
  processors) unless they are flushed: the example sets small values to zero where they are written. In fixed
  point a tail can stick at a constant or cycle for ever: see rules 3 and 4 of [fixed-point.md](fixed-point.md).
- **Internal nodes can clip before the output does.** Dattorro reports it of all-pass lattices; it was not measured
  here. Scale the input, or give the stores headroom, and test with a full-scale input.
- **Changing a delay length while sound is in it** is a pitch shift ([fractional-delay.md](fractional-delay.md)).
  Slow modulation of line lengths is a standard way to blur modes; it also detunes, and it was not measured here.

## How to verify a reverberator

- **Decay**: feed an impulse, integrate the squared response backwards from the end, read the time between -5 and
  -35 dB and double it. Compare with the time asked for, at more than one sample rate.
- **The matrix**: with every loop gain at one and no filters, energy is conserved. Measured: kept to 2e-16 over 10 s.
  A matrix that loses or gains energy shows up here before it shows up as a wrong decay or an unstable tail.
- **Density**: mixing time as above, or count echoes per second early in the response. Compare candidates at the
  same memory.
- **Silence**: after the input stops, the output reaches exactly zero (or, in fixed point, a known floor), and no
  subnormal values appear on the way.
- **The extremes**: longest decay, full-scale input, for long enough to show growth. Finite and bounded.
- **Stereo**: correlation of the two outputs under noise.
- **Then listen.** None of the above says whether it sounds good.

## How far this goes

Three structures and two variants, one memory budget, one sample rate, one target decay, one measure of density.
Not varied: the number of lines, other lengths, modulation, word length. The ranking is of these candidates at this
size, not of reverberators; and how Gaussian a response looks is not a judgement of how it sounds. Source read for
this page: J. Dattorro, "Effect Design, Part 1: Reverberator and Other Filters", J. Audio Eng. Soc. 45(9), 1997
(sections 1.3 to 1.3.5), and the datasheet of one current effects chip (Spin Semiconductor FV-1) for the budget
figures. The papers usually cited for the structures themselves (Schroeder 1962; Moorer 1979; Jot and Chaigne 1991)
are named for further reading and were not read for this work.
