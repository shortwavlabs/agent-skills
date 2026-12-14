# Method, provenance and storage

How this research is done, what may enter the repository, and what it may consume. Proposed on 2026-12-14; the
points marked **for the owner** are not in force until answered.

## Order of work

1. Catalogue from metadata. Done: [archive-inventory.csv](archive-inventory.csv).
2. Establish, per device, what the firmware is, from sources. Begun: [devices.tsv](devices.tsv).
3. Select questions. Proposed: [targets.md](targets.md).
4. Read primary sources for the selected questions, and record them in [sources.tsv](sources.tsv) with revision,
   page or section, date of access and licence.
5. Turn each finding worth keeping into an experiment of our own, with its question, inputs, criterion and tolerance
   written before it runs.
6. Change the skill only from what step 5 confirmed, then compare agents with the old and the new text on tasks they
   have not seen.

## Evidence

The repository's research-provenance classes are used as they are:

| Here | Means | The assignment's word |
|---|---|---|
| documented | A named source says so. "Secondary" is added when the source is not the manufacturer or a published paper | Documented |
| measured | A run of ours established it, reproducibly | Measured |
| inferred | Reasoned from listed premises | Inferred |
| hypothetical | Not established; includes everything remembered and not yet read | Unresolved |

A label beside the class says whether the recording agent checked it: VERIFIED means the source was read for this
work, not that the source is right. A finding does not change class by being reworded. Contradictions between
sources are recorded as two findings. An abandoned line stays in the [tracker](README.md#tracker) with its reason.

Order of preference among sources: manufacturer's processor and service documents; published papers and books;
patents, as descriptions of intent; openly licensed implementations; emulator sources; forum and video material only
where it can be checked independently.

**One plain-http address.** Source L10, a manufacturer's datasheet, is cited at an `http` address. The same host
answers `https` with a certificate that has expired (checked on 2026-12-14, twice: the transfer is refused), and no
other address of the manufacturer for that file was found, so there is no verified `https` address to cite. The
security check's disposition covers that one line of [sources.tsv](sources.tsv) by its digest and nothing else:
any other plain address in the file, or a change to that line, is reported again. The file is
identified by its SHA-256 in the same row, is a document that was read and not run, and is kept outside Git. When
the host's certificate is renewed, the address changes to `https` and the disposition goes.

## Five kinds of material, kept apart

| Kind | Where it lives | In Git? |
|---|---|---|
| 1. Original firmware | Only if a study needs it: one registered scratch folder outside the repository tree, each file once, with its digest and origin in a manifest | **Never** |
| 2. Private observations about a binary (maps, notes on regions, anything derived from its bytes) | The same folder | **No** |
| 3. Publicly documented principles | [sources.tsv](sources.tsv), and prose that cites it | Yes |
| 4. Examples and reference implementations written here from kind 3 | This folder, later the skill | Yes |
| 5. Text approved for the skill | `skills/dsp/`, through the pull request | Yes |

Nothing moves from kind 1 or 2 into 4 or 5: no disassembled routine, no coefficient set, no preset, no sample, no
table read out of a device. An algorithm inferred from a binary is never stated as a fact about that device. If the
relation between an image and an algorithm cannot be shown, that is recorded and the image is left.

## Firmware analysis

**None has been done, and no archive has been downloaded.** Before any is: the question it answers must be in
[targets.md](targets.md), the device's architecture must be documented, and the owner's answer to the provenance
question in the [tracker](README.md#open-questions) must allow it. Then, in this order and no further than needed:
digest and origin; format and size against the documented memory map; classification of regions; comparison of
revisions. Tools are judged before use against a processor's documented encoding; no tool is installed without
authorization.

**Owner's decision, 2026-12-14: no firmware is downloaded or examined at this stage.** A later proposal is decided
case by case and must name: the engineering question; why existing documentation is not enough; the image's
provenance and restrictions; the expected value; the tools and storage needed.

For the first group, no firmware analysis was required: studies 1, 3 and 4 rest on manuals and papers, and
study 2 can rest on the emulator's description.

## What is not done

No recreation of a device, no claim that an implementation of ours matches hardware, no measurement on a board
reported from a desktop, no archive fetched "in case".

## Storage

| | Figure | Basis |
|---|---|---|
| The whole archive, as listed | 858.9 MB in 1,238 files; largest single entries 126 MB and 54 MB | Sizes on the index page |
| Used so far, outside Git | About 9.3 MB of the 250 MB: the index page, twelve emulator source files, the code archive's source and three papers and datasheets, kept in the checkout's private, ignored state folder | Measured, 2026-12-14 |
| Used so far, in Git | About 0.8 MB of the 2 MB, this folder | Measured, 2026-12-14 |
| The project's storage budget | 10 GB by the default profile, 1.92 GB in use | `storage_guard.py preflight`, 2026-12-14 |

**Limits, approved by the owner on 2026-12-14 as initial budgets, not targets:**

- Research material outside Git: **250 MB** in total, in one registered scratch folder: manuals and papers, and
  firmware only as allowed above. No single download above 25 MB without asking; that excludes the two largest
  entries.
- Growth of the repository from this work: **2 MB**. No binary, no PDF, no downloaded page.
- No new toolchain, disassembler or emulator within these limits; each is a separate request.

Builds and experiment runs go through the storage guard. Generated data is regenerated by a script and not kept,
except compact results. A disposition report of everything outside Git closes the work.
