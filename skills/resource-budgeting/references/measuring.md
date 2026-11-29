# Measuring consumption

## Contents
- [Local commands](#local-commands)
- [Hard stops](#hard-stops)
- [GitHub Actions](#github-actions)
- [Hosted inference](#hosted-inference)
- [Network transfer and storage](#network-transfer-and-storage)
- [Long-running jobs](#long-running-jobs)
- [Estimates](#estimates)
- [CI hygiene](#ci-hygiene)

## Local commands

`budget.py run [--op ID] [--estimate ...] [--write PATH]... -- COMMAND` records the operation as running (with the
process identity), runs the command in its own process group, and records:
- `wall_hours`: monotonic elapsed time (VERIFIED);
- `cpu_hours`: user and system time of reaped child processes (OBSERVED): it includes the executor's own few process
  listings and misses processes that detach;
- `storage_gib`: net growth of the allocated size of the written paths, when given (OBSERVED; see
  [storage](storage.md)).

The command's exit status is returned; the operation is completed (0), failed (other) or stopped (124 wall time, 125
storage, headroom or lost monitoring, 130 interrupted).

## Hard stops

`run` stops the command's whole process group, including children that ignore SIGTERM or outlive their parent, when its
wall reservation or `--max-wall-hours` runs out (SIGTERM, then SIGKILL after 5 s), and under project storage limits as
described in [storage](storage.md). CPU and spending limits are checked before and after, not during.

## GitHub Actions

`budget.py ci --run ID [--repo OWNER/NAME]` reads the jobs of every attempt (`.../jobs?filter=all`; an attempt whose jobs
are not listed is unknown, not free), the number of attempts and the
repository's visibility, then:
- rounds each job's duration up to the minute, by runner type (standard `ubuntu-*`, `windows-*`, `macos-*` labels);
- prices billed minutes from the budget file's dated `prices`, or 0 for a public repository when the price list says
  standard runners are free there;
- reports unknown for unfinished jobs, larger or unlabelled runners, a missing price list or runner price, more than
  100 jobs, or an unreachable host;
- counts self-hosted minutes separately, as not billed by GitHub (the machine's own cost is not counted).

The result is INFERRED: an estimate from durations and a price list, not a bill. GitHub's "Get workflow run usage"
endpoint is closing down and is not used. macOS minutes cost about ten times Linux minutes: estimate a workflow change
before making it.

## Hosted inference

No portable API reports an agent session's inference cost. Record it from the provider's usage report or console
(`record --set api_usd=1.84 --label REPORTED --basis "<where it was read, when>"`). If nobody can read it, record
`unknown`: the task then reports a lower bound.

## Network transfer and storage

Network transfer is recorded when known: a download's size, an upload's size, a provider's report. Persistent storage
growth is measured with `--write` for the directories a command writes, or recorded. Retention and cleanup of that
storage belong to `workspace-housekeeping`.

## Long-running jobs

A running operation carries the process identity of its command. `status` lists planned and running operations with
their liveness (live, dead, or unknown, for example on another host). If `budget.py` itself was interrupted, the
operation stays running in the ledger: `status` shows whether its process is gone or continues UNMONITORED. Settle it
only when both are gone, and do not restart it unasked.

## Estimates

Give each estimate a low and a high value and its basis:
- a pilot (a small slice of the real work, measured with `run`);
- a measured rate scaled by a stated factor;
- a previous identical run (`research-provenance` manifests are a good source).

Decisions use the high value. When the actual passes the overrun factor times the high value, `status` says
reassess: re-estimate the rest before continuing.

## CI hygiene

Before adding or changing CI:
- concurrency groups that cancel superseded runs;
- path filters, so documentation changes do not run builds;
- caching of dependencies and toolchains;
- the smallest matrix that answers the question; macOS and Windows jobs only where the platform matters;
- `workflow_dispatch` for expensive or signed jobs, rather than every push.
