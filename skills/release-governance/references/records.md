# The records

## Contents
- [Where they live](#where-they-live)
- [Build classes](#build-classes)
- [Artifact manifest](#artifact-manifest)
- [Gates](#gates)
- [Release record](#release-record)
- [Results and evidence](#results-and-evidence)
- [Issues, limitations and waivers](#issues-limitations-and-waivers)
- [The decision](#the-decision)
- [What the checks prove](#what-the-checks-prove)

## Where they live

| Record | Kind | Default path | Written by |
|---|---|---|---|
| The gates | `release-gates` | `ops/gates.json`, committed | A person or an agent; the owner approves them by merging |
| The manifest of one build | `artifact-manifest` | `ops/releases/<label>/manifest.json` | `manifest`; never overwritten |
| The release record | `release` | `ops/releases/<label>/release.json` | `open`, `result`, `issue`, `waive`, `decide`, `authorize`, `outcome`, `reconcile` |
| The publication plan | `publication-plan` | `ops/releases/<label>/plan.json` | An agent, from the [template](publication.md#the-plan) |
| A rollback or withdrawal | `rollback-plan` | `ops/releases/<label>/rollback.json` | An agent, from the [template](publication.md#rollback-and-withdrawal) |

All are JSON, version 1, in the product's own repository. `<label>` is the candidate's label (`1.4.0-rc.2`) and names its
folder. Release records live in `ops/releases/<label>/` and nowhere else: that folder is the one lock and the one place where neighbours are found, so
the tool refuses a record elsewhere. Every JSON file under it is read, and an unreadable one blocks every plan. Where one repository holds several
products, start the labels with the product: two products cannot share a label. Paths are relative to the repository, with no symlink on them. Commit the records when they change: git is the history. Before a
product is public they belong in a private repository, or in an ignored folder with a backup: they hold prices and copy.

## Build classes

| Class | What it is | Needs | Never |
|---|---|---|---|
| `development` | Built to work on | Nothing. A manifest is optional | Given to anyone as a candidate |
| `audition` | Given to the owner or testers to judge | A manifest, so that "the build I liked" has a digest | Published, or promoted: rebuild it as a candidate |
| `release-candidate` | Could be released | A clean commit, pinned gates, the **final** bytes: signed, notarized, packaged | Rebuilt, re-signed or repackaged under the same label |
| Released | A candidate with a release decision | A decision on exactly the current state | A separate build |
| Published | A released candidate, at named destinations | An approved plan, and recorded outcomes | Assumed from the plan |

## Artifact manifest

`manifest` digests every subject (a file: SHA-256; a folder such as a bundle: `workspace-housekeeping`'s whole-tree digest,
which covers names, permission bits, contents and symlinks) and records:
- **`product_version`**, what customers see, apart from `version_label`, the candidate;
- **`source`**: `checkout` (HEAD of this clean checkout when the manifest was written: the tool did not watch the build), or
  `build-record` (`--commit` and the build's URL: what the build reported);
- **`build`**: builder, command, configuration, toolchain. **`dependencies`**: external inputs by digest;
- **`reproduction`**: `none`; `documented` (evidence of how to rebuild); `demonstrated` (a second build was compared: `compared` says
  what matched, for example "the unsigned payload", since signatures carry timestamps).

Its own SHA-256 is the candidate's identity. It is not a supply-chain attestation and must not be presented as one.

## Gates

```json
{"kind": "release-gates", "version": 1, "product": "synth-drive", "gates": [
  {"id": "tests", "kind": "technical", "criterion": "The whole suite passes on both platforms", "required": true, "waivable": false},
  {"id": "mac-notarization", "kind": "notarization", "criterion": "Accepted, ticket stapled", "required": true, "waivable": false,
   "subjects": ["mac"]}]}
```

Kinds: `technical`, `signing`, `notarization`, `installer`, `licensing`, `commercial`, `documentation`. One gate per platform where
results differ (`mac-installer`, `win-installer`). Without `subjects` a gate covers everything. At least one required technical gate.

**A sensible minimum for a paid plugin:** tests; host loading and state recall; listening acceptance; one signing gate per
platform; notarization; one installer gate per platform on a machine without the development tools; licensing (activation, offline, refund);
documentation matches the product. Make a gate `waivable` only where you would really ship without it.

**Licensing before signing.** Licensing is qualified on a build before the final signing run, and that run's record is evidence of the
candidate's licensing gate, with a short activation check of the candidate's own bytes.

## Release record

One per candidate. `results`, `issues`, `waivers`, `decisions` and `events` are only appended to, under one lock for all
release records of the checkout, and written atomically.

## Results and evidence

`result` binds a result to the current digests of the gate's subjects. To count as a pass, at every later check:
- the subjects still have those digests;
- every evidence file still has its recorded digest (links are recorded, not fetched);
- the label is VERIFIED (then with the saved output of the check), OBSERVED or REPORTED. INFERRED is not a pass;
- signing has `identity` and `timestamped`; notarization `submission` and `stapled` (say "not possible: zip" where it is); an installer
  `platform` and `environment` (what machine).

A failure stays. A pass after it needs `--reason`, and is shown to the owner with it. A run gate cannot become not-run.

## Issues, limitations and waivers

- `issue` records a defect or a limitation of **these bytes**: `blocker`, `major`, `minor`. A blocker stops the candidate. It cannot be fixed in
  bytes that do not change: it is `resolved` with evidence that it does not affect them, or waived. A lower severity later does not count.
- `waive` takes the owner's confirmation, `CONFIRM WAIVE <gate:id or issue:id> <code> UNTIL <expiry>`; `check` prints it, and the owner chooses the date. It covers **that**
  result or issue entry (by digest), **this** candidate, until then. A new result, a changed issue or another candidate ends it. A gate that is not `waivable` is never waived.
- A tracker reference (`--tracker`) says where the follow-up lives. There is no debt register here.

## The decision

`check` answers whether the candidate is qualified, lists what was waived, resolved or failed before, and prints the decision's confirmation,
`CONFIRM RELEASE <product version> <code>`. The code covers everything the decision rests on and every earlier decision, so words given before a stop do not decide
again. Any later result, issue or waiver unbinds the decision. `do-not-release` needs a reason and nobody's permission.

## What the checks prove

They prove that bytes, records and words match. They do not prove that a test tests the right thing, that evidence is truthful, that a
signature is trusted by a user's system, that a quotation was said, or that a destination shows what the plan says. Labels and observations
are the recorder's. An agent that edits the JSON or invents a quotation defeats the tool; git shows it.
