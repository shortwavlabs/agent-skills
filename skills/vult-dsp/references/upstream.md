# Upstream sources

Read at the revisions below in December 2026. Everything is MIT (Leonardo Laguna Ruiz) unless stated.

| Source | Revision | Use it for |
|---|---|---|
| [vult-dsp/vult](https://github.com/vult-dsp/vult) `master` | `cc56038` (0.4.15) | `examples/`, `runtime/`, the compiler in OCaml |
| Same, v1 | `4299a2e`, tag `v1-latest` | `examples/features/` is the only documentation of what is new |
| [Wiki](https://github.com/vult-dsp/vult/wiki) | December 2026 | Language reference and options of 0.4 |
| [modlfo/vult-examples](https://github.com/modlfo/vult-examples) | `aac3b8c` | Older versions of the same examples, with a small reverb and drum units |
| [RackPlayground](https://github.com/vult-dsp/RackPlayground), [teensy-vult-example](https://github.com/modlfo/teensy-vult-example), [vult-webaudio](https://github.com/modlfo/vult-webaudio) | `28784f9`, `dea7f93`, `2b766fa` | Host integration; no licence stated, so read only |
| [VultModules](https://github.com/modlfo/VultModules) | `3cc9a46` | A README and an artwork licence; the modules' source is not there |

224 files were indexed and compiled: 185 pass 0.4.15, 189 pass v1, and 20 pass only 0.4.15. The representatives below
were read closely; the rest only compiled.

| Subject | Files in `examples/` | Know before reusing |
|---|---|---|
| Oscillators | `osc/saw_eptr`, `saw_ptr1`, `saw_ptr2`, `saw_r`, `sawcore`, `tricore` | Polynomial transitions; tuned through tables made for 44.1 kHz |
| | `osc/blit`, `saw_blit` | Band-limited pulses with leaky integration; the number of harmonics comes from the same tables |
| | `osc/minblep` | Four overlapping blep players on an embedded WAV file, run four times per sample |
| | `osc/phd`, `sine`, `phase` | Phase distortion after the Wikipedia article, and a table sine |
| Filters | `filters/ladder` | Diode ladder, Heun or Euler, four sub-steps without interpolation or decimation; rate fixed |
| | `filters/svf` | Trapezoidal, with the saturator inside the module and `1/44100` in its table |
| Envelopes | `env/adsr`, `ad`, `ahr`, `swept` | Rates per sample, not seconds; level depends on the gate's height |
| LFO | `env/lfo` | Wraps at 2 with a step for 1: an octave below the pitch given |
| Delay | `effects/short_delay` | 22050 samples, interpolates the wrong way, uninitialized in 0.4.15 |
| | `effects/rescomb` | Resonator comb; 675 samples, so it is initialized |
| Shaping | `effects/saturate`, `saturate_soft`, `clipper`, `fold`, `bitcrush` | No oversampling |
| Notes | `midi/monocv`, `polycv`, `gates` | A note stack of 4 and four voices, with `get` and `set`: 0.4.15 only |
| Voices | `units/voice_4`, `units/kick`, `web/*` | How modules are put together; `web/` adapts them to the browser |

**Compiler, for questions the documentation does not answer** (0.4.15, `src/`): `parser/parser.ml` grammar;
`core/env.ml` builtins and contexts; `passes/pass1.ml` to `pass5.ml` rewriting, inlining and tables;
`generators/progToCode.ml` initialization (`isSmall` is the 1000-element limit); `generators/defaultReplacements.ml`
which function becomes which C call; `generators/templates/` the Pure Data and Teensy wrappers.
