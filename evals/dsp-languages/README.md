# Vult and Faust: audit, qualification and shared tests

Evidence behind the `vult-dsp` and `faust-dsp` skills: what their earlier text claimed, which upstream revisions were
read and run, and a suite that compiles the same small DSP kernels from native C++, Vult and Faust and measures them
against the same criteria. The skills do not need this folder; it needs them, because their `examples/` are its
fixtures.

| File | What it is |
|---|---|
| [baseline-ledger.tsv](baseline-ledger.tsv) | Every substantive claim of both skills at `0d7cc59`: class, severity, evidence, correction |
| [pins.toml](pins.toml) | Compilers and sources by commit, digest and licence |
| [report.md](report.md) | Gate by gate: what was done, run, found, and not evaluated |
| [criteria.toml](criteria.toml) | Tolerances, contracts and deliberate defects, frozen before the first run; changes are amendments |
| [results/](results) | What the last qualification run measured, and timings |
| [vult-sources.tsv](vult-sources.tsv) | Every upstream Vult file outside the compiler's tests: subject, size, which compiler takes it |
| [faust-libraries.tsv](faust-libraries.tsv) | Every documented function of the Faust libraries: usage, licence, and what upstream's own test of it does when run |
| [agents/](agents) | Four tasks that fresh agent sessions did with the old and the new text, what they scored ([results.tsv](agents/results.tsv)), and [score.py](agents/score.py), which also tests itself |
| [inventory.py](inventory.py) | Regenerates the indexes of upstream sources after a change of pin |
| [run.py](run.py) | The suite: builds, checks, deliberate defects, timings |
| [native.hpp](native.hpp) | The 17 reference kernels in double precision: the definition the examples follow |
| [circuits/](circuits) | Three netlists, what ngspice gives for them ([golden.tsv](circuits/golden.tsv)), and [golden.py](circuits/golden.py), which makes and re-checks it |
| [kernel.hpp](kernel.hpp), [driver.cpp](driver.cpp), [faust_adapter.cpp](faust_adapter.cpp) | The interface, the program every build is run through, and the Faust side of it; the Vult side is generated |

## Running it

Python 3.11 or later and a C++17 compiler; nothing else for the reference and its deliberate defects:

```bash
python3 evals/dsp-languages/run.py
```

With the compilers of [pins.toml](pins.toml), any of them may be missing and is then reported as not evaluated:

```bash
FAUST=/path/to/faust VULTC=/path/to/vultc VULT1=/path/to/vult VULT_RUNTIME=/path/to/vult-source/runtime \
  python3 evals/dsp-languages/run.py --bench --out results.tsv
```

| Kernel | Covers |
|---|---|
| `gain`, `width` | Parameter ramp, stereo routing |
| `onepole`, `biquad`, `svf` | Coefficients, sample rate, audio-rate modulation |
| `saw`, `lfo`, `noise`, `adsr` | Phase accumulation, band limiting, integer state, gates and times |
| `echo`, `vibrato` | Long buffers, loop length, feedback between channels, fractional delay |
| `drive` | Nonlinearity with real 2x oversampling |
| `string`, `reverb` | Tuned and dense feedback |
| `rc`, `sallenkey`, `clipper` | Circuits: moving components, two coupled states, a nonlinear equation; in Faust also as wave digital filters |

Each runs at 44.1, 48 and 96 kHz in blocks of 32, 64, 128, 256 and changing lengths; after a reset, after a change of
rate, beside a second instance, from memory filled with a nonzero pattern, at the extremes of its parameters, and
under the address and undefined-behaviour sanitizers. The results must be the same bits wherever that is the claim.

`run.py` also edits single lines of the examples and checks that the suite notices, builds each skill's CMake project with
and without the thread sanitizer, breaks one of its sources and expects the build to fail, and compiles every code block
marked `vult` or `faust` in the skills' documentation.

The circuits are compared twice: with the reference kernel at the same rate, which tests the implementation, and with
`golden.tsv`, which tests the model and its discretization. The reference kernel at 3 MHz must agree with ngspice within 0.1
mV. `golden.py` needs ngspice; `run.py` does not.
