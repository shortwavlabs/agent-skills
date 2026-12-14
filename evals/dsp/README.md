# Vintage digital audio architectures: research for the `dsp` skill

Evidence and working record of a research initiative: what historical digital audio hardware teaches about
fixed-point arithmetic, delay-based processing and working inside a budget, generalized into the `dsp` skill. The
skill does not need this folder.

It starts from a public [archive of firmware dumps](sources.tsv) (S1). That firmware is publicly reachable and **not
openly licensed**. None of it is in this repository, none has been downloaded, and the goal is knowledge that
transfers, not a recreation of any device.

**State on 2026-12-14: first checkpoint.** Catalogue, baseline, preliminary survey and plan. No case study, no
experiment, no change to the skill.

| File | What it is |
|---|---|
| [baseline-gap.md](baseline-gap.md) | The `dsp` skill as it is at `cd65819`: strengths, weaknesses, coverage, candidate defects |
| [archive-inventory.csv](archive-inventory.csv) | One row per listed archive entry, from the index page's metadata only |
| [inventory.py](inventory.py) | Makes and re-checks the inventory from a saved copy of the index page; tests its own rules |
| [devices.tsv](devices.tsv) | Hardware facts per device, each with its source; the only origin of the inventory's hardware columns |
| [architecture-survey.md](architecture-survey.md) | What the firmware is, processor families, and what is only remembered |
| [targets.md](targets.md) | Ranked research questions and the proposed first group of case studies |
| [methodology.md](methodology.md) | Method, evidence classes, the five kinds of material, storage limits |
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
in [inventory.py](inventory.py), and every row says so. The device count is too high where one device is spelled two
ways or a name carries a chip label or checksum ("MIDIverb 3" and "MIDIverb III" count twice), and too low where two
models share a file or a name yields no model at all. Nobody opened an archive, so a row says nothing about what its file contains. "Same device and
version" marks names, not bytes: no digests were compared.

Fields the assignment listed and the inventory does not have, because nothing was established for them per entry:
licensing or redistribution status (the page states none; see S1), research relevance (see [targets.md](targets.md)),
availability of service, processor and technical literature, and outstanding questions. The page dates only its
update tables, so `listed_in_update` is the only date.

The inventory holds file names, not download addresses. They follow from the index page for anyone who needs them;
whether this repository should list them is an open question below.

## Tracker

| Item | State |
|---|---|
| Repository and skill reconnaissance | Done |
| Baseline and gap analysis | Done by reading. Candidate defects not yet confirmed by compiling |
| Archive inventory | Done from metadata. Hardware columns filled for 46 entries |
| Architecture survey | Preliminary: 16 device rows from one secondary source. Processor manuals not yet read |
| Target register | First ranking; first group proposed |
| Method and provenance policy | Proposed; storage limits await the owner |
| Bibliography | 6 sources read, 11 remembered and not yet retrieved |
| Baseline evaluation of agents with the present skill | Not started. To be designed before the skill changes |
| Case studies, experiments, harness, skill changes, qualification | Not started |
| Measurements on an embedded board | Not evaluated. No board was used |

### Open questions

For the owner:

1. **May any firmware be downloaded and examined privately at all?** The first group as proposed needs none. The
   archive also lists third-party modified firmware, one entry named as unreleased source code and vendor update
   bundles, which this research would not touch in any case.
2. **Should the inventory carry direct download addresses?** It does not now.
   It does carry the personal names of about 180 contributors, as the page credits them: say if those should go.
3. **The storage limits** in [methodology.md](methodology.md#storage): 250 MB outside Git, 2 MB inside.
4. **Where the deliverables live.** They are here, under `evals/dsp/`, beside the existing `evals/dsp-languages`,
   because the repository's `docs/` is ignored by Git and `evals/` is checked by the validator.
5. **The skill's own origin.** It is derived from a community snippet archive and records no licence per snippet.
6. **Agent evaluations** for the before-and-after comparison start separate agent sessions and spend inference;
   they need a budget and an explicit go-ahead.

For the research:

7. Primary documents for the MIDIverb family and for Lexicon and Eventide hardware: do any exist publicly?
8. Where the effect programs of the Ensoniq machines live, and what the DP/2 and DP/4 contain.

### Abandoned or set aside

- Establishing hardware facts for all listed devices: out of proportion. Rows are added only for devices under study.
- Years of introduction: not researched beyond what one source happened to give.

### Friction noted

- A code search of the emulator's repository ran into a rate limit after ten queries; the directory listing at a
  pinned commit replaced it.
- One call to a metered search service was attempted by mistake and refused before it ran. Nothing was sent.
