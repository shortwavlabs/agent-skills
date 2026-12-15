# Vintage digital audio architectures: research for the `dsp` skill

Evidence and working record of a research initiative: what historical digital audio hardware teaches about
fixed-point arithmetic, delay-based processing and working inside a budget, generalized into the `dsp` skill. The
skill does not need this folder.

It starts from a public [archive of firmware dumps](sources.tsv) (S1). That firmware is publicly reachable and **not
openly licensed**. None of it is in this repository, none has been downloaded, and the goal is knowledge that
transfers, not a recreation of any device.

**State on 2026-12-14: overhaul approved by the owner; scoring frozen.** The skill's code blocks are audited and
each is traced to its entry in the archive it was adapted from, four case studies are done with their experiments,
and the qualification's tasks, limits and scoring program are fixed. **The four baseline sessions have run; the skill is corrected and extended on the branch
`feat/dsp-skill-corrections`, for review ([what was done](#corrections-made)); the four sessions with the changed
skill have run (40 of 40 checks, as before: no regression); no firmware downloaded or examined.**

| File | What it is |
|---|---|
| [baseline-gap.md](baseline-gap.md) | The `dsp` skill as it is at `cd65819`: strengths, weaknesses, coverage, candidate defects |
| [archive-inventory.csv](archive-inventory.csv) | One row per listed archive entry, from the index page's metadata only |
| [inventory.py](inventory.py) | Makes and re-checks the inventory from a saved copy of the index page; tests its own rules |
| [devices.tsv](devices.tsv) | Hardware facts per device, each with its source; the only origin of the inventory's hardware columns |
| [architecture-survey.md](architecture-survey.md) | What the firmware is, processor families, and what is only remembered |
| [targets.md](targets.md) | Ranked research questions and the proposed first group of case studies |
| [methodology.md](methodology.md) | Method, evidence classes, the five kinds of material, storage limits |
| [snippet-register.tsv](snippet-register.tsv) | The audit: one row per code block of the skill, with its archive entry, what the entry credits and states, the finding, where the defect comes from, and the disposition |
| [provenance.py](provenance.py) | Fills and checks the register's columns that come from the archive's entries |
| [snippets.py](snippets.py), [checks/](checks) | Extracts the blocks from the skill at run time, compiles and runs a check for each; results in [snippet-results.tsv](snippet-results.tsv). With `--rev baseline`: the same for the skill as it was audited, with the checks that fit the old blocks in [checks/baseline/](checks/baseline); results in [snippet-results-baseline.tsv](snippet-results-baseline.tsv) |
| [attribution.py](attribution.py) | Writes and checks the skill's `references/sources.md` from the register |
| [case-studies.md](case-studies.md) | Four studies: sources, experiments, results, principles, implications |
| [experiments.py](experiments.py), [experiments/](experiments) | The studies' own programs and the predictions committed before they ran; results in [experiment-results.tsv](experiment-results.tsv) |
| [qualification.md](qualification.md), [qualification/](qualification/) | How the changed skill will be compared with the present one: tasks, bench, limits and scoring program, frozen. The baseline sessions ran: 40 of 40 checks passed, so these tasks cannot show an improvement by pass counts |
| [proposal.md](proposal.md) | The changes proposed for the skill, and the decisions asked of the owner |
| [sources.tsv](sources.tsv) | Every source: locator, revision, date, licence, and whether it was read |

## The archive in numbers

From the index page as saved on 2026-12-14 (the page gives its last update as 04/23/2026):

| | |
|---|---|
| Listed entries | 1,238 archives (1,201 zip, 35 rar, 2 7z, by the page's links), 858.9 MB by the listed sizes |
| Distinct devices | **Not established.** 969 distinct pairs of manufacturer and normalized model name; the true number may be lower or higher. See the limits below |
| Manufacturer names | 129, of which 45 are in the alias table and 84 are the first word of a name |
| By kind of device, from the name | Instrument or other 748; effects processor 198; drum machine 116; sampler 102; sequencer or MIDI utility 56; documentation 18 |
| What an entry holds, from the name | Not stated by the name 1,133; sample ROM 42; third-party firmware 21; documentation 19; preset or parameter ROM 11; programmable logic 4; vendor update bundle 4; bootloader 2; disk image 1; source code 1 |
| Same device and version listed more than once | 44 entries |
| With a contributor credit | 181, from the dated update tables of 2020, 2021 and 2026; the page credits nobody for the rest |
| With a sourced hardware row | 46 entries, 16 device rows |

**Limits of the counting.** The page is a flat list of file names and sizes; its author says that names, credits
and classification are incomplete. Manufacturer, model, version, kind and contents are read from the name by rules
in [inventory.py](inventory.py), and every row says so. The number of keys is too high where one device is spelled two
ways or a name carries a chip label or checksum ("MIDIverb 3" and "MIDIverb III" count twice), and too low where two
models share a file or a name yields no model at all. Nobody opened an archive, so a row says nothing about what its file contains. "Same device and
version" marks names, not bytes: no digests were compared.

Fields the assignment listed and the inventory does not have, because nothing was established for them per entry:
licensing or redistribution status (the page states none; see S1), research relevance (see [targets.md](targets.md)),
availability of service, processor and technical literature, and outstanding questions. The page dates only its
update tables, so `listed_in_update` is the only date.

The inventory holds file names, not download addresses. They follow from the index page for anyone who needs them;
whether this repository should list them is an open question below.

## The audit in numbers

The skill has **97** C++ blocks: 3 in `SKILL.md` and 94 in the references. 79 compile alone. 81 have a check; the
other 16 are fragments or were not evaluated, and say so in the register.

| Result | Blocks |
|---|---|
| Every limit met | 51 |
| A value outside its limit | 27 |
| The check cannot be built against the block | 3 |
| No check | 16 |

| Class of finding | Blocks |
|---|---|
| None found | 45 |
| Implementation defect | 17 |
| Not evaluated | 9 |
| Fragment | 7 |
| Missing qualification | 7 |
| Numerical error | 5 |
| Misleading terminology | 4 |
| Compilation failure | 3 |

Of the 19 defects suspected by reading at the first checkpoint, 17 reproduced by compiling or running; two were not
run as worded. Testing found others, listed in the register. "None found" means the check found nothing, not that
the block is proved correct.

## Where the skill's code comes from

The owner states that the skill's snippets began as conversions and adaptations of code from
[musicdsp.org](https://www.musicdsp.org/en/latest/), whose source is S7 in [sources.tsv](sources.tsv), read here at
revision `d7c8525c9b3aa007b34caa682624f4e7a28c7264`. The skill says the same of itself in its first paragraph. That
is the provenance of the collection. It is not, by itself, the provenance of any one block, so the register
records per block what was found, and leaves the rest open.

| How the block was tied to an entry | Blocks |
|---|---|
| Compared side by side with the entry: the same expressions, names or constants | 15 |
| Probable: the same recurrence, which is also the textbook one | 1 |
| By title and shared constants | 7 |
| By title | 51 |
| By title or one constant, uncertain | 9 |
| Formulas of the Audio EQ Cookbook, a copy of which is among the archive's files | 7 |
| No entry matched individually | 7 |

The 16 in the first two rows are among the 23 that had no origin at the second checkpoint. The 7 left are a
definition, the standard biquad difference equation, a Fourier series, two standard-library calls, and three
short denormal remedies whose technique is in several entries with other constants. They stay unmatched: nothing
was matched because the collection's origin is known. Two paths recorded earlier had the wrong folder and are
corrected.

**What the register records for each matched block**, from the entry itself: its address on the site, the language
of its code, whom it credits, the sources it names, any licence or copyright statement in the entry or in a
comment on it, the number of comments and how many mention an error or a fix. `provenance.py` writes those columns
and `--check` verifies them against the archive.

- **Credit.** 59 blocks rest on an entry or file that credits a person by name; 31 on entries that credit an
  e-mail address only. Names are recorded as the entry gives them. Addresses are not copied: the entry's page has
  them. One block (`utilities.fast-atan.1`) matches code in a comment on an entry, so its author is not the
  contributor that entry credits.
- **Separately credited.** Where an entry names a person or a work apart from its contributor, the column
  `separately_credited` says so in the entry's terms: 22 blocks. For the others the entries were searched by
  pattern and not read in full, so "none noticed" is not "none".
- **Licence and copyright.** The archive states no licence overall. Of the entries behind the skill, two place
  their work in the public domain in their own words, and one carries copyright notices in a comment that gives
  another author's translation. The others state nothing, and neither does the Cookbook file. That absence is recorded as an absence. No conclusion
  about what may or may not be done with any of this is drawn here: that is for the owner, with advice if wanted.
- **Original or conversion.** No block is a copy of its entry. Those that were compared are adaptations: renamed,
  wrapped in a class, often abridged, and in several cases translated from Pascal, MATLAB, assembly or a
  description in words. 74 blocks were tied to
  an entry or file by title or constants. Those with a finding were read against their entry where the defect
  lies; the others were not compared line by line, so how far each departs from its entry is not established.
- **Where the defects come from.** Of the 36 blocks with a finding: in 19 the defect was introduced in the
  conversion (the entry has the term, the loop, the initial value or the caveat that the block lost); in 12 it is
  already in the entry (the same formula, cast, wording or platform limit); in one, both; in two it is not established;
  one was not compared; one is the skill's own text. 35 blocks rest on entries with at least one comment that
  mentions an error or a fix; those comments were counted by pattern and read only where a defect was being traced.

## Dispositions

One for each of the 97 blocks, on correctness, numerical behaviour, real-time safety, portability and usefulness.
The absence of a licence statement is not a reason to rewrite, and no block is rewritten for it.

| Disposition | Blocks | Meaning here |
|---|---|---|
| Keep | 45 | Passes its check, nothing found against it. Kept with its entry cited beside it |
| Correct | 25 | A sound algorithm with a targeted correction, most often restoring what the entry has |
| Modernize | 4 | Sound, but uses `rand()`, hidden static state or a pointer cast |
| Rewrite | 2 | Unreliable as it stands: the compressor and the limiter. New implementations, citing their technical sources and the entry for the idea |
| Remove | 9 | Obsolete beside the standard library, x86 only, incomplete, or redundant |
| Unresolved | 12 | No check yet, so it cannot be called verified. Each needs a check before the final candidate, or goes |

A kept or corrected block stays an adaptation of its entry and says so. A rewritten one says it is independent
and cites what it was written from. The table above is the proposal as it stood before the corrections; the
register keeps it in its `disposition` column.

## Corrections made

On the branch `feat/dsp-skill-corrections`. The register's columns `final`, `now` and `done` give, for each of the
97 audited blocks, the disposition carried out, where the block is now, and what was done; the skill's
`references/sources.md` is generated from them.

| Final disposition | Blocks | |
|---|---|---|
| Keep | 52 | Code unchanged. Nine of them had no check before and have one now |
| Correct | 28 | Defect repaired; attribution to the entry kept |
| Modernize | 5 | Same method, without `rand()`, shared statics or pointer casts |
| Rewrite | 4 | Replaced by code written for the skill: the compressor and the limiter (now tested examples), the flush-to-zero remedy and the block timer |
| Remove | 8 | Taken out; each section says why and what to use |

None is left unresolved as to disposition. **Provenance stays unresolved for 17 blocks** (9 tied to an entry by
title or one constant with doubt, 7 with no entry, 1 probable): the register's `provenance` column and the skill's
`sources.md` mark them. No code of unresolved provenance was used in anything new.

**The original failures, and their correction, repeat.** The skill as audited is replayed from Git, never copied:

```
python3 evals/dsp/snippets.py --rev baseline --check     # 97 blocks, 93 with a check, 32 with a failing value
python3 evals/dsp/snippets.py --check                    # 89 blocks, 89 with a check, 0 failing
```

Of the 32 blocks that fail at the baseline, 23 are in the corrected skill and pass, and 9 are no longer in it under
that name (6 removed; the compressor and the limiter replaced by the examples; the flush-to-zero remedy rewritten
under a new heading). Thirty failed when the audit was first recorded;
two more (`synthesis.discrete-summation-formula-dsf.1`, `synthesis.phase-modulation-vs-frequency-modulation.1`) were
among the twelve with no check, and failed the check written for them. A check that had to change because the block's interface
changed keeps its old form in `checks/baseline/`, with its old limits, and that is what the replay uses; no verdict
of the first audit changed in the replay.

**Qualification, both arms.** 40 of 40 frozen checks before and 40 of 40 after, on candidate `207390b` (skill
tree `b758f5d`): no regression, and no claim of improvement from the counts. Three of the four after sessions
loaded the skill and opened the new references and examples for their task; one built on an example. See
[qualification.md](qualification.md#after-results).

**Two kinds of verification, kept apart.**

| | Command | What it answers | Where it runs |
|---|---|---|---|
| The historical audit | `snippets.py --rev baseline --check` | Does the skill as audited still fail where it was found to fail? Known failures are expected | Locally: its table was recorded on one machine (macOS, arm64, clang) |
| The recorded state of the skill now | `snippets.py --check` | Has any verdict, or any sanitizer result, changed since the table was written? | Locally, same machine |
| Qualifying the skill now | `snippets.py --strict` | Is every block acceptable? Refuses a block with no check, a check that does not build or run, a sanitizer report, a value outside its limit, or no value with a limit at all. Compares with nothing recorded | The workflow `dsp-examples`, with clang and GCC on Linux x86-64; and locally |

`--check` used to ignore the sanitizer column; it now compares whether each block was clean. A defect planted in
one block that only the sanitizer sees (an overflow of a signed integer that changes no value) fails `--strict`
with the sanitizer's message and fails `--check`. Running `--strict` with GCC found one real fault: a block used
`std::memcpy` and the harness did not give it the header its comment names; and a second block of the same kind (`<chrono>`), which only showed in the column for
compiling alone.

Platform notes for the suite. One block is processor-specific (the flush-to-zero mode: separate code for x86-64
and arm64, each checked on the machine that runs it; continuous integration covers x86-64, the local run arm64).
One check times code (the block timer): it asks only that ten times the work take 4 to 25 times as long, best of
200 runs. No limit differs between platforms. Fifteen blocks are fragments that do not compile alone by nature
and are compiled inside their check; `--strict` judges the check, not the fragment alone. Still required
locally before a change to the skill is accepted: `--check`, the baseline replay, and `provenance.py --check`,
which needs the archive.

**Found while correcting, not in the first audit:**

- Linkwitz-Riley: two coefficients carry `2 sqrt(2)` where the entry has `4 sqrt(2)`. The filter was unstable.
- The formant filter and the dynamic convolution were different structures from what their entries describe.
- The discrete summation formula differed from the sum it stands for: two terms of the numerator were not the
  entry's.
- The Moog filter of entry 24, restored exactly, is itself unstable at high cutoff with full resonance: the block
  now limits both and says so. This one is a property of the entry, not of the conversion.
- One check of the first audit was wrong: for the classic state-variable filter it passed a yes-or-no answer
  through a gain measurement. The verdict it gave (fail) was right; the check is corrected.
- Four limits set for new checks were wrong when first written (a glide step, a highpass level, a tilt
  level, a step response in the examples' tests). Each was replaced by a derived value before any result was
  recorded, and the derivation is beside the limit.

**New material.** `skills/dsp/examples/`: five implementations written for the skill with one test program
(94 checks; sanitizers; allocation counted; each header states its contract, and the edges of each contract are tested), run by the workflow `dsp-examples` with clang and GCC. Seven changes that
break an example on purpose were each caught; an eighth (a 32-bit accumulator in the DC blocker) was not, because
32 bits do hold that result, and the example's comment now says so. References added: `fixed-point.md`,
`fractional-delay.md`, `reverb-design.md`, `resource-budgets.md` (method only: no embedded measurement exists) and
`sources.md`. They carry the case studies' findings with the scope of each.

**Provenance concerns that remain** (for the owner; none is resolved by anything done here):

1. The archive states no licence overall, and 87 of the 97 audited blocks rest on an entry or file that states none of its own (7 more have no entry). Blocks
   that were kept, corrected or modernized are still adaptations of those entries.
2. 17 blocks could not be tied to an entry with confidence: 9 by title or one constant with doubt, 1 probable,
   7 with no entry (a definition, standard formulas, short standard remedies).
3. One entry carries copyright notices in a comment (the phaser); two state a public-domain dedication.
4. 31 blocks rest on entries that credit an e-mail address only; the addresses are not copied, so the skill's
   credit for those is a link to the entry.
5. How far each kept block departs from its entry was established only where a defect was traced; the others
   were tied by title or constants and not compared line by line.

Identification, attribution, correction and modernization are improvements of the record and of the code. None of
them is evidence of permission. The examples are independent of all of this and are the recommended start for new
work.

**Integration is not clearance.** The owner approved integrating this work on 2026-12-15 with these concerns open.
The legacy snippets are not cleared for inclusion in Shortwav Labs products. Resolving their permissions, or
replacing them independently where necessary, is
[issue 62](https://github.com/shortwavlabs/agent-skills/issues/62).

**Not done.** The corrected blocks are fragments, as before: each passes its check, none is a finished processor.
Nothing was judged by ear. Nothing ran on embedded hardware. Two papers cited for further reading in the new
prose (on compressor design, and the loudness recommendation for true peak) were not read, and the text says so.

`python3 evals/dsp/snippets.py --check` and `python3 evals/dsp/experiments.py --check` repeat both tables of
results. They need a C++17 compiler and nothing else.

## Tracker

| Item | State |
|---|---|
| Repository and skill reconnaissance | Done |
| Baseline and gap analysis | Done. Defects confirmed by compiling and running: see the audit |
| Archive inventory | Done from metadata. Hardware columns filled for 46 entries |
| Architecture survey | Preliminary: 16 device rows from one secondary source. Processor manuals not yet read |
| Target register | First ranking; first group proposed |
| Method and provenance policy | Storage limits approved by the owner on 2026-12-14: 250 MB outside Git, 2 MB inside, 25 MB per download |
| Bibliography | 11 sources read in whole or part, 9 not retrieved |
| Baseline evaluation of agents with the present skill | Run inside the desktop application on 2026-12-14: every check passed on all four tasks ([qualification.md](qualification.md), [results](qualification-results/)) |
| Case studies and experiments | Four done, and a follow-up on interpolators inside a feedback loop. 87 of 89 predictions held; the two misses are reported |
| Skill changes | Made on `feat/dsp-skill-corrections`, for review: see [Corrections made](#corrections-made). The four sessions with the changed skill ran on candidate `207390b`: 40 of 40, as the baseline. The owner approved integration on 2026-12-15: pull requests 56 to 61 merge in order and the `dsp` skill is installed from the result. That approval is not a licence clearance: see [issue 62](https://github.com/shortwavlabs/agent-skills/issues/62) |
| Provenance of the skill's code | Each block traced to its archive entry where one matches; 7 unmatched; licence and attribution statements recorded per entry |
| Measurements on an embedded board | Not evaluated. No board was used |

### Open questions

For the owner: the four in [proposal.md](proposal.md#5-decisions-asked-of-the-owner). Answered on 2026-12-14: no
firmware at this stage; contributor names stay, as credited, for attribution only; no direct download addresses;
storage limits approved; `evals/dsp/` for research and qualification only; four and four sessions.

For the research:

1. Primary documents for the MIDIverb family: one search found none. Lexicon and Eventide hardware: not searched.
2. Where the effect programs of the Ensoniq machines live, and what the DP/2 and DP/4 contain.

### Abandoned or set aside

- Establishing hardware facts for all listed devices: out of proportion. Rows are added only for devices under study.
- Years of introduction: not researched beyond what one source happened to give.

### Friction noted

- A code search of the emulator's repository ran into a rate limit after ten queries; the directory listing at a
  pinned commit replaced it.
- One call to a metered search service was attempted by mistake and refused before it ran. Nothing was sent.
