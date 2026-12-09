# The storage guard

Storage is an engineering constraint like CPU time or numerical accuracy: it has a budget, the budget is checked by a
program, and work that would pass it does not start. `scripts/storage_guard.py` is that program. It needs no set-up:
without any file it applies the defaults below.

## Contents
- [Budgets](#budgets)
- [The project file](#the-project-file)
- [Commands](#commands)
- [What is measured](#what-is-measured)
- [Sessions and cleanup](#sessions-and-cleanup)
- [Concurrent sessions](#concurrent-sessions)
- [With `budget.py`](#with-budgetpy)
- [What it does not enforce](#what-it-does-not-enforce)

## Budgets

Sizes are decimal: 1 GB is 10^9 bytes, 1 TB is 10^12.

| Resource | Default | Changed in |
|---|---:|---|
| Minimum free space of the workstation | 3 TB | The machine file, or an authorized project override |
| A project, by [profile](profiles.md): `web-desktop` | 5 GB | The project file |
| `audio-plugin`, `prototype`, `maintenance` | 10 GB | The project file |
| `modular-instrument` | 20 GB | The project file |
| `circuit-research` | 50 GB | The project file |
| Temporary artifacts of one agent session | 5 GB | The machine file, or an authorized project override |
| Shared dependency and build caches | 30 GB | The machine file |
| Build trees kept per project | 3 | The project file |

These are starting values, not universal limits. A project without a file gets the `audio-plugin` profile and a note
that says so. The machine file is `storage.json` in the folder of the owner-installed trust policy
(`/Library/Application Support/AgentOperations/` on macOS, `/etc/agent-operations/` on Linux): `min_free_gb`,
`session_temp_gb`, `shared_caches_gb`, and `caches`, extra cache folders to count. It relaxes a default only when the
user who runs the guard can write neither the file nor its folder; a file that user can write only tightens.

Every size, in a file or on the command line, is a finite number, zero or more. NaN, an infinity, a negative value
or a boolean makes the answer unknown.

A warning is printed at 80 % of a budget. At the budget, the next storage-heavy operation is refused.

## The project file

`ops/storage.json`, committed:

```json
{
  "kind": "storage",
  "version": 1,
  "profile": "circuit-research",
  "overrides": { "project_gb": 80, "justification": "Sealed reference sweeps for the held-out set; ends with phase 3" },
  "disposable": ["build", "build-debug", "src-tauri/target", "node_modules"],
  "protect": ["*.wav", "*.blend", "*.cir"],
  "max_build_trees": 3
}
```

- **An override needs its justification.** Without one the file is invalid, and an invalid file is unknown: work
  that needs the budget is refused, never run as if there were no limit.
- **A relaxation needs the commit and the owner.** A value that tightens applies at once, committed or not. A larger
  profile, an override that relaxes, and every `disposable` entry apply only when the file is committed and the owner
  authorized that exact content: `storage_guard.py authorize --owner-quote "TEXT" --by github:LOGIN`, with the
  owner's words from the session, as `budget.py` records them. A commit alone authorizes nothing, and a changed file
  needs a new authorization. The same holds outside git. This is a cooperative, auditable record, not authenticated
  permission: the tool writes down who is said to have said what and cannot verify it. It makes an invented
  approval visible in the record; it does not make one impossible.
- **`disposable`** lists folders below the project that are regenerable: build trees, package folders, framework
  caches. Never the project itself, `src`, `docs`, `ops`, `research`, `.git` or `.agent-state`.
- **`protect`** adds patterns to the built-in ones for files that look unique (recordings, session files, Blender and
  KiCad sources, netlists). The built-in patterns always apply: nothing removes one.

## Commands

```bash
G=skills/resource-budgeting/scripts/storage_guard.py     # or this skill's installed scripts/ folder
python3 $G preflight [--need GB] [--session ID]          # 0 within, 2 unknown, 3 refused
python3 $G run [--need GB] [--session ID] -- cmake --build build     # checks, reserves, watches, stops, judges the end
python3 $G authorize --owner-quote "TEXT" --by github:LOGIN          # the owner's approval of the committed file
python3 $G scan                                          # build trees, worktrees, unique-looking files inside them
python3 $G session start [--id ID]                       # a marked scratch folder for this session's temporary files
python3 $G clean --session ID                            # at a checkpoint and when the session ends
python3 $G clean --abandoned --disposable                # scratch of dead sessions past their lease; authorized folders
python3 $G session report --id ID                        # what the session's scratch holds, and the volume's net change
python3 $G caches [--evict]                              # shared caches against their budget
```

`run` is the supported way to run a build, an install, a simulation or a render. It starts the command in its own
process group, looks at free space every second and at the project's size as often as a walk stays near 5 % of the
time, warns at 80 %, and stops the whole group at the budget. Partial output is kept and nothing is deleted. With
`--session` the command gets `TMPDIR`, `TMP` and `TEMP` in the session's scratch. It ends by measuring again and
printing the three figures below.

| Exit | Meaning |
|---:|---|
| the command's own | It ended, and every limit holds at the end |
| 124 | It ended, and the project, the free space or the session's scratch is over its limit: a burst between two looks. The command's own status is printed |
| 125 | The guard stopped it |
| 2, 3 | Not started: unknown, refused. 2 also when the end could not be measured |

The end is judged against the project's budget, the minimum free space, the session's scratch and the shared
caches, which are measured again then: a build is what fills them.

Without `--need` a command reserves a tenth of the project's budget, or what is left of it. The command must run
inside the monitored project or one of its worktrees. A monitor that is terminated takes its command with it.

## What is measured

| Figure | What it is | What it is not |
|---|---|---|
| Apparent | The sum of file sizes | Space on disk: a sparse file is all apparent and nearly nothing allocated |
| Allocated | Blocks on disk, each inode once, so hard links count once and sparse holes not at all | What removal recovers: APFS clones are counted in every file that shares them, so it is an upper bound |
| Volume free space, before and after | The actual net change on the disk | Yours alone: every other writer is in it |

Budgets are compared with allocated bytes: the conservative figure. Where clones make that unfair (a copied
research tree), say so in the override's justification. Report all three, named, and never one as another.

## Sessions and cleanup

A session is owned by a process: `session start` records the nearest long-lived ancestor (the agent, not a relay
shell), or the one named with `--holder-pid`. `clean` removes two things without asking, and nothing else:

1. **A session's scratch,** `.agent-state/scratch/session-<id>/`: for the session that owns it (the caller is the
   recorded holder or its descendant), or with `--abandoned` when the holder has provably died and the lease (24
   hours, renewed by `session start`) has passed. Another live session's scratch is never removed, whatever its
   lease says, and a folder no session recorded is never adopted.
2. **Disposable folders** of the committed, authorized file, with `--disposable`.

Every one, with no exception and no switch, must be a real directory inside the project (never a symlink), ignored
by git, with nothing in git's index (tracked or staged), no repository at any depth, no file that matches a
protected pattern, named by no record under `ops/` or `research/` (a release record, a provenance register),
inspected completely, in use by no process and by no running guarded command. A failed git query, an unreadable
subfolder or an in-use check answering UNKNOWN refuses. Cleanup holds the project's lock, so no session starts or
reserves meanwhile. Whatever fails a test is listed with its reason and left alone: it then needs classification,
and `workspace-housekeeping`'s manifest if it is to go. `--dry-run` shows the set first.

So a recording, a netlist or a source file written into scratch keeps the scratch: the session deletes the files it made itself,
or moves what matters out, and cleans again.

Recordings, design sources, sealed candidates and reference data that a record names, tracked or staged files and
anything unclassified are never removed.

**Source files are not assumed to be generated.** A source file here is one with a common source extension (C,
C++, Objective-C, Swift, Rust, Python, JavaScript and TypeScript, Vue, Faust, Pure Data, Vult, schematics, TeX: the
tool's `SOURCE` list); name other evidence, such as notebooks, result tables or netlist variants, in `protect`. It
counts as a tool's own only in a folder a build tool
owns (`CMakeFiles`, `_deps`, `node_modules`, `JuceLibraryCode`, `.next` and the like), in a tree its tool marked as
a cache (`CACHEDIR.TAG`, as Cargo writes), or in a tool's output folder beside its manifest (`target` beside
`Cargo.toml`, `node_modules` or `dist` beside `package.json`). A directory holding any other source file, scratch
or build tree, is not removed: `clean` lists it under `candidates` with the files, and exits 1. Look at them, move
out what is unique, and clean again. What this cannot see: a hand-written file placed inside one of those
tool-owned folders.

## Concurrent sessions

Sessions of one repository share its budget: a linked worktree counts toward its primary checkout and uses its
state. A passing `run` reserves what it needs under a lock, the next session's check counts it, and a running command
is stopped before it takes the room another one reserved. Reservations are also kept for the machine
(`~/.local/state/agent-operations/storage/`), so another project's running work counts against the free space.
Reading the other projects' reservations and recording one's own happen under one lock, so two projects cannot
both take the same free space. A reservation ends with its command, when its time is up, or when its holder is
found dead. Malformed state is unknown, with the file to move aside.

**A constraint that cannot be established is unknown, never within budget.** Where the machine's state cannot be
read or written (a sandbox without access to the home folder), or a shared cache cannot be measured, the check
answers unknown and nothing storage-heavy starts.

The shared caches are measured before a command (a measurement up to six hours old is reused) and again after it.
Over their budget, storage-heavy work is refused until `caches --evict` or the owner brings them back under it.

## With `budget.py`

`budget.py` remains the tool for work that needs an estimate with a basis, a ledger, shared-location charges and
registered workspaces: a qualification campaign, a paid sweep. The guard is the floor under everything else.

- Limits declared with `budget.py project limit` (`retained_gib`, `min_free_gib`, `scratch_gib`) apply where they
  are stricter. A more generous one is reported and does not relax the guard: raise the guard's budget with an
  authorized override.
- A run's scratch from `budget.py run --scratch` is not the guard's: its removal keeps its own rules.

## What it does not enforce

- It stops only what it runs. A command started without it is seen at the next check, as less free space.
- The agent command gate of `development-coordination` (`agent_gate.py`, when the owner has installed it) refuses a
  build, install, simulation or render it recognizes on a command line unless it runs under `run`. A build inside a
  script, a Makefile target or another program is not recognized.
- Polling is not a filesystem quota: a burst between two looks overshoots. The final measurement finds it and fails
  the command (124); it does not prevent it. Only a quota of the filesystem would.
- A process that leaves the command's process group is not followed.
- Nothing limits several projects together except the minimum free space and the cache budget.
- An authorization is a recorded quotation, cooperative and auditable: an agent that invents one has broken a rule,
  not a lock.
- Windows: unsupported.
