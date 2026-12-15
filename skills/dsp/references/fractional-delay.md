# Fractional Delay: Which Read, and Why

A delay line holds samples; most delays wanted fall between them. How the gap is filled sets the level, the tuning and
the cleanness of what comes out, and inside a feedback loop it sets the decay. Tested code for every read named here:
[`../examples/fractional_delay.hpp`](../examples/fractional_delay.hpp).

## Contents

1. [Two facts first](#two-facts-first)
2. [The reads](#the-reads)
3. [Choosing](#choosing)
4. [Inside a feedback loop](#inside-a-feedback-loop)
5. [How to verify a delay](#how-to-verify-a-delay)
6. [How far this goes](#how-far-this-goes)

## Two facts first

- **A moving read position is a pitch shifter.** The pitch ratio is one minus the slope of the delay (in samples per
  sample), whatever the interpolator: measured 0.0313 against a slope of 0.0314. Interpolation decides how clean the
  shifted signal is, not whether it shifts. To change a delay time without a pitch sweep, crossfade between two fixed
  reads.
- **Each polynomial read below is a lowpass whose cutoff depends on the fraction.** At a whole delay it passes
  everything; half-way between samples it loses the most. A level that moves with the fraction is amplitude
  modulation when the delay moves, and a different decay for every note when the delay is in a loop.

## The reads

Measured at 48 kHz. "Moving": the delay swings 1 ms each way five times a second under a steady sine (about half a
semitone); the figure is signal over error against what an ideal moving delay gives.

| Read | Memory reads per sample | Level at 12 kHz, half-way between samples | Moving, 1 kHz | 5 kHz | 10 kHz |
|---|---|---|---|---|---|
| Nearest sample | 1 | not measured | 29 dB | 15 dB | 9 dB |
| Linear | 2 | -3.0 dB (-10.2 dB at 19.2 kHz) | 56 dB | 28 dB | 17 dB |
| Four-point Lagrange | 4 | -1.1 dB (-7.0 dB at 19.2 kHz) | 106 dB | 51 dB | 28 dB |
| Four-point cubic (Hermite, as in the example) | 4 | -1.1 dB | 92 dB | 48 dB | 27 dB |
| All-pass, coefficient `(1 - f) / (1 + f)` | 2, and one state | 0.0 dB | 61 dB | 42 dB | 25 dB |
| All-pass, coefficient `1 - f` | 2, and one state | 0.0 dB | 36 dB | 23 dB | 19 dB |

The all-pass with the simpler coefficient `1 - f` delays by a third of a sample where a half was asked. Use the
other one.

## Choosing

| The delay is... | Start with | Because | Watch for |
|---|---|---|---|
| Fixed, or changed rarely, outside any loop | Linear, or a whole number of samples if the exact time does not matter | The loss is small and constant | 3 dB down at a quarter of the sample rate at the worst fraction |
| Modulated: chorus, flanger, vibrato | Linear for a first version; a four-point read when the modulation is audible as roughness or as level wobble | Each step up the table bought 14 to 22 dB at 5 kHz in the sweep measured | Four reads and more arithmetic per voice; deep or fast sweeps of bright material show the remaining error |
| In a tuned feedback loop: a string, a comb, a flanger near self-oscillation | The all-pass for the fraction, a plain delay for the rest | It kept level, decay and tuning where the polynomial reads did not (next section) | It carries state: a jump of the delay is a transient, so it suits delays that stay put or glide slowly. Its delay varies a little with frequency |
| Meant to sound stepped, coarse or degraded | Nearest sample | That is the effect, not a defect | 14 dB worse than linear in motion, and a pitch error in a loop |
| Swept far or fast, or required to be clean to the top of the band | Something beyond this table: a longer windowed-sinc read, or oversampling the delay line | The four-point reads measured are 7 dB down at 19.2 kHz at the worst fraction | Cost, and latency of a symmetric read. Neither alternative was measured here |

No row is "the best interpolator". The four-point reads left the least error in the one sweep measured; that does not
make them right for a delay that never moves, or for one that must keep its level in a loop.

## Inside a feedback loop

One loop was measured: `y[n] = x[n] + 0.999 y[n - D]`, at 48 kHz, nothing else in it, at two lengths 19 cents apart
(36.5 samples, where the read falls half-way, and 36.1). The gain alone asks every partial to decay at about 11.5 dB
a second.

| Read | Pitch error, cents | Fundamental (1.3 kHz) decays at, dB/s | Fifth partial (6.6 kHz) decays at, dB/s |
|---|---|---|---|
| Nearest sample | -23.6, +4.8 | 11.3, 11.6 | 11.3, 11.6 |
| Linear | 0.00, +0.02 | 53.8, 27.3 | 1104, 394 |
| Four-point Lagrange | 0.00, 0.00 | 11.7, 11.6 | 150, 58 |
| Four-point cubic (Hermite) | 0.00, +0.02 | 11.7, 11.6 | 150, 30 |
| All-pass, `(1 - f) / (1 + f)` | -0.04, -0.01 | 11.4, 11.6 | 11.4, 11.5 |

- With the linear read the fundamental died 4.7 and 2.4 times faster than the loop gain asks: two notes 19 cents
  apart decayed at rates a factor of two apart. The decay was set by the fraction, not by the gain.
- The four-point reads kept the fundamental and took the upper partials away, by an amount that again depends on
  the note.
- The all-pass kept every measured partial within 0.3% of the designed decay and the pitch within 0.05 cent. Its
  price: the fifth partial sat 1.1 cents flat at worst.
- The nearest sample kept the decay and lost the pitch.

Whether a faster or darker decay is a fault depends on the instrument. The finding is that with a polynomial read it
varies with the note; if that is not wanted, the read is the place to look before the loop gain. A loop that already
holds a lowpass may hide the read's loss beside its own: measure.

## How to verify a delay

- **A whole delay is exact**: read at `d = 7` and compare with the input seven samples back, bit for bit.
- **A fractional delay of a slow sine** against the sine computed at the delayed time: the error should match the
  read's order (for 1 kHz at 48 kHz: about 0.002 linear, ten times less for four points).
- **Level at a quarter of the sample rate, half-way between samples**: -3.0 dB linear, -1.1 dB four-point, 0 dB
  all-pass. A different figure means a different interpolator than intended.
- **Delay of the all-pass at a low frequency**, from the phase: it must be the fraction asked for.
- **Pitch under a ramp of the delay**: count cycles; the ratio is one minus the slope.
- **In a loop: measure the decay of the fundamental and of a high partial at two nearby lengths.** Equal rates at
  both lengths, or a difference that is understood.
- **Delays outside the range, and not-a-number**: clamp, and run under an address sanitizer. A modulated delay is a
  computed index into a buffer.

## How far this goes

One sweep depth and rate for the moving figures; one loop gain and two lengths near 1.3 kHz for the loop; floating
point; no listening. Not measured: a loop whose length changes while it sounds (where the all-pass's state matters
and Dattorro reports transient distortion beyond about a semitone of modulation), fixed-point reads, low notes (where
every read loses less), and longer reads. The methods for linear and all-pass interpolation are described in J.
Dattorro, "Effect Design, Part 2: Delay-Line Modulation and Chorus", J. Audio Eng. Soc. 45(10), 1997, which was read
for this work; the standard survey, Laakso, Välimäki, Karjalainen and Laine, "Splitting the Unit Delay", IEEE Signal
Processing Magazine, 1996, is named for further reading and was not read.
