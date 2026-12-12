# DSP patterns in Vult

Each pattern is a file that compiles, not a sketch. "Error" is the largest difference from the same algorithm in double
precision over 8192 samples at 44.1, 48 and 96 kHz, the same for both compilers. All pass the checks listed under
"Verify" in the skill.

| File | What it does | Error | Measured |
|---|---|---|---|
| [gain.vult](../examples/gain.vult) | Gain with a 10 ms ramp | 3e-6 | Time constant within 0.002% |
| [width.vult](../examples/width.vult) | Mid/side width | 1e-7 | 1 returns the input |
| [onepole.vult](../examples/onepole.vult) | One-pole lowpass | 9e-8 | -3.01 dB at 500 Hz |
| [biquad.vult](../examples/biquad.vult) | Second-order lowpass | 2e-5 | -3.01 dB at 1 kHz |
| [svf.vult](../examples/svf.vult) | Lowpass with the cutoff modulated per sample | 4e-7 | 6.02 dB at the cutoff with q 2 |
| [saw.vult](../examples/saw.vult) | PolyBLEP sawtooth | 2e-3 | 0.0003 cents; aliases -45 dB at 2.6 kHz |
| [adsr.vult](../examples/adsr.vult) | Envelope in seconds | 3e-6 | Peak on the sample; -60.0 dB after the release |
| [lfo.vult](../examples/lfo.vult) | Triangle with sync | 1e-5 | Rate within 4e-6 |
| [noise.vult](../examples/noise.vult) | White noise, one generator per instance | 6e-8 | RMS 0.577, no correlation between neighbours |
| [echo.vult](../examples/echo.vult) | Stereo feedback delay, ping-pong | 1e-7 | Repeats on the exact sample |
| [vibrato.vult](../examples/vibrato.vult) | Moving fractional delay | 1e-3 | Half a sample gives two equal taps |
| [drive.vult](../examples/drive.vult) | tanh at twice the rate | 4e-7 | Aliases -52 dB at 5 kHz, drive 4; without filters -26 |
| [string.vult](../examples/string.vult) | Plucked string | 2e-5 | Within 0.01 cents from 110 to 1000 Hz |
| [reverb.vult](../examples/reverb.vult) | Four-line feedback delay network | 2e-7 | Decay within 1% |
| [fixed_voice.vult](../examples/fixed_voice.vult) | Saw and lowpass in Q16.16 | none | See [fixed point](fixed-point.md) |

## Decisions behind them

**Where coefficients are computed.** In the setters and in `prepare`, through one `update()`. The common alternative,
`if (change(x))` inside `process`, costs a comparison per sample, misses a first value of 0, and with
`change(a) || change(b)` leaves `b` unrecorded whenever `a` moved, so the work is done again on the next sample. Use it
only for inputs that arrive with the audio:

```vult
fun tuned(x : real, octaves : real) : real {
  mem seen : real;
  mem ready : bool;
  mem g : real;
  if (not(ready) || seen <> octaves) {            // the flag makes the first value count, 0 included
    g = exp(0.6931471805599453 * octaves);
    seen = octaves;
    ready = true;
  }
  return g * x;
}
and clear() { ready = false; }
```

**Filters.** `biquad` in transposed direct form II for coefficients that rest. `svf` in trapezoidal form where the cutoff
moves at audio rate: it stays stable and its states keep their meaning. Both tune exactly at the cutoff because of the
`tan` or the cookbook formula. In single precision `1 - cos(w)` loses its digits at low cutoffs; `2 sin(w/2)^2` does not.

**Oscillators.** The phase is an `int`. A single-precision phase adds a rounded step with the same error each time: at
440 Hz it was 0.035 away from the exact one after 8192 samples. The two-sample polyBLEP leaves its strongest
alias below 10 kHz at -45 dB for a 2.6 kHz note at 44.1 kHz. Lower notes and higher rates do better; if that is not
enough, oversample or use a table per octave.

**Delays.** Size the buffer for the highest rate, clip the time before it becomes an index, write before or after
reading but know which: in `echo` the shortest delay is one sample. For a moving delay read two neighbours; the second
is the **older** one, `w - i - 1`. Upstream's `short_delay.vult` takes the newer: asked for 100.25 samples it gives
100.75.

**Feedback and decay.** Derive the gain from a time: `exp(-6.9078 * samples / (t60 * rate))` per loop. A fixed 0.5 means
another decay at each delay time and rate.

**Nonlinearities.** Every harmonic above half the rate folds back. `drive` interpolates, shapes and decimates, and costs
15 samples of latency and two filters. Running a filter twice per sample with the same input, as many upstream examples
do, is sub-stepping: it makes an explicit solver more stable and removes no alias.

**Voices.** One context per voice in the host, and one setter call per voice. Inside Vult, name them:

```vult
fun tone(f : real) : real {
  mem p : real;
  p = (p + f) % 1.0;
  return 2.0 * p - 1.0;
}

fun chord(root : real) : real {
  return (low:tone(root) + third:tone(1.25 * root) + fifth:tone(1.5 * root)) / 3.0;
}
```

**Gates.** Compare with a threshold, remember the last value, and act on the rise:

```vult
fun rise(gate : real) : bool {
  mem before : bool;
  val now = gate > 0.5;
  val fired = now && not(before);
  before = now;
  return fired;
}
```

**DC blocker.** The pole depends on the rate; `0.995` from many examples is 38 Hz at 48 kHz and 76 Hz at 96 kHz:

```vult
fun dcblock(x : real) : real {
  mem x1 : real;
  mem y1 : real;
  mem pole : real;
  y1 = x - x1 + pole * y1;
  x1 = x;
  return y1;
}
and prepare(rate : real) { pole = exp(-2.0 * pi() * 10.0 / rate); }
and clear() { x1 = 0.0; y1 = 0.0; }
and start() @[init] { prepare(48000.0); }
```

## Conventions of the upstream examples

Not part of the language: pitch as `cv`, where 0.0 is MIDI note 24 (32.70 Hz) and 0.1 is an octave; audio from -1 to 1;
gates and envelopes from 0 to 1. Their pitch helpers are tables for 44.1 kHz.

## Not here

Sequencers, sample playback from `@[wave]`, spectral processing and chaotic oscillators were not written or tested.
