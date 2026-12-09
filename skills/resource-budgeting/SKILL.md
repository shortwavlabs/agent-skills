---
name: resource-budgeting
description: Keep compute, storage, network, CI and inference spending visible and inside agreed budgets, and stop work before it fills a disk. Covers task budgets; a project storage budget shared by every branch and session of a checkout; reservations; live monitoring of free space and growth that stops the command it runs; headroom minimums; bounded scratch workspaces with verified cleanup; remediation and owner suspensions; estimates with a basis; measured elapsed and CPU time; GitHub Actions spending from job durations and a dated price list; reported inference spending; long-running jobs; reassessment; and the owner's approval before a limit is raised. Unknown stays unknown, never zero. Use before long, paid or storage-heavy work (simulation sweeps, renders, training, verification sandboxes), CI changes, paid API batches or large transfers, when a job passes its estimate, when disk space falls, or when asked what a task has cost. Not for deleting files or billing dashboards.
---

# Resource Budgeting

Lets an agent say, with numbers, what a task has consumed, what it is about to consume and whether that is inside
what the owner agreed, and makes it stop and ask before crossing a limit. It is advisory unless an executor enforces
it; `budget.py run` is one such executor, for local commands. **The owner must not be the resource monitoring system.**

- The storage guard: default budgets, preflight, live monitoring, session cleanup: [references/guard.md](references/guard.md).
- Development profiles, and what each asks for: [references/profiles.md](references/profiles.md).
- Storage for accounted work: the project record, reservations, shared locations, scratch, suspensions: [references/storage.md](references/storage.md).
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
4. **Limits restrict; they never permit.** At or above the owner's per-operation threshold, counted over the task's
   related operations, work is R2. What permits it is the owner's words, given with that command, in the session that
   heard them. A recorded quotation is history: it permits nothing later, for anyone.
   Without a budget file, thresholds are unknown.
5. **Restrictions are free; relaxations need the owner.** That holds for every limit, minimum, suspension and cleanup
   policy. The 1.25 overrun factor means reassess, never "allowed to pass a hard limit".
6. **Watch while it runs, and judge at the end.** Storage-heavy work declares what it writes and is monitored; it stops near its threshold, when
   headroom falls, or when it can no longer be measured. Its final measurements are judged too: a command that exits 0
   past a limit, or whose end cannot be measured, is not a success. Polling is not a quota: overshoot is recorded.
7. **A limit violation is not permission to delete.** Eligibility, authorization and deletion are three things.
8. **Money, not minutes, for CI.** Billed minutes per runner type, priced from a dated price list, kept apart from
   elapsed time.

## Storage first: the guard

Every project has a storage budget from the start, by its [profile](references/profiles.md), and the workstation a
minimum of free space. `storage_guard.py` checks them before work, watches while a command runs, and cleans up a
session's own temporary files afterwards. Routine building and testing inside the budget needs no estimate, ledger or
question.

```bash
G=skills/resource-budgeting/scripts/storage_guard.py      # or this skill's installed scripts/ folder
python3 $G preflight                                      # before storage-heavy work: 0 within, 2 unknown, 3 refused
python3 $G run -- cmake --build build                     # checked, watched, stopped at the budget; 124 if the end is over
python3 $G session start                                  # a marked scratch folder: put temporary files there
python3 $G clean --session <id> --disposable              # at checkpoints and at the end: no approval needed
python3 $G scan                                           # build trees, worktrees, unique-looking files in them
```

A refusal means the budget is or would be exceeded: clean what is classified disposable, and if the work really needs
more, the owner authorizes a committed, justified override (`authorize`): a commit alone raises nothing. Run builds,
installs, simulations and renders under `run`, not after a preflight. Passing a budget is never routine. Details, the three measured figures
and what is not enforced: [the guard](references/guard.md).

## The tool

`budget.py` is for work that needs accounting: an estimate with a basis, a ledger, shared-location charges.

```bash
B=skills/resource-budgeting/scripts/budget.py      # or this skill's installed scripts/ folder
python3 $B declare --limit cpu_hours=4 --limit api_usd=3 --hard wall_hours=6
python3 $B check --estimate cpu_hours=1:2 --basis "a 5-minute pilot of 1/20 of the sweep"
python3 $B project init --name synth-research && python3 $B project root research out
python3 $B project limit retained_gib=40 min_free_gib=100 operation_growth_gib=5       # example values: the owner decides
python3 $B project shared ~/.cache/example --owner-quote "..." --by ...      # others use it too: growth is charged, its size is not
python3 $B run --estimate storage_gib=1:3 --basis "pilot: 60 MB per case, 40 cases" --write out --scratch \
          --op <run id> -- python3 tools/sweep.py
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
| needs-authorization | The plan would pass a limit, or related operations reach a per-operation threshold | 3 |
| hard-stop | A hard limit is already reached, or headroom is already below its minimum | 4 |
| remediation-required | Registered storage already exceeds a project limit; nothing is deleted or re-baselined | 4 |
| suspended | The owner (or anyone protecting the project) stopped it; only the owner resumes | 4 |

`run` refuses on 3 and 4, and on 1 when a value it needs is unknown. Running: 124 wall time; 125 storage, headroom, lost
monitoring, a lost volume, a suspension, or a limit found passed (or unestablished) at the end; 130 interrupted. The command's own exit
status is recorded apart (`exit_code`, `resource_verdict`). The budget file is the owner's `ops/budget.json`; ledgers are private, in
`.agent-state/budget/`. No option or environment variable selects other files or measurements.

## Rules for the agent

- **Never quote the owner without their words.** `--owner-quote` records what the owner said in this session; the tool
  cannot verify it, it counts for that command only, and another session asks again. A standing cost-only entry is verified with
  `handoff.py verify-auth --aspect spend ...` at the moment of use; it is never counted here.
- **Estimate storage from something:** a pilot, a measured rate, a comparable run. Elapsed time, summed durations, CPU
  time and parallel time are four different numbers.
- **Do not work around a refusal** (another task name, an undeclared path, running the command outside the tool).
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
- **`workspace-housekeeping`**: what happens to the storage a task grew; it owns every deletion and the one script that
  removes a run's own scratch.

## Common mistakes

| Mistake | Correction |
|---|---|
| Recording an unmeasured cost as 0 | Record `unknown`; the sum is a lower bound |
| Splitting a sweep into small runs to stay under a threshold | One task ledger: the high estimates are summed |
| Raising the budget after passing it | Stop at needs-authorization; ask the owner; record their approval |
| Reporting elapsed CI minutes as cost | `ci` prices billed minutes per runner type from the dated list |
| Treating the 1.25 factor as headroom | It triggers reassessment; hard limits never move without the owner |
| Deleting files because a limit was passed | `remediation-required`: housekeeping and the owner decide |
| "TMPDIR is set, so it is isolated" | Read whether the scratch directory was used |
| Calling an observed peak the maximum | It is the highest of the samples |
| Calling a shared location's charge what the project added | It is a number to apply limits with; what the project caused is unknown |
| Estimating from optimism | Give the basis: a pilot, a measured rate, a scaling assumption |
