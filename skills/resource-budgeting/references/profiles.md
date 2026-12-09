# Development profiles

Not every project needs the method of a circuit reconstruction. A project names its profile in `ops/storage.json`;
the profile sets its storage budget and says how much procedure is proportionate. When in doubt, take the lighter
one and add what a concrete risk calls for.

| Profile | For | Budget | Evidence | Acceptance |
|---|---|---:|---|---|
| `prototype` | Exploratory instruments, sketches, patches | 10 GB | Commit messages and a README. No run manifests, registers or frozen criteria | Playing it and listening |
| `audio-plugin` | Production plug-ins | 10 GB | Regression tests; provenance only for what a release claims | Release gates, host checks, and audition by the owner |
| `modular-instrument` | Complex modular instruments, many modules or voices | 20 GB | As `audio-plugin`, per module | As `audio-plugin`, plus patch-level listening |
| `circuit-research` | Circuit reconstruction and numerical DSP research | 50 GB | A register and run manifests for results that are cited; compact numerical evidence; a frozen reference | Criteria fixed before results; listening where the claim is musical |
| `web-desktop` | Web and desktop applications | 5 GB | Tests and CI | Tests, review |
| `maintenance` | Fixes to shipped products, and projects being retired | 10 GB | Tests for the fix; a retirement record when retiring | The fix verified; the retirement checklist |

## What each profile leaves out

- **`prototype`:** no research register, no qualification runs, no release manifests, no budget ledger. One build
  tree. When a prototype becomes a product, change the profile in one commit and adopt what the new one asks.
- **`audio-plugin`, `modular-instrument`:** no circuit-research protocol unless a release claim rests on a
  measurement. Listening is a legitimate acceptance method and is recorded as what it is: who listened, to which
  build, and what was decided.
- **`web-desktop`:** nothing audio-specific; release builds for other platforms come from CI.
- **`maintenance`:** no new research campaigns and no new persistent build trees.

## What no profile leaves out

- **Version control:** a branch, small commits, a draft pull request; nothing unreviewed is published.
- **Security:** no secrets in source, logs or prompts; no safeguard bypassed.
- **Real-time safety** wherever there is an audio thread: no allocation, lock or blocking call in it.
- **Testing** of the behaviour that changed.
- **Storage governance:** the budget, the preflight, cleanup at checkpoints and at the end of a session.
- **Handoffs** that say what is done, what is open and where things are.

Accuracy, real-time safety and acceptance criteria are never what a lighter profile saves on: it saves on records.
