# DSP patterns in Faust

Each pattern is a file that compiles, not a sketch. "Error" is the largest difference from the same algorithm in double
precision over 8192 samples at 44.1, 48 and 96 kHz. All pass the checks listed under "Verify" in the skill, in scalar,
vector (`-vec -vs 32`) and double-precision code.

| File | What it does | Error | Measured |
|---|---|---|---|
| [gain.dsp](../examples/gain.dsp) | Gain with a 10 ms ramp | 3e-6 | Time constant within 0.002% |
| [width.dsp](../examples/width.dsp) | Mid/side width | 1e-7 | 1 returns the input |
| [onepole.dsp](../examples/onepole.dsp) | One-pole lowpass | 3e-7 | -3.01 dB at 500 Hz |
| [biquad.dsp](../examples/biquad.dsp) | Second-order lowpass, from the library | 3e-7 | -3.01 dB at 1 kHz |
| [svf.dsp](../examples/svf.dsp) | Lowpass with the cutoff modulated per sample | 2e-7 | 6.02 dB at the cutoff with q 2 |
| [saw.dsp](../examples/saw.dsp) | PolyBLEP sawtooth | 2e-3 | 0.0002 cents; aliases -45 dB at 2.6 kHz |
| [adsr.dsp](../examples/adsr.dsp) | Envelope in seconds, exponential | 3e-6 | Peak on the sample; -60.0 dB after the release |
| [lfo.dsp](../examples/lfo.dsp) | Triangle with sync | 1e-5 | Rate within 4e-6 |
| [noise.dsp](../examples/noise.dsp) | White noise with a seed | 6e-8 | RMS 0.577, no correlation between neighbours |
| [echo.dsp](../examples/echo.dsp) | Stereo feedback delay, ping-pong | 1e-7 | Repeats on the exact sample |
| [vibrato.dsp](../examples/vibrato.dsp) | Moving fractional delay | 1e-3 | Half a sample gives two equal taps |
| [drive.dsp](../examples/drive.dsp) | tanh at twice the rate | 2e-7 | Aliases -52 dB at 5 kHz, drive 4; without filters -26 |
| [string.dsp](../examples/string.dsp) | Plucked string | 2e-5 | Within 0.01 cents from 110 to 1000 Hz |
| [reverb.dsp](../examples/reverb.dsp) | Four-line feedback delay network | 2e-7 | Decay within 1% |

## Decisions behind them

**Filters.** Take them from `filters.lib`: in 2.95.5 its lowpass, shelf and peak sections hold at low frequencies in
single precision. `fi.lowpass(4, 20)` at 96 kHz differs from double by 1.5e-6 of its peak. `fi.svf` for a cutoff that moves
at audio rate.

**Oscillators.** For a sawtooth prefer `os.polyblep_saw` to `os.sawtooth`: the same cost, and aliases below 10 kHz at
-51 dB instead of -37 dB for a 2640 Hz note at 48 kHz. `os.saw4` reaches -65 dB for about five times the cost, and
needs care when the frequency jumps. `os.lf_saw` is for control signals.

**Delays.** Work out where the sample of `~` goes, then test with an impulse. A linear interpolator (`de.fdelay`) loses
2 dB at 10 kHz at half a sample; inside a feedback loop that is a filter. `de.fdelay4` loses 0.2 dB, an allpass
(`de.fdelay1a`) nothing, but that one must not be modulated fast.

**Nonlinearities.** `ma.tanh` by itself folds every harmonic above half the rate back. Two ways out: the polyphase
oversampling of `drive.dsp`, which costs 15 samples of latency, or the antiderivative versions of `aanl.lib`
(`aa.tanh1`), which cost half a sample and 5 dB at 15 kHz, and gained 6 dB in aliasing where the first gained 26.
They are different tests; measure yours.

**Feedback networks.** Make the loop matrix orthogonal (`ro.hadamard(4)` scaled by 1/2), set each line's gain from the
decay time and its length, and the decay is right at every rate.

**Stereo noise and voices.** Every `no.noise` in a program is the same signal. Use `no.multinoise(n)`, or a seed per
instance.

## Smaller idioms

Tremolo whose gain never changes sign:

```faust
import("stdfaust.lib");
rate = hslider("rate [unit:Hz]", 5, 0.1, 20, 0.01);
depth = hslider("depth", 0.5, 0, 1, 0.01);
process = *(1 - depth*(1 - os.osc(rate))/2);
```

A peak equalizer: level in dB, centre in Hz, **bandwidth in Hz**. `fi.peak_eq_cq` takes Q instead.

```faust
import("stdfaust.lib");
process = fi.peak_eq_cq(hslider("level [unit:dB]", 6, -24, 24, 0.1), hslider("fc [unit:Hz]", 1000, 20, 18000, 1), 2);
```

A compressor: ratio, threshold in dB, attack and release in seconds.

```faust
import("stdfaust.lib");
process = co.compressor_stereo(4, -20, 0.005, 0.1);
```

A gate that opens an envelope; times in seconds, the slider in milliseconds:

```faust
import("stdfaust.lib");
attack = hslider("attack [unit:ms]", 10, 1, 1000, 1)/1000;
process = os.polyblep_saw(220)*en.adsr(attack, 0.1, 0.7, 0.3, button("gate"));
```

A meter that does not change the signal:

```faust
import("stdfaust.lib");
meter(x) = attach(x, an.amp_follower(0.1, x) : max(0.00001) : ba.linear2db : hbargraph("level [unit:dB]", -100, 6));
process = meter, meter;
```

Frequency modulation, and a chorus voice bounded by its own depth:

```faust
import("stdfaust.lib");
fm(f, ratio, index) = os.oscp(f, index*os.osc(ratio*f));
chorus(x) = (x + de.fdelay(4096, d, x))/2 with { d = ma.SR*(0.015 + 0.004*os.osc(0.6)); };
process = fm(220, 2, 1.5) : chorus;
```

## Not here

Sample playback, spectral processing, ambisonics and chaotic oscillators were not written or tested. Circuit models have
their own method; see the neighbour skills named in the entry file.
