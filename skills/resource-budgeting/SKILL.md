---
name: resource-budgeting
description: Keep compute, storage, network, CI and inference spending visible and inside agreed budgets. Covers declared task budgets with soft and hard limits; a cumulative ledger shared across related operations and agent sessions; estimates with low and high values and their basis; measuring commands (elapsed and CPU time, disk growth) and stopping them at a hard wall-time limit; GitHub Actions spending estimated from job durations and a dated price list; hosted inference spending as reported; long-running job visibility; estimate versus actual with a reassessment factor; per-operation thresholds that make an operation R2; and explicit owner authorization before a budget is exceeded. Unknown consumption stays unknown, never zero. Use before launching long or paid compute, CI changes, paid API batches, large downloads or uploads, or anything adding persistent storage, when a job passes its estimate, or when asked what a task has cost. Not for disk cleanup or billing dashboards.
---

# Resource Budgeting

Lets an agent say, with numbers, what a task has consumed, what it is about to consume and whether that is inside
what the owner agreed, and makes it stop and ask before crossing a limit. It is advisory unless an executor enforces
it; `budget.py run` is one such executor, for local commands.

- The ledger, verdicts, unknowns and authorization: [references/ledger.md](references/ledger.md).
- Measuring, CI spending, inference spending and long-running jobs: [references/measuring.md](references/measuring.md).
- The shared risk, authorization and evidence rules: [references/operational-core.md](references/operational-core.md)
  (a generated copy; do not edit it).

## When to use it, and when not

Use it before launching compute that is long, paid or repeated (simulation sweeps, training, renders), changing CI
triggers or matrices, a paid API batch, a large download or upload, or anything that adds persistent storage; when a
job passes its estimate; and when the owner asks what a task has cost.

Do **not** use it for a command that takes seconds and costs nothing, for deleting files to free space
(`workspace-housekeeping`), or as a billing system: there is no dashboard, scheduler or provider routing here.

## Principles

1. **Estimate before, measure after.** Every consequential operation has a low and a high estimate with its basis (a
   pilot, a scaling assumption); decisions compare the **high** value, accumulated with what the task already used.
2. **Unknown is not zero.** A value nobody measured is recorded as unknown. The known sum is a lower bound, and a
   task with an unknown value in a limited dimension is never reported as within budget.
3. **Cumulative, across sessions.** Related operations share one ledger (by default, per branch), so splitting work
   into small runs or handing it to another session cannot circumvent a limit.
4. **Thresholds classify; they do not permit.** At or above the owner's per-operation threshold an operation is R2: it
   needs the owner's instruction or a verified standing authorization. Without a budget file, thresholds are unknown.
5. **Stop and ask before exceeding.** A task budget is raised only with an authorization reference, recorded as such;
   the tool never extends its own budget. The 1.25 overrun factor means reassess, never "allowed to pass a hard limit".
6. **Money, not minutes, for CI.** Billed minutes per runner type, priced from a dated price list, kept apart from
   elapsed time.

## The tool

```bash
B=skills/resource-budgeting/scripts/budget.py      # or this skill's installed scripts/ folder
python3 $B declare --limit cpu_hours=4 --limit api_usd=3 --hard wall_hours=6
python3 $B check --estimate cpu_hours=1:2 --basis "a 5-minute pilot of 1/20 of the sweep"
python3 $B run --estimate cpu_hours=1:2 --basis "pilot" --watch out/ --op <run id> -- python3 tools/sweep.py
python3 $B record --op inference --what "session inference" --set api_usd=1.84 --label REPORTED \
          --basis "provider usage page, 2026-11-28"
python3 $B ci --run 46182693483                    # GitHub Actions spending of one run, estimated
python3 $B ingest research/runs/<run id>.json      # a research-provenance manifest, counted once
python3 $B status                                  # per dimension: known, unknown, planned, limits, verdict
python3 $B status --handoff                        # lines for a handoff record's Budget section
```

| Verdict | Meaning | Exit |
|---|---|---|
| within | Every limited dimension is known and inside its limits | 0 |
| unknown | A limited or estimated dimension has unknown values, or a threshold is unknown | 1 |
| reassess | An operation passed the overrun factor times its high estimate | 1 |
| needs-authorization | The plan would pass a task budget or hard limit, or reaches a per-operation threshold | 3 |
| hard-stop | A hard limit is already reached | 4 |

The budget file is the owner's `ops/budget.json` (format `budget`); the ledger is private, in
`.agent-state/budget/`. `run` refuses to start on needs-authorization or hard-stop.

## Rules for the agent

- **Never declare or raise a limit at or above a threshold without the owner.** Record their words
  (`--owner-quote` with `--by`), or a standing cost-only entry you verified with
  `handoff.py verify-auth --aspect spend --cost-usd <amount> --purpose <task>` (`--standing` with `--by`).
- **Say what is unknown.** Report "at least USD 1.20, plus two runs whose cost is unknown", never "USD 1.20".
- **Do not mark an operation as consuming nothing** (`--none`) unless you know it: a script that calls a hosted API
  consumes inference.
- **A job you did not start** is observed, never stopped or restarted because the ledger shows it (`agent-handoff`).
- **Existing committed CI** is the project's normal cost; changing its triggers or matrix is estimated as an increment.

## Composition

- **`research-provenance`**: a run manifest records the run's own cost; `ingest` adds it to the ledger once, keyed by
  the run ID, keeping values `run` measured. When a run has a manifest, pass its run ID as `--op`, or the run is
  counted twice.
- **`agent-handoff`**: `verify-auth` verifies standing cost-only entries; `status --handoff` fills the Budget section;
  running jobs in the ledger carry process identities.
- **`development-coordination`**: shared checkouts and long-lived jobs follow its claims.
- **`workspace-housekeeping`**: what happens to the storage a task grew.

## Common mistakes

| Mistake | Correction |
|---|---|
| Recording an unmeasured cost as 0 | Record `unknown`; the sum is a lower bound |
| Splitting a sweep into small runs to stay under a threshold | One task ledger: the high estimates are summed |
| Raising the budget after passing it | Stop at needs-authorization; ask the owner; record their approval |
| Reporting elapsed CI minutes as cost | `ci` prices billed minutes per runner type from the dated list |
| Treating the 1.25 factor as headroom | It triggers reassessment; hard limits never move without the owner |
| Estimating from optimism | Give the basis: a pilot, a measured rate, a scaling assumption |
