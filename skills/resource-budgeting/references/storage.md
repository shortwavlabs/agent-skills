# Storage: accounting, enforcement and scratch

## Contents
- [What happened, and why this exists](#what-happened-and-why-this-exists)
- [Four quantities](#four-quantities)
- [The project record](#the-project-record)
- [Before launch](#before-launch)
- [While it runs](#while-it-runs)
- [When it stops](#when-it-stops)
- [External volumes](#external-volumes)
- [Shared locations](#shared-locations)
- [Scratch workspaces](#scratch-workspaces)
- [Already over a limit, and suspensions](#already-over-a-limit-and-suspensions)
- [Stopping rules for research](#stopping-rules-for-research)
- [Limitations](#limitations)

## What happened, and why this exists

An anonymized retrospective. The observations are **REPORTED** by the owner; this repository verified none of them.

**A long numerical research project filled its storage.** Reported causes: simulator working directories that a helper
never removed; cleanup errors that were suppressed; temporary directories that were not isolated because a private
environment variable was set while the tools used the standard one; full-rate traces kept for every variant; duplicate
regression artifacts; shared copy-on-write blocks counted several times; no aggregate limit and nothing watching while
experiments ran. The owner noticed first.

**The remediation then made claims its checks did not support:** manifest entries reported as unique files; an
incomplete enumeration reported as "unreferenced"; a missing search tool read as an empty result; abbreviated digests
missed; "no override" asserted while test hooks existed; a pipe that hid a failed deletion and let a dependent step
run; reproducibility asserted without a regeneration; summed elapsed time called CPU time.

**The lesson:** a claim was written from what a check was meant to show, not from what it established. The verification
rules are in the [operational core](operational-core.md#verification-integrity). What follows is the enforcement.

## Four quantities

| Quantity | Where | What it is not |
|---|---|---|
| **Observed growth** | `observed_growth`: the sum of increases between observations | The total ever written: what appeared and vanished between two looks is not in it, so it is a lower bound |
| **Occupancy** | `occupancy`: allocated bytes of everything registered, now | Recoverable space: clones share blocks, snapshots keep them |
| **Observed peak** | `observed_peak`: the highest occupancy seen of an operation's paths | The exact maximum |
| **Headroom** | free bytes of each affected volume | Yours: every other writer changes it |

Each inode counts once over all paths, so hard links and overlapping paths are not doubled. Symlinks are not followed.
Sparse files count what is allocated, and the logical size is kept beside it. Anything unreadable makes the result
unknown. `storage_gib` keeps its earlier meaning: an operation's net growth at its end, where a decrease counts as 0;
it is labelled OBSERVED. Ledgers written before these fields keep their meaning.

## The project record

One per primary checkout: `.agent-state/budget/project.json` (a `ledger` whose task is `project`). Every task of every
branch, session and authorized worktree of that checkout shares it, and no option, variable or file selects another.
Unrelated clones are not discovered: each has its own record, or none.

```bash
python3 $B project init --name synth-research
python3 $B project root research out                       # everything that holds project storage
python3 $B project limit retained_gib=40 min_free_gib=100 operation_growth_gib=5 scratch_gib=10 reassess_gib=30
python3 $B workspace add /Volumes/Fast/eq-cache --purpose "reference cache" --retention reference --state retained
python3 $B status
```

The numbers are examples. `budget.py` has no defaults of its own; the [storage guard](guard.md) applies default
budgets to every project, and a limit declared here takes their place.

| Limit | Stops or refuses when |
|---|---|
| `operation_growth_gib` | one operation's paths have grown by this much |
| `retained_gib` | everything registered would pass this |
| `scratch_gib` | diagnostic and disposable workspaces would pass this |
| `min_free_gib` | a volume it writes to would have less than this available |
| `reassess_gib` | (reassess only) occupancy reaches this |
| `safety_margin_gib` | added to every stop threshold |

Declaring or tightening a limit only restricts, so it is free. Relaxing one (a higher limit, a lower `min_free_gib` or
margin) needs the owner's words (`--owner-quote`, `--by`). A task that belonged to a project refuses to run when its
record is missing or invalid: a missing record is not an unlimited one.

**Reservations.** Checking and reserving happen under the project lock, so two cooperating sessions cannot take the same
remainder. A reservation is an operation's high estimate. It counts until the operation ends **and its process group is
established to be empty**: an executor ending does not establish that its processes have. One whose holder is dead or
unknown, or whose group was alive or unknown at the end, stays in `status` and counts until `settle`, which signals
nothing, refuses a live one always and an unknown one without the owner's words, and keeps the recorded result.

## Before launch

With any limit declared, `run` needs the paths the command writes to (`--write`, or `--scratch`), each under a
registered root or workspace, and a storage estimate with its basis (a pilot, a measured rate, a scaling model). It
measures occupancy (reusing a full measurement for up to an hour, plus what operations added since), headroom and the
paths' baseline, and refuses when a limit is or would be passed, or when **any** of those measurements is unavailable. An
occupancy that reuses an earlier measurement is reported as an estimate, with its time: what changed outside the tool
since is not in it.

## While it runs

- **Headroom** every 0.25 s: one system call per volume.
- **The written paths** at most every second, and less often the longer a scan takes (20 times its duration), so
  scanning stays near 5 % of the time. A fast fall in free space, or getting close, triggers a scan at once.
- **The stop threshold** is the limit, less the declared margin, less what the recent rate would add before the next
  look and through the termination grace. For growth it is never inside the operation's own reservation, which preflight
  showed to fit, so work that keeps to its estimate is not stopped by a prediction. Headroom has no such floor. The
  limit and the threshold are recorded separately.
- **The monitor measures itself:** CPU, block I/O, checks, scans, entries and scan time, in the operation's record.

## When it stops

The executor stops **its own process group** (SIGTERM, then SIGKILL after 0.5 s), including children that ignore
SIGTERM or outlive their parent. When the process listing fails, the group is recorded as unknown, never as empty, and it
is still killed while the group's ID is certain to be ours. It records the reason, the measurements, the overshoot and the reaction time, settles
the operation and its reservation, keeps partial output, and never restarts.

| Exit | Reason |
|---|---|
| 124 | wall time |
| 125 | `operation_growth`, `retained`, `scratch`, `headroom`, `monitoring unavailable`, `volume lost`, `suspended`, or judged so at the end |
| 130 | the executor was interrupted; the operation was stopped and settled |

**A command that ends on its own is judged too.** Its final measurements and the highest ones observed are compared with
every applicable limit, on every volume it wrote to, scratch included. Passing one, or an end that cannot be measured, or a
process group not established to be empty, is `violated` or `unknown`: the operation is `failed`, `run` returns 125, its
scratch is kept, and the command's own exit status stays beside it. Allocation that came and went between two
observations is in neither, so `within` means that nothing observed passed a limit.

If the executor itself is killed, its command continues **unmonitored**: `status` says so, and the reservation stays.

## External volumes

A registered location is **local** (in the checkout's own mount) or **external**. Registering an external one records the identity of its filesystem (the
identifier the system gives it), its mount point, and which part of the filesystem is mounted there when that is not all of it. Where the system gives no
identifier, `--marker` writes a file with a random one there, only with the owner's words; it counts only on a mounted volume, and is the weaker identity.

Which filesystem it is and how it is mounted are two questions. **Which mount a path leads into is asked of the system** (macOS: the volume's mount point;
Linux: the mount of the open path, in the process's mount table), by read-only calls. Device numbers do not answer it: a directory mounted again elsewhere
keeps the number of its filesystem. Where the system does not say exactly one mount, the location is unverifiable. A location is checked **as it was
registered**: where its path leads now is no evidence for it, on the same volume either.

| State | When | Then |
|---|---|---|
| verified | the recorded volume is mounted there now | a folder that does not exist yet is legitimately absent |
| absent | its mount point is gone | unknown: refuse |
| wrong | another volume or part of one, or an ordinary folder, at the mount point; anything mounted in between; a redirected path | unknown: refuse |
| unverifiable | the identity or the mount cannot be read, or is not exactly one; an external or redirected location registered before identities | unknown: refuse |

Unknown is not empty: nothing is measured, no free space is read (never from a parent on another volume), nothing is created, reserved or started. The volume
is asked again before the first and after the last reading (sizes, then free space) of the preflight, of every look and of the end, and just before the start. What
was read before a failed check is neither kept nor judged. When it is lost, the command's process group is stopped (125, `volume lost`); nothing is retried, recreated,
moved or remounted; the final values are unknown and the verdict is never `within`, whatever the command's own exit status, which is recorded beside it. What is on a
disconnected volume is **not claimed to be preserved**. Between two checks a change, or a write to the wrong place, is not prevented, and one that is undone is not seen.

The reservation stays until `settle`. An operation keeps the volumes **it began on** (`guarded`); those must be verified again, or the owner settles it. What was
registered at the same path since settles nothing. An earlier operation with a recorded volume loss and no such record needs the owner's words; an earlier
interrupted one without it keeps the rules for its processes only. Live processes are never settled.

A `--write` path where volumes are mounted by convention (`/Volumes`, `/media`, `/run/media`, `/mnt`) with nothing mounted there **refuses, registered or not, with or
without limits**. Other unregistered paths of a task without limits are not checked: ordinary work needs no registration.

While any registered volume is not verified, occupancy is unknown, so work under limits waits for it. Earlier records stay readable, unchanged.
Local ones work; an external one refuses until it is registered again, with the owner's words (`project root PATH --owner-quote ... --by ...`), as does
replacing a recorded identity. Not told apart: an exact clone of a disk; an earlier record of a custom mount point whose folder is on the checkout's volume; on
macOS, a mount of a part of a filesystem. Not covered: what is mounted **below** a registered private location (measured with it; only scratch removal refuses it), what is
mounted over the checkout itself, a path that reaches a redirected location only through another link and ends outside every registered one (it counts as
unregistered), and an undeclared or unwrapped write.

## Shared locations

A folder that others use too (a package store, a compiler cache, models) is registered as shared, not as a root. Measured storage, observed growth, the budget charge and what this project caused are four quantities;
`workspace-housekeeping` explains them, the rules for overlaps, and what nothing prevents (its reference on shared and external storage). What the tool does:

```bash
python3 $B project shared ~/.cache/example --role dependencies --owner-quote "share it" --by github:owner     # always the owner's words
python3 $B run --estimate storage_gib=0:2 --basis "lock file sizes" --write ~/.cache/example --write out -- make deps
python3 $B project measure                                     # an observation, and the four quantities of each location
python3 $B project shared ~/.cache/example --rebase "the cache was emptied" --owner-quote "..." --by github:owner      # [--charge GIB]
```

- **Registration** records the resolved path, its device and inode, its volume, the owner's words and a **baseline, charged to nobody**. It needs a complete measurement and allows no change there. Refused: around a private
  location (and then a private one in it), around the checkout, in `.agent-state`, while an operation may be at work. Another name of a registered one is that entry. No command unregisters one or turns a root into one.
- **Readings** stay on the location's own mount, entry by entry (a warm walk took 3 to 5 times as long on one Mac), and follow no link. Something mounted in it, a folder or a file, that is not registered makes it unknown: unmount it or register it. Met before the start, it refuses every operation that declares the location, also without limits; what merely cannot be read is recorded as unknown there.
- **Observations** happen under the project lock, when an operation that declared it begins and ends, and at `project measure`. Growth since the last one is charged if such an operation was at work, and unattributed if not; shrinkage is recorded.
  Operations that overlap share these intervals, so the project is charged once. Each record keeps all it saw (`increase`: the highest observed above its start), `overlaps`, what its two observations added to the charge (`charge_added`), and
  `causal_contribution: unknown`.
- **An operation declares** the innermost shared location that holds a `--write` path, whole, and every one that a path holds, by its registered name (another one is refused). Its `baseline`, `end` and `logical_end` are then its private paths only, without
  `observed_peak` and `observed_growth`. `combined_growth` (at its end; a task's `storage_gib`) and `combined_peak` (the highest seen; `operation_growth_gib`) are the largest growth of everything declared together, each inode once, or of any
  part alone, so that one shrinking hides no other's. Neither is the charge, which can be larger or smaller. No size that mixes a shared location with private storage is recorded.
- **Limits:** `retained_gib` meets private occupancy plus the accumulated charge. **At its end**, after the observations and under the same lock, every limited operation of the project is judged by that sum as it is then, another one's charge included:
  passed is `violated`, not established `unknown`, whatever its exit status. It stands on every registered private volume, an estimate too: where one is not verified, it is not established. An estimate is measured before it refuses, and one older than an hour always. Meanwhile the monitor projects what would be charged: that can stop it, and is no charge or verdict.
  What is charged under a reservation is taken off it (`reserved_charged`: the ending operation's first, then the oldest at work), whoever wrote. Scratch limits meet private growth only.
- **Unknown:** an end that was not measured, a volume or directory lost or replaced, an interrupted operation. The interval is listed unless another operation's covers it, and no later measurement fills it in. With `retained_gib` declared, `run` then
  refuses (1) until the owner re-bases; with `reassess_gib` alone it is a `reassess` note. The charge, the baseline and the reservation stay. The device number is evidence, and is not compared: it can change when a volume is mounted again.
- **Re-basing** takes a new baseline, keeps the charge unless `--charge` states another, clears the unknown intervals, and keeps what was before (`rebased`).
- **Volumes** are checked as above, for the location and for what is carved out of it. One that is absent blocks the operations that declare it, and inside a private location all work under limits, whose occupancy is then unknown. Other work goes on.
- **Versions:** an earlier runtime keeps these fields and enforces none: a shared location in a private root is private to it (newer ones reuse that measurement for up to an hour), it charges nothing, runs past a charge, and lists a protected class. Mixing
  them on one project is not qualified: pin one revision for all agents. Earlier records are read unchanged.

**Not covered:** another checkout, user, daemon or unwrapped command; a limit over several projects; an undeclared shared location; what comes and goes between two observations (its peak is in the operation's own record, if a look saw it); a second mount of a folder *inside* a
shared location. Large locations are walked at each look, and under the project lock when an operation begins and ends. `storage_class` is a statement: it keeps a workspace from being a candidate, and makes nothing one.

## Scratch workspaces

`run --scratch` creates a marked directory the run owns (`.agent-state/scratch/<id>/`), gives the command its own
`TMPDIR`, `TMP` and `TEMP` there (and `BUDGET_SCRATCH` for its work), and registers it. Setting a variable proves
nothing: the record says whether the command actually used the directory, and how many new entries appeared in the
default temporary directory meanwhile (unattributed: other processes use it too). A tool that ignores these variables
needs its own option; an unused scratch directory means isolation was **not demonstrated**. The default path is long:
tools that put sockets there may need a shorter one.

Other workspaces are registered with `workspace add`: purpose, owning task, retention class, expected size, what they
depend on, and an identity a later session verifies before reusing them. Prefer a minimal environment and read-only
references to a copy of a research tree. Worktrees and clones still need the owner's explicit authorization.

**Eligibility is not authorization.** `workspace candidates` lists only a run's own scratch, established as such: its record, its marker, the recorded directory (device and inode) directly in the scratch folder, its volume; completed, or with its removal interrupted; with no live or unknown holder, no
dependency, no record referencing it (an unreadable record protects everything), and no repository in it. Age decides nothing. Every other registered workspace is shown by `status` with its reason: what nobody classified is unknown, and a registration, a retention or a recorded class 5, 6 or 7 establishes
nothing (`workspace-housekeeping`: classify, then its manifest). Deletion belongs to
`workspace-housekeeping`. The one exception is a run's own disposable scratch, with the owner's words given to that very
command and for that removal (`run --remove-scratch --cleanup-quote`, or `workspace cleanup --owner-quote`, with `--by`;
words that let an operation reach a threshold do not remove anything, and the reverse): after a command that ended within its
limits, whatever its exit status, exactly that directory is removed, once its marker, device, inode, dependencies and use
are verified. A stopped or failed-verdict operation keeps its scratch. Persistent outputs belong elsewhere (`--write`).
The free space before and after is recorded.

**Dependency coverage is declared, or there is no automatic cleanup.** `project registers PATH...` (or `--none`) states
which provenance registers apply; dropping one needs the owner. Every declared register and every run manifest it lists
must be valid, and a git search of the checkout must find no undeclared one. A reference protects the directory when it
points to it, to anything in it, or to something that contains it, as a source, an input, a configuration, an output, the
criteria or an amendment; so does any record or handoff naming it, another workspace that depends on it, and the content
of a source kept by digest only. Records elsewhere (ignored files, other checkouts) are known only if declared.

**No registration or retention overrides evidence**, in the listing or the removal. Not eligible is what git tracks: files in the index (staged or committed) or the last commit of any repository that the workspace lies in, in this checkout or elsewhere; what is a repository itself, which is not asked; what
a handoff or another record read here names by path, relative to the checkout or in full, whatever the case: itself, something in it, or a folder that contains it below the checkout or a registered root; and what holds, or lies in, a registered location kept as original,
qualification, or of class 1 to 4 or 8 (a class on the whole checkout excepted). Unreadable, or a folder of handoffs that is a link: not established. A scratch that holds a repository (`.git`, `.hg`, `.svn` or `.jj`, a folder or a file, at any depth, or a bare one's `HEAD`, `objects` and `refs`) is not
eligible, whatever its state: nothing in it is asked, followed or run, so a fetched dependency protects it too. **Not asked:** other branches and history, other checkouts, a path by another name (a link, a
variable). It reports too much rather than too little: an old handoff that names a path keeps protecting it.

**Release records protect before any retention or words.** Listing and removal ask the same: every valid record of `release-governance` (manifests of any class, releases, plans), what it names (subjects, gates, evidence, copy, assets), the records it
needs, followed, and what it knows by digest only (dependencies, and what is gone from its path), compared with the scratch's files and folders. Read: `ops/releases`, every JSON file there being a record or named by one; manifests and plans anywhere in the
checkout (JSON files, ignored ones too; files of any name that git does not ignore); the scratch itself; the tips of all refs, where only files named `*.json` are looked at (a manifest of another name is found in the checkout, and not at another tip), and nothing is followed. Missing, changed, invalid, unreadable, a link there, or a `git` complaint: coverage is not established, and nothing is
eligible (an example record in a checkout is a record). The removal asks again after the in-use check, holding `release.py`'s lock: there is none to hold only where `ops/releases` is established not to exist, and what cannot be opened or locked refuses. **Not seen:** ignored files of other names outside the scratch, history that no ref holds, other checkouts, nested
repositories, a changed file by its old digest. **Not excluded:** `release.py manifest` and `open` take no lock, so a record made after the last question. During controlled adoption, making a release record and removing scratch at the same time is not permitted: one after the other, under one claim. A failure is recorded (`cleanup-failed`, with
what is left), returned as a failure, and can be resumed once its cause is fixed. Nothing is chmod-ed or forced. An
interruption just before the last step leaves an empty directory without its marker: the recorded device and inode, and
the recorded interruption, identify it; anything inside it refuses.

## Already over a limit, and suspensions

- **`remediation-required`:** occupancy already exceeds a limit, newly declared or not. `run` refuses. Nothing is deleted,
  and there is no way to re-baseline: occupancy is absolute. Remediate through housekeeping, or ask the owner.
- **`suspended`:** `project suspend --reason ... --by ...` is free for anyone; only the owner's words resume. It stops every
  task and session of the checkout, shows in every handoff, and does not end because some cleanup or job did. A running
operation notices it within about a second and is stopped; a limit tightened meanwhile applies to it too.

## Stopping rules for research

Before a substantial phase, write down (in the handoff record or the research plan): the decision it supports, its
deliverables and estimate, and what would make you expand, stop or reassess. There are no universal iteration counts.
When attempts keep failing, or cost more than planned, stop: keep the evidence, say what is established, name the open
question, estimate one more iteration, offer alternatives, and ask. Do not start another candidate on your own. Being
inside the budget of each single run is not a reason to continue.

## Limitations

- `status` and `workspace candidates` ask git, the records and the contents of eligible scratch each time: on a large checkout with many refs, workspaces or handoffs that can be slow (not measured there; a search past 60 s is "not established"). It is routine
  reporting; the same questions before a removal decide, and are asked anew.
- Polling is an operational stop, not a quota and not a security boundary. A burst between two looks overshoots; the
  overshoot is recorded, and tests show one.
- Only the process group is stopped. A process that leaves it (a daemon, another session) is not.
- Writes to undeclared paths are seen only through falling free space, and only against `min_free_gib`.
- Sessions that do not use the tool, and unregistered clones, reserve nothing and are stopped by nothing.
- A warm scan of small files is fast; a cold or networked tree is slower, and scans adapt by becoming rarer.
- A command that forks and exits leaves its group to be stopped at its end under limits, and only reported without them.
- Removing scratch needs the in-use check to establish CLEAR. A host that cannot inspect every process of the owner (a
  hosted Linux CI runner, when tested) answers UNKNOWN, so removal is refused there and the scratch stays registered.
- Windows is untested: no file lock, no process groups, no allocated size, no volume identity, no mount table. Network filesystems give no identity either.
- A platform whose mounts are not known (neither macOS nor Linux with `/proc`) verifies no registered location, local ones included.
- External volumes were tested with a stand-in, the Linux mount table as text, and the identity and mount queries on mounted local volumes of macOS and Linux. No disk was mounted or unplugged.
