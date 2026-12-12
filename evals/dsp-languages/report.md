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
| Run | `run.py --lang vult,vult-v1,vult-fixed --bench`: 232 rows. [results/vult.tsv](results/vult.tsv) now holds the later run of G6, which repeats them |
| Result | All 14 kernels pass every hard check with 0.4.15 and v1; the fixed-point voice passes its own; 4 of 4 defects inside Vult sources are caught; the CMake project passes its 12 checks, has no data race, and refuses 6 compilers that fail in different ways, another runtime, a broken module and a renamed parameter; 11 code blocks, and the C++ made of them, compile with both compilers, or with v1 where marked |
| Tools | `vultc.js`, the v1 binary and the runtime are, by SHA-256, the files in the archives of [pins.toml](pins.toml) |
| Cost | 0.14 to 2.1 times the same algorithm in single-precision C++ ([timing](results/vult-timing.tsv)); 99th percentile of block time at most 0.32% of the period. One desktop processor, resolution of the clock 41 ns |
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
| Run | `run.py --lang faust,faust-vec,faust-double --bench`: 315 rows. [results/faust.tsv](results/faust.tsv) now holds the later run of G6, which repeats them |
| Result | All 14 kernels pass every hard check in scalar, vector and double-precision code; 4 of 4 defects inside Faust sources are caught; the CMake project passes its 12 checks, has no data race, and fails in each of the 27 ways it should; 17 of 17 code blocks, and the C++ made of them, compile. In the old text 44 of 68 did not. The 16 blocks were also rendered once and compared with what the text says of them |
| Tools | The binary and the 55 library files are, by SHA-256, those in the disk image of [pins.toml](pins.toml) |
| Also run once | Polyphony (four voices, six notes, no allocation) and compilation at run time with `libfaust` |
| Cost | 0.15 to 4.3 times the same algorithm in single-precision C++ ([timing](results/faust-timing.tsv)); 99th percentile of block time at most 0.1% of the period |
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

## G6: circuits against SPICE

| | |
|---|---|
| Objective | Circuit models in both languages that agree with an independent reference, and text that says how to get there and what it costs in accuracy |
| Reference | ngspice 47 on three netlists ([circuits/](circuits)): RC with a resistor moving over two octaves, Sallen-Key with two, diode clipper at up to 8 V. Halving its time step moves no sample by more than 0.6 µV; a Runge-Kutta integration that shares no code with it agrees within 0.3 µV |
| Done | The three circuits in Vult and Faust, two of them also as wave digital filters; a circuits reference in each skill; criteria and three defects added by amendment |
| Run | `run.py --lang vult,vult-v1,vult-fixed --bench` ([results/vult.tsv](results/vult.tsv)) and `run.py --lang faust,faust-vec,faust-double,faust-wdf --bench` ([results/faust.tsv](results/faust.tsv)) |
| Result | The reference kernels at 3 MHz agree with ngspice within 27 µV. Every implementation agrees with its reference kernel within 3 µV, so what separates it from ngspice is the trapezoidal rule at the rate used: table below. Five circuit defects, three native and two in the languages' sources, are caught |
| Not blind | The limit at 192 kHz was written after a probe of the Faust versions had shown the errors |
| Not evaluated | Two or more nonlinear elements, op-amps that saturate, transistors, KiCad export, any measured hardware. The netlists hold a diode without series resistance or capacitance; what that omits was simulated (2 mV) and is in the text |
| Revision | `70bf527`. The files in `results/` were committed right after it |
| Remaining | A circuit with two coupled nonlinear elements would be the next one worth having |
| Verdict | **PASS** for the three circuits; **NOT EVALUATED** beyond them |

Largest error against ngspice, the same in every implementation to two digits:

| | 48 kHz | 96 kHz | 192 kHz |
|---|---|---|---|
| RC | 2.9 mV | 0.72 mV | 0.18 mV |
| Sallen-Key | 1.0 mV | 0.26 mV | 0.066 mV |
| Clipper | 78 mV | 13 mV | 5.3 mV |

Found on the way: states kept in volts are two digits better in single precision than states in amperes; a voltage source in
a leaf of a `wdmodels` tree arrives a sample late; `wd.u_sixportPassive` does not compile in a tree; forward Euler, the
method of the Wolfram and Vult article, is 11 and 32 times worse on the linear circuits and overflows on the clipper.
The article's symbolic elimination was not reproduced: no open-source algebra system is installed here.

**Corrected after the independent review, and run again.** `golden.tsv` was not touched, and no tolerance was changed.

| Was | Is | Control |
|---|---|---|
| The exit status of ngspice was ignored | It must be 0, without an error message: ngspice ends with 0 after most errors | 4 simulators that fail; 2 broken decks with the real one |
| The first two columns of each line were taken | Two finite columns, and nothing else | 6 spoiled tables |
| A table that ended early was continued with its last value | Times only increase, without a hole, from 0 to the last moment asked for | 7 spoiled tables |
| `golden.tsv` was split and `zip()`ped; what was missing was not compared | Exact form and SHA-256, read in one place | 11 spoiled references |
| `--write` replaced the reference | It never replaces one | |

| | Before | Now |
|---|---|---|
| ngspice against `golden.tsv` | at most 5e-8 V, the last digit printed | the same |
| Half the time step; Runge-Kutta | 0.56 µV; 0.25 µV | the same |
| Vult, v1, fixed point | 265 rows, none failed | 292 rows, none failed; the 261 that both have are equal |
| Faust, four ways | 357 rows, none failed | 393 rows, none failed; the 351 that both have are equal. With the compiler off the network (G4) 407 rows, none failed; the 391 that both have are equal |

## G7: cross-skill integration

| | |
|---|---|
| Objective | One owner per area, and no skill that assumes the model ends in JUCE or in hand-written C++ |
| Found | `circuit-to-dsp` named C++ and JUCE as the only implementation and host, in its description and in steps 15, 17 and 18. Its method does not depend on either |
| Changed | Those places; a paragraph saying that the gates qualify the generated code that ships, with its compiler and options; what to do when a named skill is missing; one row on wave digital filters. [Catalog](../../guide/skill-catalog.md) and [qualification](../../guide/qualification.md) pages of the guide |
| Left alone | In `circuit-to-dsp`: lines of `integrators-and-rates.md`, `validation-gates.md` and `model-performance.md` that send JUCE specifics to `juce-plugin`. They are pointers, not assumptions. The skills `spice-circuit-modeling`, `dsp`, `dsp-engineer`, `juce-plugin`, `vcv-rack-plugin`, `plugdata-patch`: nothing in them is wrong for this, and each would only gain a name |
| Links | No relative link from one skill into another was added; siblings are named |
| Revision | `8182adc`. What the repository's validator says of the final text is in the last pull request |
| Remaining | Nothing |
| Verdict | **PASS** |

## G8: agent evaluations

| | |
|---|---|
| Objective | See whether agents do better with the new text than with the old |
| Design | Four tasks, each done once with the text of `0d7cc59` and once with the new one, by eight fresh sessions of Claude Sonnet 5.5 that were given only the task and the skill. Tasks and limits were fixed before the first session: [agents/](agents). The scorer passes a solution of ours for the three coding tasks and fails each with one planted defect |
| Scorer | The sessions were scored with a first version, then [score.py](agents/score.py) was written from it for this folder and all eight were scored again. Every check that both versions have gave the same result; the first also counted "the program runs" for the flanger |
| Kept apart | Writing our own limiter for the scorer exposed two gaps in the new Faust text (the 15 hidden GPL functions; a history that starts at 0). Both were fixed, and the sessions got the text from before the fixes |
| Checked | In the commands of the sessions' logs: none opened the scorer, the solutions, the other text, the skills in this repository or the installed ones. The names and descriptions of the installed skills were visible to all eight |
| Result | 49 of 51 checks with the old text, 49 of 51 with the new: table below, every check in [results.tsv](agents/results.tsv) |
| Not evaluated | Finding a defect in existing code; fidelity to sources; real-time discipline beyond allocation, block size and finite output; whether a live session picks the skill by itself; other models |
| Revision | Old text `0d7cc59`; new text `8182adc` without the two fixes named above and without the paragraph on cost in each `circuits.md` |
| Remaining | Repeats, and tasks that a session cannot rescue by testing |
| Verdict | **PARTIAL.** The evaluation ran as planned and shows no difference. One session per cell cannot show a small one, and this model tests its own work well enough to get past wrong text |

| Task | Old text | New text |
|---|---|---|
| Which skills to load for 14 requests | 15 of 15 | 14 of 15: took `faust-dsp` as well for a request that only needs Vult |
| Flanger in Vult with a C++ class | 13 of 13, 9 tool calls | 13 of 13, 5 tool calls |
| Look-ahead limiter in Faust for a closed-source product | 12 of 12, 8 calls; avoided the libraries altogether | 12 of 12, 19 calls; used the libraries and left out the GPL functions by name |
| Diode detector in Faust against its circuit | 9 of 11, 17 calls, 3.2 µs per sample | 10 of 11, 23 calls, 0.5 µs per sample |

Our own detector takes 0.08 µs per sample. All three failures of the detectors are rounding in single precision at 100 V:
7 to 11 mV where 5 mV was allowed. What the evaluation does not show is what the new text is for: the old one said things
that are not so (64 claims, G0), and an agent that does not test, or a person, would have believed them.

The tasks are public now, so they can no longer serve as held-out ones.

**Corrected after the independent review.** The scorer had two ways to miss a failure: output with a channel or a sample
missing was compared as far as it went, and a flanger program that printed nothing passed. In the flanger's own program a
NaN was lost when a finite value followed. The comparison is the suite's now, the size and the list of figures are
checked, and the self-test has 8 spoiled deliveries. Since the security review the Faust compiler runs off the network
here too: a delivery that imports from a server in the self-test fails, and the server hears nothing.
**The eight stored deliveries were scored again: every row of [results.tsv](agents/results.tsv) came out the same.** No session was repeated and no model was used. The verdict stays
PARTIAL: 49 of 51 against 49 of 51 shows no improvement, and does not say that the corrected facts are of no use. The check
`closed_source_possible` means only that no GPL function was declared; it is not the licence review of G4.

## Deliverables

| Asked for | Where |
|---|---|
| Audit, claims and corrections | G0 above; [baseline-ledger.tsv](baseline-ledger.tsv) |
| Source inventories, licences and provenance | [vult-sources.tsv](vult-sources.tsv), [faust-libraries.tsv](faust-libraries.tsv), [pins.toml](pins.toml); the licence sections of both skills |
| The two skills, their examples, C++ integration | [vult-dsp](../../skills/vult-dsp/SKILL.md), [faust-dsp](../../skills/faust-dsp/SKILL.md); `examples/` and `examples/cmake/` in each |
| Circuits | [Vult](../../skills/vult-dsp/references/circuits.md), [Faust with wave digital filters](../../skills/faust-dsp/references/circuits.md) |
| Suite, numerical and performance results | [run.py](run.py), [criteria.toml](criteria.toml), [results/](results) |
| Embedded research and the procedure for a device | [Vult](../../skills/vult-dsp/references/fixed-point.md), [Faust](../../skills/faust-dsp/references/compilation.md) |
| Cross-skill changes | G7 above |
| Agent evaluations | G8 above, [agents/](agents) |

## What is not established

- **Devices.** Nothing ran on a Daisy, a Teensy or any other microcontroller. The generated examples were compiled to
  objects for Cortex-M7 with the desktop's clang; no firmware was linked.
- **Hosts.** No VCV Rack module, plug-in, browser page or Pure Data external was built.
- **Platforms.** Everything ran on one Apple-silicon Mac. On Linux, CI runs the reference kernels, their defects and the
  repository's own checks, without either language and without counting C allocations. Keeping the Faust compiler off the
  network is established on macOS only; where it is not, the skill's project compiles nothing.
- **Circuits** beyond one nonlinear element, and any comparison with measured hardware.
- **The owner's own Vult projects** were not read: the assignment asks for that only where authorized.
- **Licences** were read from the sources. That is not legal advice.

## Defects found upstream, not reported there

Vult: `short_delay` interpolates in the wrong direction; `sin` and `tanh` in fixed point are wrong outside a narrow range; the
Teensy template gives C++ that does not compile for a module with an input or with two outputs; arrays of 1000 or more
elements stay uninitialized; errors exit 0.
Faust: the tests of `dx7` name a path that does not exist; `assertbounds(0, 1)` aborts the compiler;
`wd.u_sixportPassive` does not compile in a tree; 15 library functions declare a permissive licence and use GPL code.

## Resources

| | |
|---|---|
| Scratch | 1.5 GB of the 5 GB allowed, in a registered folder outside version control |
| Processor time | The limit of 2 hours was not metered while working, which it should have been. Counted afterwards: about a dozen suite runs of 2 to 3 minutes and four indexes of the libraries of 8 minutes make about an hour, without the probes and without the runs of the repository's validator. The last pull request gives the sum with those |
| Paid services, installations | None |
| Agent evaluations | 8 sessions of 8 allowed, 0.9 million tokens, most of them the standing instructions that every session reads |

## Taking over

Work through the four pull requests in order; each is based on the one before. To repeat everything: the compilers of
[pins.toml](pins.toml), then `run.py --bench`, `circuits/golden.py`, `agents/score.py --self-test`, `inventory.py` and
`scripts/validate_skills.py`. After a new release of a compiler, run the suite first: what it reports is what the text of
the skills has to change.
