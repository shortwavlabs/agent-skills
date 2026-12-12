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

144 claims: 64 incorrect, 28 incomplete, 8 version dependent, 6 unsupported, 2 outdated, 36 correct. 22 of the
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

## G1: Vult inventory

| | |
|---|---|
| Objective | Know what upstream offers, what it does, and what can be relied on |
| Done | 224 `.vult` files of five repositories indexed and compiled with both compilers; the 128 outside the compilers' own tests are in [vult-sources.tsv](vult-sources.tsv). Read closely: the runtime, the Teensy template, initialization and table passes, and about 20 examples, at least one per subject |
| Result | 185 files pass 0.4.15, 189 pass v1, 20 pass 0.4.15 only, 15 neither (modules that need others, and tests of errors) |
| Not done | A reading of the whole compiler, any claim to understand every example, the owner's own Vult projects (not authorized) |
| Verdict | **PASS** |

Upstream defects found by running it, beyond the audit:

- `effects/short_delay` interpolates in the wrong direction: asked for 100.25 samples it gives 100.75, and the reverse.
- `-template teensy` of 0.4.15 gives C++ that does not compile for modules with an input or two outputs. The audit had
  recorded the option as working, because the files were generated; ledger row V06 is corrected.
- Fixed-point `sin` is wrong by up to 2 for angles below -pi/2 (repaired in v1), and fixed-point `tanh` has the wrong sign for
  inputs from 10.40 to 11.78 (both versions).
- Two headers of 0.4.15 cannot be included together when both modules return two values.
- `_init` of 0.4.15 needs as much stack as the context is large: 1.5 MB for a stereo second at 192 kHz.

None was reported upstream; that is the owner's decision.

## G2: `vult-dsp`

| | |
|---|---|
| Objective | A skill whose statements and examples hold with the pinned compilers |
| Done | Entry file and three references rewritten, two added; 15 examples; a CMake project without an audio framework |
| Run | `run.py --lang vult,vult-v1,vult-fixed --bench`: 232 rows in [results/vult.tsv](results/vult.tsv) |
| Result | All 14 kernels pass every hard check with 0.4.15 and v1; the fixed-point voice passes its own; 4 of 4 defects inside Vult sources are caught; the CMake project passes its 12 checks, has no data race, and refuses 6 compilers that fail in different ways, another runtime, a broken module and a renamed parameter; 11 code blocks, and the C++ made of them, compile with both compilers, or with v1 where marked |
| Tools | `vultc.js`, the v1 binary and the runtime are, by SHA-256, the files in the archives of [pins.toml](pins.toml) |
| Cost | 0.3 to 2.1 times the same algorithm in single-precision C++ ([timing](results/vult-timing.tsv)); 99th percentile of block time at most 0.32% of the period. One desktop processor, resolution of the clock 41 ns |
| Repository | `scripts/validate_skills.py` passes on this tree |
| Not evaluated | Every device, plug-in host and platform template except the Teensy one against a stub; `@[wave]`; JavaScript, Lua and other outputs |
| Verdict | **PASS** for desktop C++; **NOT EVALUATED** for devices and hosts |

The language's first run failed three kernels, `saw`, `vibrato` and `adsr`. The first two had a real defect, a drifting
single-precision phase, and were corrected by counting in integers. The third is the amendment about the peak.

**Corrected after the independent review.** The first version of this part checked only that `vultc` had written files:

| Was | Is | Control |
|---|---|---|
| The exit status and empty files were ignored | Status, presence and size of each file are checked | 4 compilers that write nothing, an empty file, one file too few, or end with 3 |
| A failed generation could leave files newer than the sources, which the next build would take | A failure removes them | Each of these builds is repeated and must fail again |
| The version was read when the project was configured, the runtime not at all | Both at their use, the runtime by SHA-256 | Another version, another runtime |
| The harness took whatever compiler it found | It refuses what is not pinned | `--self-test` |
| `process()` before `prepare()` read through a null pointer; a sample rate of 0 was accepted | Silence; refused | 2 checks of the example |
| A code block counted as compiled when `vultc` had written a file | The C++ is compiled too | |

Half a file is left to the C++ compiler, which rejects it; that too is a control. 206 rows before, 232 now; the
203 that both runs have show the same values and verdicts.

## G3: Faust inventory

| | |
|---|---|
| Objective | Know which library functions exist, how they are called, under which licence, and whether they run |
| Done | [inventory.py](inventory.py) reads the documentation blocks of the 38 libraries that `stdfaust.lib` loads, then generates, compiles and runs upstream's own tests of each function for a second at 48 kHz: [faust-libraries.tsv](faust-libraries.tsv). Read closely: the lexer, the options, the generated class, the licence headers, `poly-dsp.h`, the Daisy, Teensy, ESP32 and JUCE scripts |
| Result | 1270 functions; 1260 compile and stay finite; 4 of `dx7` fail because their own test names a path that is not there; 4 of `soundfiles` need a sound file; 2 print infinities by design |
| Licences | 37 functions are GPL or AGPL, and 15 that declare STK-4.3 or MIT use one of them, `ba.slidingMin` and `ba.slidingMax` among them. The first version of the index missed those 15: it looked for the key `license`, and these authors write `licence` |
| Measured apart | About 45 functions for what their comment promises: gains, times, aliases, decay at three rates, tuning, interpolation loss. The findings are in the skill's [library reference](../../skills/faust-dsp/references/libraries.md) |
| Not done | Judging the 1260 for correctness: finite is not right. The compiler was not read as a whole |
| Verdict | **PASS** |

Findings that change how the libraries should be used:

- 35 functions are GPL and 2 AGPL, most N-channel compressors and `limiter_lad_*` among them. 10 more are LGPL without a
  word about the exception, and 47 state nothing.
- `re.zita_rev1_*` decays in 0.99 s instead of 1.31 s when its last argument is below the sample rate; `re.dattorro_rev_default`
  and `re.jpverb` decay twice as fast at 96 kHz as at 48 kHz.
- `ve.korg35LPF` gives infinities above q 10; `ve.diodeLadder` has a small-signal gain of 43 dB at low frequencies.
- `ma.SR` stops at 192 kHz.
- `enable` holds its last value and does not stop recursive states, and neither it nor `control` compiles with `-vec`.

## G4: `faust-dsp`

| | |
|---|---|
| Objective | A skill whose statements and examples hold with the pinned compiler and libraries |
| Done | Entry file and three references rewritten, a language reference added; 14 examples; a CMake project without an audio framework, with a licence gate |
| Run | `run.py --lang faust,faust-vec,faust-double --bench`: 315 rows in [results/faust.tsv](results/faust.tsv) |
| Result | All 14 kernels pass every hard check in scalar, vector and double-precision code; 4 of 4 defects inside Faust sources are caught; the CMake project passes its 12 checks, has no data race, and fails in each of the 27 ways it should; 17 of 17 code blocks, and the C++ made of them, compile. In the old text 44 of 68 did not. The 16 blocks were also rendered once and compared with what the text says of them |
| Tools | The binary and the 55 library files are, by SHA-256, those in the disk image of [pins.toml](pins.toml) |
| Also run once | Polyphony (four voices, six notes, no allocation) and compilation at run time with `libfaust` |
| Cost | 0.15 to 4.2 times the same algorithm in single-precision C++ ([timing](results/faust-timing.tsv)); 99th percentile of block time at most 0.1% of the period |
| Repository | `scripts/validate_skills.py` passes on this tree |
| Not evaluated | Every `faust2` script, device, plug-in host and browser; `soundfile`; backends other than C++ and LLVM |
| Verdict | **PASS** for desktop C++; **NOT EVALUATED** for devices and hosts |

**Corrected after the independent review.** The first gate stopped the build on a list of unwanted names, and let
everything else through:

| Was | Is | Control |
|---|---|---|
| Only `GPL`, `AGPL` and `LGPL-…-only` stopped a build. An unknown or missing licence passed in silence | Only a licence whose text the project keeps is accepted. Everything else is blocked or a question | A GPL function; `ba.slidingMin`, which reaches one; a file that declares nothing; an unclear declaration |
| Library files that declare no licence were invisible | Each file Faust read is listed with its digest, and needs a review before a release | A review without a reason, after a change of the sources, and over a GPL function: none of them counts |
| No notices | Authors, copyright and licence texts are written next to the code | They are there for the accepted case |
| A build was a build | A development build says in its first lines that it is not qualified for release | The header is read |
| A renamed control left a null pointer, and the host crashed | An exception that names the control | A control renamed, a control removed, an input removed |
| Faust's exit status was checked, its version only at configuration | Version, status and size at each generation | 5 compilers that fail in different ways |
| Faust fetches `import("http://...")` while it compiles. The security review had the sources searched for that first. A comment inside the expression got past the search: the build failed, after the request | The system forbids the compiler to open a connection, in this suite, the index of the libraries and the skill's project. Each compilation there tries that out first, and nothing is compiled where it does not hold | A server in the test counts connections. Eight ways to write the import, one of them in a library, reach it without the boundary and none with it. A boundary that does not hold, and one that cannot be set up, stop the build |

The exact evidence for the 15 functions: their upstream test was compiled, and the generated metadata names a GPL
function. It is an observation of those programs and not an analysis of everything the libraries can reach. 267 rows
before the first review, 302 after it, 315 with the compiler off the network. The rows that two runs in a row both have
show the same values and verdicts: 263, then 300.

The boundary is established on macOS only. On Linux CI tries it with a stand-in program, because it has no Faust: Ubuntu
24.04 refuses the namespace to an ordinary user, the program is not started, and so Faust would compile nothing there.
