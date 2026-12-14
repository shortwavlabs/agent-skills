# Vintage digital audio architectures: research for the `dsp` skill

Evidence and working record of a research initiative: what historical digital audio hardware teaches about
fixed-point arithmetic, delay-based processing and working inside a budget, generalized into the `dsp` skill. The
skill does not need this folder.

It starts from a public [archive of firmware dumps](sources.tsv) (S1). That firmware is publicly reachable and **not
openly licensed**. None of it is in this repository, none has been downloaded, and the goal is knowledge that
transfers, not a recreation of any device.

**State on 2026-12-14: second checkpoint.** The skill's code blocks are audited, four case studies are done with
their experiments, the qualification is prepared and the changes to the skill are proposed. **No change to the
skill, no agent session run, no firmware downloaded or examined.**

| File | What it is |
|---|---|
| [baseline-gap.md](baseline-gap.md) | The `dsp` skill as it is at `cd65819`: strengths, weaknesses, coverage, candidate defects |
| [archive-inventory.csv](archive-inventory.csv) | One row per listed archive entry, from the index page's metadata only |
| [inventory.py](inventory.py) | Makes and re-checks the inventory from a saved copy of the index page; tests its own rules |
| [devices.tsv](devices.tsv) | Hardware facts per device, each with its source; the only origin of the inventory's hardware columns |
| [architecture-survey.md](architecture-survey.md) | What the firmware is, processor families, and what is only remembered |
| [targets.md](targets.md) | Ranked research questions and the proposed first group of case studies |
| [methodology.md](methodology.md) | Method, evidence classes, the five kinds of material, storage limits |
| [snippet-register.tsv](snippet-register.tsv) | The audit: one row per code block of the skill, with origin, finding, class and disposition |
| [snippets.py](snippets.py), [checks/](checks) | Extracts the blocks from the skill at run time, compiles and runs a check for each; results in [snippet-results.tsv](snippet-results.tsv) |
| [case-studies.md](case-studies.md) | Four studies: sources, experiments, results, principles, implications |
| [experiments.py](experiments.py), [experiments/](experiments) | The studies' own programs and the predictions committed before they ran; results in [experiment-results.tsv](experiment-results.tsv) |
| [qualification.md](qualification.md) | How the changed skill will be compared with the present one. Prepared, not run |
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

**Origin.** The source archive (S7) states no licence overall; 17 of its 256 entries mention one. 67 blocks match
an archive entry by title or shared constants, some uncertainly; 7 are formulas of a public equalizer cookbook; for
23 no origin was found. The register records entry paths, not authors: many archive entries credit people by
e-mail address.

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
| Baseline evaluation of agents with the present skill | Designed ([qualification.md](qualification.md)). Scoring program and sessions not started |
| Case studies and experiments | Four done. 45 of 47 predictions held; the two misses are reported |
| Skill changes | Proposed ([proposal.md](proposal.md)); none made |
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
