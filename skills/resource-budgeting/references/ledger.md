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
actuals, and an evidence label per actual value: VERIFIED when `run` measured it (elapsed time), OBSERVED when it
was seen but includes or misses something (CPU time, which includes the executor's own process listings and misses
detached processes; storage), REPORTED when taken from a provider or a manifest, INFERRED when computed
(CI from durations and prices) or asserted (`--none`).

## Verdicts

Project storage verdicts (`remediation-required`, `suspended`, and storage limits) are in [storage](storage.md). Task
verdicts are computed per dimension, then the worst wins:

1. **hard-stop:** the known sum already reaches the hard limit.
2. **needs-authorization:** known + planned (the high estimates of planned and running operations, plus the one being
   checked) would pass the hard limit or the task budget; or that total, over the task's related operations, reaches
   the owner's per-operation threshold and the owner's words were not given with this command.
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
limit. Declaring or lowering a value only restricts, so it is free, and it permits nothing. Raising a declared value
needs the owner's words, and so does reaching a threshold:

- `--owner-quote "yes, up to 8 CPU hours" --by github:<owner>`: the owner's words in this session (an
  `owner-session` reference). On `declare` it allows that raise; on `run` (`--owner-quote --by`) it lets that one operation
  reach a threshold, and passes no limit. It is recorded as history and never counted again: not later, not by another
  session, not by the same one. The tool cannot verify a quotation: an agent that invents one defeats it;
- `--standing ops/authorizations.json@<commit>#<id> --by github:<owner>`: recorded, and never counted here: only
  `handoff.py verify-auth --aspect spend ...` verifies a standing entry, at the moment of use.

A raised limit stays raised, and permits nothing by itself. The session that heard the owner states the words with each
operation they cover; any other session asks the owner again.

## Several sessions, one task

Sessions on the same branch share the ledger: each write takes an exclusive lock on `<ledger>.lock` and replaces the
file atomically. Under a hard wall, CPU or storage limit an operation needs an estimate: its high value is its
reservation and, for wall time, its cap, so concurrent runs cannot together pass the limit. Unknown use in a
hard-limited dimension refuses the next run. A running operation records its executor's and its process's identity
(host, boot, PID, start time); `status` says live, dead, unknown or UNMONITORED (the executor is gone, the process is
not), so a later session sees a job another started and leaves it alone. `settle` closes one only when both are
provably gone and its process group is established to be empty, an unknown one only with the owner's words, and a live
one never; what it consumed stays unknown. `record` never changes a measured value. The same value again changes
nothing, neither its label nor its basis. Anything else already known changes only with `--correct REASON`, and the value,
label and basis it had are kept. A conflicting run manifest, or a CI reading that is lower or fails, is kept as history
and not adopted.

## What it does not do

No billing APIs beyond reading a CI run's jobs, no dashboards, no scheduler, no provider routing, no cost database.
It enforces nothing outside `run`: an agent that bypasses the tool is not stopped by it. The ledgers are files the
agent's account can write: they make circumvention visible, they do not prevent it.
