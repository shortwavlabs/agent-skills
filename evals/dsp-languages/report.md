# Report

A verdict covers what was run, on the machine and revisions named, and nothing else: PASS, PARTIAL, FAIL or
NOT EVALUATED.

**Machine:** Apple M5 Max, macOS 26.6.2, Apple clang 21.0.0, Python 3.15.2, ngspice from Homebrew. Compilers and
sources: [pins.toml](pins.toml).

## Plan and budget

Four stacked pull requests, each a draft: this folder and its harness; `vult-dsp`; `faust-dsp`; the cross-skill part
(circuit models against SPICE, sibling skills, agent evaluations). Bounds set before starting: 5 GB of scratch, 2 hours
of CPU, no paid service, no system-wide installation, at most 8 sessions for agent evaluations.

Not authorized by the assignment, so not done: reading the owner's own Vult projects, installing an ARM toolchain or
an OCaml one, and testing on hardware.

## G0: baseline audit

| | |
|---|---|
| Objective | Classify what both skills claim, and fix the revisions everything else refers to |
| Baseline | Repository `0d7cc59`; `vult-dsp` last changed in `dbc65a6`, `faust-dsp` in `dbc65a6` |
| Validator at the baseline | `validate_skills.py`: all checks passed, 9 min 54 s |
| Verdict | **PASS** |

144 claims: 64 incorrect, 28 incomplete, 7 version dependent, 6 unsupported, 2 outdated, 37 correct. 22 of the
defects are critical: following the text gives wrong or unstable sound, undefined behaviour, or code that cannot exist.
"Verified by execution" means that the generated C++ was compiled and run, or that the compiler was.

The ones that matter most, with how they were established:

- **Vult 0.4.15 leaves `mem` arrays of 1000 or more elements uninitialized**, although the skill says all memory starts
  at zero. A fresh one-second delay fed silence peaked at 1e6 in an unoptimized build.
- **Vult 0.4.15 exits 0 on a syntax error** and leaves the previous output in place.
- **`change()` misses a first value of zero**, so coefficients cached behind it are never computed.
- **78 of the 158 Faust library names do not exist** at the pinned revision; several of the others have their arguments
  in another order. `fi.peak_eq` called as documented is unstable: its response reached 7.8e46.
- **The Faust one-pole has a DC gain of 100**, the feedback delay does not decay, and the corrected-looking one repeats
  one sample late on each pass.
- **The Vult oscillators play an octave low**, and one "approximation of tanh" is infinite at 2.
- **"Oversampling" was a repeated call**, without interpolation or decimation filters.
