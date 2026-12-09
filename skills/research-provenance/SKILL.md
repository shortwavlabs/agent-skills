---
name: research-provenance
description: Keep research evidence trustworthy and reusable. Covers preserving original sources (schematics, datasheets, service manuals, measurements, netlists) with their identity, origin, revision and digest; classifying findings as measured, documented, inferred or hypothetical, separately from whether they were checked; recording negative results, rejected approaches, limitations and unresolved contradictions; run manifests written before a run (purpose, source commit, inputs and configuration by digest, frozen criteria, estimate, cost); lineage from findings to runs to sources; independent qualification evidence; and citing or reusing earlier research without treating it as authoritative. Use when collecting or relying on circuit evidence, when two sources disagree, before a run whose result may be cited, before changing acceptance criteria, when an experiment fails, or before citing or reusing a result. Not for routine edits, quick throwaway calculations or storage cleanup.
---

# Research Provenance

Makes research results traceable to the evidence they rest on, so that a later session, another agent or the owner
can tell what was measured, what was only documented, what was inferred and what is still a hypothesis, and can
reuse it safely.

- The register: sources, findings, classes, contradictions, reuse: [references/register.md](references/register.md).
- Run manifests, qualification, independence and amendments: [references/runs.md](references/runs.md).
- The five kinds of material, in-memory and streaming work, listening, what to keep, graders, retirement:
  [references/methodology.md](references/methodology.md).
- Worked circuit-research examples: [references/circuit-research.md](references/circuit-research.md).
- The shared risk, authorization and evidence rules: [references/operational-core.md](references/operational-core.md)
  (a generated copy; do not edit it).

## When to use it, and when not

Use it when a result may be cited, built on or qualified: collecting original circuit evidence, deciding between
disagreeing sources, running a simulation or measurement whose result matters, changing acceptance criteria,
recording a failed experiment, or reusing an earlier project's research.

Do **not** use it for a quick exploratory calculation nobody will cite, routine code edits, or deleting, moving or
compressing evidence (`workspace-housekeeping` decides that). A record nobody will read is overhead.

## Principles

1. **Preserve the original.** Register the source file itself, by digest, with where it came from and which revision
   it is. A summary or a redrawn schematic is a derived artifact, not the source.
2. **Class is not label.** A finding's class says what kind of basis it has: **measured** (a run, or a measurement
   source), **documented** (a source says so), **inferred** (reasoned from listed premises), **hypothetical** (not
   yet established). Its label (VERIFIED, OBSERVED, REPORTED, INFERRED, UNKNOWN) says whether the recording agent
   checked it. A documented finding can be VERIFIED (you read the source yourself) and still be wrong.
3. **Contradictions stay visible.** When sources disagree, record both findings and the contradiction. Never pick one
   silently; resolve it with evidence, or leave it open and say so.
4. **Negative results are results.** Failed runs keep their manifests. Rejected findings keep their reason. Nothing
   is deleted to make the record look cleaner.
5. **Write the manifest before the run.** Purpose, source commit, inputs and configuration by digest, criteria and an
   estimate are recorded before results exist, so they cannot be fitted to the results.
6. **Qualify independently.** A qualification run names the findings it decides, uses a clean, committed source, criteria
   frozen before the run, and held-out evidence that neither fed nor came from what it qualifies. A finding whose latest
   qualification did not pass is not accepted.
7. **Keep evidence, not every byte.** Classify outputs; a failed result's manifest and reason stay, its samples may not.
   Retiring an output needs a demonstrated regeneration, a verified backup or the owner's acceptance, and is recorded.
8. **Reuse is not authority.** Earlier research, including your own project's, reads as REPORTED until its sources
   and runs re-verify. A digest proves identity, not correctness.

## The tool

```bash
P=skills/research-provenance/scripts/provenance.py     # or this skill's installed scripts/ folder
python3 $P source add docs/schematic-1977.pdf --type schematic --title "Schematic, 1977" \
          --origin "owner's archive, scanned 2026-11" --revision "drawing dated 1977"
python3 $P finding add --class documented --basis S1 --label VERIFIED --statement "C12 is 0.047 uF"
python3 $P finding add --class documented --basis S2 --contradicts F1 --statement "C12 is 0.033 uF"
python3 $P run start --purpose exploratory --question "Where does the 1 kHz band peak?" --input S1 \
          --config spice/band.cir --tool "ngspice-47" --estimate wall_hours=0.01:0.05 --basis "pilot" \
          --slug band-sweep -- ngspice -b spice/band.cir
python3 $P run finish <run id> --status completed --verdict pass --output out/band.raw --cost wall_hours=0.02
python3 $P check                        # 0: valid; 1: problems; read-only
python3 $P cite F3                      # what F3 rests on now; 0 only if citable as it stands
```

| Command | Purpose | Exit status |
|---|---|---|
| `source add FILE --type T --title T --origin O [--revision R] [--no-copy]` | Register and preserve an original source (idempotent by digest) | 0 |
| `finding add / finding update` | Record or change a finding; class, status and basis rules are enforced | 0, or refused |
| `run start ... -- COMMAND` | Write the run manifest before the run; a qualification run is refused from a dirty source or with unfrozen criteria | 0, or refused |
| `run finish RUN --status S` | Complete the manifest: outputs by digest, verdict, cost (numbers or `unknown`) | 0 |
| `retire RUN PATH --basis B --evidence T --authorization T` | Record that an output is no longer kept; deletes nothing | 0, or refused |
| `check` | Form, preserved copies, class and basis rules, contradictions, evidence outputs, qualification and independence | 0 valid, 1 problems, 2 unreadable |
| `cite ID` | The basis chain with identities re-checked; reuse reads as REPORTED | 0 citable, 1 not |

The register defaults to `research/provenance.json` at the repository root, run manifests to `research/runs/`, and
preserved sources to `research/sources/<sha256>/`. The tool never runs the command, never stages or commits, and
never deletes.

## Rules for the agent

- **Sources the owner cannot redistribute** (copyrighted manuals, purchased datasheets) are never committed to a
  public repository. Keep the store ignored and backed up (`workspace-housekeeping`), or use `--no-copy` and record
  why.
- **Do not upgrade a class by rewording.** "The schematic says" is documented; "the board measures" is measured; "so
  the gain must be" is inferred, with its premises.
- **A hypothesis cannot be accepted.** When a run or source establishes it, record that as a new finding and
  supersede the hypothesis.
- **Changing frozen criteria is R3** (core): a committed amendment record citing the owner's approval (`--amendment`);
  earlier verdicts stand.
- **Records are meant to be committed:** no account names, no home-directory paths (refused, and reported by `check`).
- **A status and a verdict are the finishing agent's report:** this tool did not run the command. Finishing a
  qualification does re-check what `start` declared; drift makes it inconclusive, whatever is reported.
- **Spending:** a run's estimate and cost belong in its manifest. Whether it may run is `resource-budgeting`'s call;
  its ledger ingests the manifest once.

## Composition

- **`resource-budgeting`** classifies a run's estimate before launch, can execute and measure it
  (`budget.py run`), and ingests the manifest's cost into the task ledger.
- **`workspace-housekeeping`** decides preservation, backup and deletion of sources, outputs and frozen evidence.
- **`agent-handoff`** lists run manifests and the register under Artifacts; never restate them.
- **Domain skills** (`spice-circuit-modeling`, `circuit-to-dsp`, `bbd-modeling`) own their gates and methods; this skill
  records the evidence those gates consume.

## Common mistakes

| Mistake | Correction |
|---|---|
| Copying values from a redrawn schematic and citing it as the source | Register the original scan, and the redraw as derived |
| Picking the "more plausible" of two disagreeing schematics | Record both, mark the contradiction, resolve it with a measurement or leave it open |
| Deleting the manifest of a failed run | Keep it; record the negative result it supports |
| Qualifying a model against the data it was fitted to | Use held-out evidence; `check` reports runs that are not independent |
| Treating last year's research notes as established | `cite` them: REPORTED until their sources and runs re-verify |
| Keeping every trace of every variant | Stream the metrics; keep references, failures and windows |
| "It can be regenerated" because the script exists | Regenerate it, compare the digest, then retire it |
| Editing criteria after seeing results | Amendment record with the owner's approval; earlier verdicts stand |
| A manifest for a two-second scratch calculation | Not needed: nobody will cite it |
