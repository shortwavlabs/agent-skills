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
| [agents/](agents) | Four tasks that fresh agent sessions did with the old and the new text, what they scored ([results.tsv](agents/results.tsv)), and [score.py](agents/score.py), which also tests itself. It compiles and runs what an agent delivered: read that first |
| [inventory.py](inventory.py) | Regenerates the indexes of upstream sources after a change of pin |
| [run.py](run.py) | The suite: builds, checks, deliberate defects, timings |
| [native.hpp](native.hpp) | The 17 reference kernels in double precision: the definition the examples follow |
| [circuits/](circuits) | Three netlists, what ngspice gives for them ([golden.tsv](circuits/golden.tsv)), and [golden.py](circuits/golden.py), which makes and re-checks it |
| [kernel.hpp](kernel.hpp), [driver.cpp](driver.cpp), [faust_adapter.cpp](faust_adapter.cpp) | The interface, the program every build is run through, and the Faust side of it; the Vult side is generated |

## Running it

Python 3.11 or later and a C++17 compiler; nothing else for the reference and its deliberate defects. This part takes
seconds and is what [the workflow](../../.github/workflows/dsp-reference.yml) runs on Linux for every pull request that
changes this folder:

```bash
python3 evals/dsp-languages/run.py --self-test      # what the comparisons must refuse; an escaped defect must fail
python3 evals/dsp-languages/run.py --lang native    # the reference kernels and every deliberate defect
```

The complete suite is a local procedure and no CI job: it needs the compilers below, and minutes instead of seconds.
With the compilers of [pins.toml](pins.toml), any of them may be missing and is then reported as not evaluated:

```bash
FAUST=/path/to/faust VULTC=/path/to/vultc VULT1=/path/to/vult VULT_RUNTIME=/path/to/vult-source/runtime \
  python3 evals/dsp-languages/run.py --bench --out results.tsv
```

Every run makes a folder of its own, `dsp-languages-run-…`, below `--work` or the system's temporary folder, and works
nowhere else: what else lies there, whatever it is called, is not opened, changed or deleted. A run that passed
removes its folder, unless `--keep` is given. One that failed or was interrupted leaves it, up to 100 MB, for whoever
looks into it. Beside five of them the suite does not start: it lists them, and deletes none.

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

A comparison is made only between outputs of the same number of channels and samples, all finite, from a program that
ended well and wrote exactly the frames asked for. Anything else fails the check that asked for it.

| Allocations while processing | macOS | Linux and others |
|---|---|---|
| `operator new`, `new[]`, aligned and nothrow ones | counted, control run | counted, control run |
| `malloc`, `calloc`, `realloc`, `free`, also inside the C library | counted, control run | **not seen**: reported as NOT EVALUATED |
| `mmap`, `vm_allocate`, a pool inside a kernel, locks, system calls | not seen | not seen |

So "0 allocations" from Linux says nothing about C ones, and from no platform does it mean "safe on an audio thread".

`run.py` also edits single lines of the examples and checks that the suite notices, builds each skill's CMake project with
and without the thread sanitizer, breaks its sources and its compiler in several ways and expects the build to fail, and
compiles every code block marked `vult` or `faust` in the skills' documentation, and the C++ made of it.

Each result names the repository's commit, the system, the C++ compiler and its options. Before a language is judged, the
compiler and the runtime have to be the files named in [pins.toml](pins.toml), by SHA-256 and by the version they print.
Anything else fails the run: qualifying another version means changing the pin, knowingly.

The circuits are compared twice: with the reference kernel at the same rate, which tests the implementation, and with
`golden.tsv`, which tests the model and its discretization. The reference kernel at 3 MHz must agree with ngspice within 0.1
mV. `golden.py` needs ngspice; `run.py` does not.

A simulation counts only when ngspice ended without an error and its table has the right columns, finite values, and times
that increase without a hole from the start to the end. `golden.tsv` is read by its exact form and SHA-256, and no option
replaces it. `golden.py --self-test` shows that 13 spoiled tables, 4 simulators that fail and 11 spoiled references are
refused; it needs no ngspice and runs in CI.
