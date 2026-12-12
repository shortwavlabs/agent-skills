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
| Validator at the baseline | `validate_skills.py` normally and with `-O`: all checks passed, 10 min each |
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

## G5, first part: the shared suite

| | |
|---|---|
| Objective | One set of kernels, checks and criteria for native C++, Vult and Faust, proven to notice errors |
| Run | `run.py --lang native`: 14 kernels, 3 rates, 5 block patterns; `run.py --self-test` |
| Result | Every hard check passes; all 22 deliberate defects fail the check named for them |
| Verdict | **PASS** for the reference; the languages are evaluated with their skills |

The suite failed its own controls four times before it was right, and each time a defect went through unseen:

- `no_reset` passed, because the run before the reset was shorter than the longest buffer.
- A reset was not tested for the envelope and the string, because nothing sounded before it.
- Coefficients left at the old sample rate passed, because the parameters set afterwards recomputed them. There is now
  a check for a change of rate.
- A sawtooth an octave low passed the frequency check, because its second harmonic is at the right frequency. That is
  the defect both old Vult oscillators had.

The last two, and one change to the envelope's definition, came after the first run of a language. They are recorded
under `[[amendments]]` in [criteria.toml](criteria.toml); no tolerance changed.

An independent review then found a fifth, in the comparison itself. `worst()` claimed that a NaN stays, and replaced it
by the next finite difference; `zip()` ended at the shorter signal, so missing channels, missing samples and no output
at all compared as equal. Of eight such cases the first version accepted seven. The bit comparisons shared the last
one: two empty outputs are the same bits. The reference was run again with the corrected comparison: no tolerance
changed, and neither did a verdict.

| Refused now | Control |
|---|---|
| Another number of channels or samples; no channels, no samples, on one side or both | 8 cases of `--self-test` |
| NaN or infinity, in the implementation, in the reference or in both, at any place | 8 cases of `--self-test`, `one_nan`, `one_infinity` |
| A run that wrote too little, too much or nothing and still ended with 0 | `short_output`, `long_output`, `no_output` |
| No allocation count, or an unreadable one | `no_count` |
| A defect that no check notices, or not the check named for it | `--self-test`: the suite must end with 1 |

What the suite does not show: anything about a device other than the machine named above, plug-in hosts, or sound
judged by ear. C allocations are counted on macOS only; the table in [README.md](README.md#running-it) says what each
platform sees.
