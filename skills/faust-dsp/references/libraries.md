# Faust libraries

The copy that comes with Faust 2.95.5 ([faustlibraries](https://github.com/grame-cncm/faustlibraries) at `d02cd24`).
Between releases arguments and licences change: pin, and read the source you compile with.

- [Look it up](#look-it-up)
- [Prefixes](#prefixes)
- [What the important functions do](#what-the-important-functions-do)
- [Fixed to one sample rate](#fixed-to-one-sample-rate)
- [Licences](#licences)

## Look it up

Every public function has a comment with its usage, units and an example, beside the code:

```bash
L=$(faust -dspdir)
grep -n -A 30 '`(fi.)lowpass`' "$L/filters.lib"          # one function, exactly
grep -hoE '`\([a-z]+\.\)[A-Za-z0-9_]+`' "$L"/*.lib       # all names; pipe into grep for a word
```

The names and signatures in your memory are often those of another version or of no version. When a name is not found
there, it does not exist. The same text is at [faustlibraries.grame.fr](https://faustlibraries.grame.fr/), for the newest
version. In the usage line the last argument is usually the signal: `_ : lowpass(N, fc) : _` is called `lowpass(4, 1000, x)`
or `x : lowpass(4, 1000)`.

## Prefixes

| | | | |
|---|---|---|---|
| `aa` | antialiased nonlinearities | `an` | analyzers, followers |
| `ba` | basics: conversions, counters, selection | `co` | compressors, limiters |
| `de` | delays | `dm` | demonstrations with interface |
| `dx` | DX7 | `ef` | misceffects |
| `en` | envelopes | `fa` | fast approximations |
| `fd` | finite differences | `fi` | filters |
| `ho` | ambisonics | `hy` | hysteresis |
| `it` | interpolators | `la` | linear algebra |
| `ma` | maths, `ma.SR` | `mi` | mass-interaction physical models |
| `mo` | motion sensors | `no` | noises |
| `os` | oscillators | `pf` | phasers and flangers |
| `pm` | physical models | `qu` | quantizers to scales |
| `re` | reverbs | `rm` | reductions over blocks |
| `ro` | routing | `si` | signals, smoothing |
| `so` | soundfiles | `sp` | spatialization |
| `sy` | synthesizers | `ve` | virtual analog filters |
| `wa` | webaudio filters | `wd` | wave digital filters |

## What the important functions do

Measured with 2.95.5, single precision, at 48 and 96 kHz unless stated. Times are seconds, levels dB, frequencies Hz.

**Filters**

| Function | Measured |
|---|---|
| `fi.lowpass(N, fc)`, `fi.highpass(N, fc)` | Butterworth: -3.01 dB at fc. N is a constant |
| `fi.svf.lp(fc, q)`, `.hp .bp .notch .peak .ap .bell .ls .hs` | For moving cutoffs; gain at fc = q |
| `fi.resonlp(fc, q, gain)` | The same response with a gain |
| `fi.peak_eq(level, fc, bandwidth)`, `fi.peak_eq_cq(level, fc, q)` | Bandwidth in Hz, or q |
| `fi.dcblocker` | Corner at 35 Hz: -6 dB at 20 Hz. `fi.dcblockerat(20)` for another |
| `ve.moogLadder(n, q)`, `ve.diodeLadder`, `ve.korg35LPF`, `ve.oberheimLPF` | **n is not a ratio to half the rate**: the cutoff is `20*1000^n` Hz, so n = `log10(fc/20)/3`. They differ at the cutoff: -12, -, -6, -3 dB at q 0.707 |
| `ve.moogLadder` | Bass falls with resonance: -4.6 dB at q 5, -12 dB at q 20 |
| `ve.diodeLadder` | Has a saturator inside and a small-signal gain of +43 dB at low frequencies: set the level into it |
| `ve.korg35LPF` | q above 10 is unstable: NaN at 20 |
| `ve.moog_vcf_2bn(res, fr)` | res first, from 0 to 1. With fr 1000 the -3 dB point is 441 Hz at res 0 and 623 at 0.5 |

**Oscillators and noise**, a 2640 Hz note at 48 kHz

| Function | Strongest alias below 10 kHz | Relative cost |
|---|---|---|
| `os.lf_saw` | -23 dB | 1 |
| `os.sawtooth`, the same as `os.saw2` | -37 dB | 1.2 |
| `os.polyblep_saw` | -51 dB | 1.5 |
| `os.saw3`, `os.saw4` | -51, -65 dB | 3, 7 |
| `os.square`, `os.polyblep_square` | -38, -51 dB | 1.4, 2 |

`os.osc` reads a table of 65536 values shared by all instances, 256 KB; `os.oscsin` computes a rotation and needs none.
`no.noise` is uniform, RMS 0.577, and the same signal wherever it appears; `no.multinoise(n)` gives n different ones.

**Envelopes and dynamics**

| Function | Measured |
|---|---|
| `en.adsr(a, d, s, r, gate)`, `en.ar`, `en.asr` | **Linear** segments with exactly these times; peak 1 at a. `en.adsre` and the others with an e are exponential: times to -60 dB |
| `co.compressor_mono(ratio, threshold, attack, release)` | Ratio 4 from -20: a 0 dB sine leaves at -14.4 dB, not -15, because the detector ripples |
| `co.limiter_1176_R4_mono` | Ratio 4 above -6 dB, no look-ahead. Not a limiter for protection |
| `an.amp_follower(release)`, `an.rms_envelope_tau(t)` | 0.999 and 0.707 for a sine of 1 |
| `ba.slidingMean(n)` | A running sum, whose rounding errors stay: after 20 s of bursts, 2e-3 away from double precision. Sum whole numbers where that matters, as a limiter does. `ba.slidingMeanp` has no such error but uses GPL code |
| `si.smoo` | 63% after 1087 samples at 48 kHz, 2175 at 96 kHz. `si.smooth(ba.tau2pole(t))` for another time |

**Delays**, at half a sample

| Function | Loss at 5, 10, 15 kHz (48 kHz) |
|---|---|
| `de.fdelay(max, d)` linear | 0.5, 2.0, 5.1 dB |
| `de.fdelaylti(3, max, d)` Lagrange | 0.0, 0.5, 2.5 dB |
| `de.fdelay4(max, d)` | 0.0, 0.2, 1.3 dB |
| `de.fdelay1a(max, d)` allpass | none, but its state rings when d moves |

`de.delay(max, d)` takes whole samples; `de.sdelay(max, fade, d)` crossfades to a new length. `max` must cover the highest
rate you support, and memory is the next power of two. `pm.ks` and `sy.combString` are in tune within 0.01 cents from 110
to 1000 Hz. `ef.transpose(1000, 100, 12)` was 16 cents flat on a 440 Hz sine.

## Fixed to one sample rate

Some blocks hold delays in samples and change with the rate. Decay measured from -5 to -25 dB, scaled to 60 dB:

| Function | 44.1 | 48 | 96 kHz |
|---|---|---|---|
| `re.stereo_freeverb(0.84, 0.5, 0.2, 23)` | 1.01 | 1.01 | 1.01 s: follows the rate |
| `re.zita_rev1_stereo(60, 200, 6000, 3, 2, 48000)` | 1.60 | 1.57 | **0.99 s: its last argument is below the rate** |
| The same with 96000 | 1.60 | 1.57 | 1.31 s |
| `re.dattorro_rev_default` | 1.21 | 1.11 | **0.56 s** |
| `re.jpverb(2, ...)` | 3.8 | 3.5 | **1.8 s** |

Test any library reverb, phaser or physical model at two rates before promising that presets sound the same.

## Licences

There is no licence of "the Faust libraries": each function can declare its own, and otherwise the header above it in
the file speaks for it. The 1270 documented functions of 2.95.5:

| Licence, as declared | Functions | What it means here |
|---|---|---|
| STK-4.3 (MIT-style), MIT, ISC, BSD-3-Clause, Unlicense | 693 | The notices must go with the product |
| LGPL 2.1 or later **with the Faust exception** | 479 | The exception's own words let you choose the licence of the compiled result |
| No statement found | 47: in `motion`, `mi`, `aanl`, and one in `filters` | Unknown. Ask upstream, or use another function |
| **GPL-3.0-only**, GPL-2.0-or-later | 35 | Not for a closed-source product |
| **AGPL-3.0-only** | `ba.processArray`, `ba.tabulateNd` | Not for a closed-source product |
| LGPL without a word about the exception | 10: `hy.ja_*`, `it.frdtable`, `it.frwtable`, three demonstrations | Take advice |
| Apache-2.0 | 4, in `dx` | The notices must go with the product |

The GPL ones are easy to pick by accident: in `co` everything named `peak_*`, `RMS_*`, `*_N_chan` (compressors and
expanders) and `limiter_lad_*`; in `ba` `parallelOp`, `parallelMax`, `parallelMin`, `parallelMean`, `parallelRMS`; in
`re` `vital_rev`, `kb_rom_rev1`; and some demonstrations.

**At least fifteen more say STK-4.3 or MIT and use a GPL function inside:** `ba.slidingReduce`, `slidingMax`, `slidingMin`,
`slidingSump`, `slidingMeanp`, `slidingRMSp` (but not `slidingSum`, `slidingMean`, `slidingRMS`), `si.softmax`, and the
vocal tract in `pt`. A look-ahead limiter is where this happens first. A moving minimum over a power of two needs no
library:

```faust
least(1) = _;
least(n) = least(n/2) <: min(_, @(n/2));   // over n samples, n a power of two
process = least(128);
```

Its history starts at 0, like every delay. For a limiter, take the largest gain **reduction** (0 means none) instead of
the smallest gain: otherwise the output fades in after every start, for as long as the release lasts.

These fifteen are what showed up when upstream's own test of each function was compiled. Other arguments can reach other
functions, so it is not a complete list of such cases.

**Let the build check, and a person decide.** [faust.cmake](../examples/cmake/faust.cmake) asks Faust which files it read
(`-flist`), and reads in the generated metadata what they declare for the functions in use, also for those that another
function uses:

| Found | While developing | With `-DRELEASE_CHECK=ON` |
|---|---|---|
| GPL, AGPL, non-commercial | Stops | Stops; no review lifts it |
| A licence that is unclear, or whose text is not in `licences/`, such as LGPL without the exception | Reports | Stops until reviewed |
| A library file that declares none for the file as a whole. What its functions leave out is invisible | Reports | Stops until reviewed |
| A licence whose text is in `licences/` | Accepts | Accepts |

- Code from the network stops both: Faust fetches `import("http://...")`, also `library` and `component`, while it
  compiles, and nothing pins what comes. Keep a copy in the project instead, with its version and licence.
- It writes a report (`*.licences.txt`, with the digest of every file used) and the notices for the product
  (`*.notices.txt`). Ship the notices with what you build. The header says which of the two checks it passed.
- A review is a line in `licences/REVIEWED`: which file, who, when and why. It holds for that version of the library and
  those sources, and ends when either changes.
- `stdfaust`, `basics`, `signals`, `routes`, `filters`, `noises`, `oscillators` and `platform` declare no licence for the
  file, so almost every program needs a review once. All but `filters` have the LGPL text with the Faust exception in a
  comment at the top. `filters` says there that each function has its own licence.
- The example comes without reviews: a release check of it stops at five files. That decision is not the skill's, and no
  agent's: prepare the question with its evidence, and leave the line to the person who decides.

**This is not a clearance.** It repeats what upstream declares, right or wrong, for the code this program generates. That
a program compiles says nothing about the right to distribute it, and neither does a check that found nothing. Before
selling something, have somebody entitled to it decide.
