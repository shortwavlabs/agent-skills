# The task ledger and its verdicts

## Contents
- [Files](#files)
- [Dimensions](#dimensions)
- [Operations](#operations)
- [Verdicts](#verdicts)
- [Unknown values](#unknown-values)
- [Declaring and raising a budget](#declaring-and-raising-a-budget)
- [Several sessions, one task](#several-sessions-one-task)
- [What it does not do](#what-it-does-not-do)

## Files

| File | Format | Where | Who writes it |
|---|---|---|---|
| The budget file | `budget` version 1 | `ops/budget.json`, committed (or `--budget`) | The owner: per-operation thresholds, the overrun factor, a dated CI price list |
| The task ledger | `ledger` version 1 | `.agent-state/budget/<task>.<digest>.json`, private, mode 0600 | `budget.py`, under a lock, atomically |

The task defaults to the current branch (as handoff records do); give `--task` for work that spans branches or has
no branch. An invalid budget file or ledger is reported and never trusted or rewritten.

## Dimensions

| Dimension | Unit | Measured by `run` | Otherwise |
|---|---|---|---|
| `wall_hours` | hours | yes | `record` |
| `cpu_hours` | hours | yes, the command's reaped child processes | `record` |
| `storage_gib` | GiB of persistent growth | yes, for `--watch` paths (allocated size; a decrease counts as 0) | `record` |
| `network_gib` | GiB transferred | no | `record` (a download's size, a provider's report) |
| `ci_usd` | USD | no | `ci`, or `record` |
| `api_usd` | USD of hosted inference | no | `record`, from the provider's usage report |
| `paid_gpu_usd` | USD | no | `record`; any paid GPU is R2 |

## Operations

Each operation has an ID (`--op`, or `op-N`; a run manifest's ID when ingested, so pass that ID to `run --op` for a
run with a manifest; `ci-<run>` for CI), what it is, its
status (planned, running, completed, failed, stopped), its estimate (low and high per dimension, with the basis), its
actuals, and an evidence label per actual value: VERIFIED when `run` measured it, OBSERVED when it was seen but may
be partial (a stopped process group), REPORTED when taken from a provider or a manifest, INFERRED when computed
(CI from durations and prices) or asserted (`--none`).

## Verdicts

Computed per dimension, then the worst wins:

1. **hard-stop:** the known sum already reaches the hard limit.
2. **needs-authorization:** known + planned (the high estimates of planned and running operations, plus the one being
   checked) would pass the hard limit or the task budget; or, for a new operation in a dimension without an
   authorized task budget, its high estimate reaches the owner's per-operation threshold.
3. **reassess:** an operation's actual passed the overrun factor (budget file; 1.25 by default, RFC 0001 D9) times
   its high estimate.
4. **unknown:** a limited or estimated dimension has unknown values, or no budget file gives the threshold.
5. **within:** otherwise.

## Unknown values

- An explicit `null` (`--set api_usd=unknown`) is unknown. A dimension missing from an operation means it does not
  apply to that operation.
- `run` records unknown for every dimension the task limits, or the operation estimates, that it cannot measure,
  unless the agent declares it does not apply (`--none api_usd`, recorded as INFERRED).
- The known sum is a lower bound: a hard limit trips on it; `within` needs no unknown value in that dimension.
- A dimension the task neither limits nor estimates does not affect the verdict: an unknown download size never makes
  a compute-only task "unknown".

## Declaring and raising a budget

`declare --limit DIM=N` sets the soft task budget, `--hard DIM=N` the hard limit; a budget never exceeds its hard
limit. An authorization reference is needed to raise any value already declared, and to declare a new positive value
at or above the per-operation threshold (or any positive value when there is no budget file):

- `--owner-quote "yes, up to 8 CPU hours" --by github:<owner>`: the owner's words in this session (an
  `owner-session` reference; another agent later reads it as unknown, per the core);
- `--standing ops/authorizations.json@<commit>#<id> --by github:<owner>`: a standing entry you have verified with
  `handoff.py verify-auth --aspect spend ...` first.

The reference is recorded with its structural status, which grants nothing by itself. Lowering a limit never needs
one. With an authorized task budget, operations inside it are not re-asked one by one.

## Several sessions, one task

Sessions on the same branch share the ledger: each write takes an exclusive lock on `<ledger>.lock` and replaces the
file atomically. A running operation records its process identity (host, boot, PID, start time); `status` reports
whether it is live, dead or unknown, so a later session sees a job another started, and leaves it alone.

## What it does not do

No billing APIs beyond reading a CI run's jobs, no dashboards, no scheduler, no provider routing, no cost database.
It enforces nothing outside `run`: an agent that bypasses the tool is not stopped by it.
