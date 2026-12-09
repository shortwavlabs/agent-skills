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
| Minimum free space of the workstation | 3 TB | The owner's machine file, or a project override |
| A project, by [profile](profiles.md): `web-desktop` | 5 GB | The project file |
| `audio-plugin`, `prototype`, `maintenance` | 10 GB | The project file |
| `modular-instrument` | 20 GB | The project file |
| `circuit-research` | 50 GB | The project file |
| Temporary artifacts of one agent session | 5 GB | The machine file, or a project override |
| Shared dependency and build caches | 30 GB | The machine file |
| Build trees kept per project | 3 | The project file |

These are starting values, not universal limits. A project without a file gets the `audio-plugin` profile and a note
that says so. The owner's machine file is `~/.config/agent-skills/storage.json`
(`min_free_gb`, `session_temp_gb`, `shared_caches_gb`, `caches`: extra cache folders to count). An agent does not
write it.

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
- **A relaxation counts once committed.** In a git checkout, each value is the stricter of the committed file and the
  working copy, and only committed `disposable` entries are cleaned. An agent can tighten its own budget at once; it
  cannot raise it, or declare something disposable, by editing a file in the same session. Raising a budget is the
  owner's decision, shown by the commit that carries it.
- **`disposable`** lists folders below the project that are regenerable: build trees, package folders, framework
  caches. Never the project itself, `src`, `docs`, `ops`, `.git` or `.agent-state`.
- **`protect`** replaces the default patterns of files that look unique (recordings, session files, Blender and
  KiCad sources, netlists). A disposable folder that holds one is not removed.

## Commands

```bash
G=skills/resource-budgeting/scripts/storage_guard.py     # or this skill's installed scripts/ folder
python3 $G preflight [--need GB] [--session ID]          # 0 within, 2 unknown, 3 refused
python3 $G run [--need GB] [--session ID] -- cmake --build build     # checks, reserves, watches, stops at the budget
python3 $G scan                                          # build trees, worktrees, unique-looking files inside them
python3 $G session start [--id ID]                       # a marked scratch folder for this session's temporary files
python3 $G clean --session ID                            # at a checkpoint and when the session ends
python3 $G clean --abandoned --disposable                # scratch past its lease; committed-classified folders
python3 $G session report --id ID                        # what the session's scratch holds, and the volume's net change
python3 $G caches [--evict]                              # shared caches against their budget
```

`run` starts the command in its own process group, looks at free space every second and at the project's size as
often as a walk stays near 5 % of the time, warns at 80 %, and stops the whole group at the budget (exit 125). Partial
output is kept and nothing is deleted. With `--session` the command gets `TMPDIR`, `TMP` and `TEMP` in the session's
scratch. It ends by printing the three figures below.

## What is measured

| Figure | What it is | What it is not |
|---|---|---|
| Apparent | The sum of file sizes | Space on disk: a sparse file is all apparent and nearly nothing allocated |
| Allocated | Blocks on disk, each inode once, so hard links count once and sparse holes not at all | What removal recovers: APFS clones are counted in every file that shares them, so it is an upper bound |
| Volume free space, before and after | The actual net change on the disk | Yours alone: every other writer is in it |

Budgets are compared with allocated bytes: the conservative figure. Where clones make that unfair (a copied
research tree), say so in the override's justification. Report all three, named, and never one as another.

## Sessions and cleanup

`clean` removes two things without asking, and nothing else:

1. **A session's own scratch:** `.agent-state/scratch/session-<id>/`, which carries this tool's marker. Named by its
   ID, or with `--abandoned` when its lease (24 hours, renewed by `session start`) has passed.
2. **Committed-classified disposable folders,** with `--disposable`.

Each must be a real directory inside the project (never a symlink), ignored by git, holding no tracked file, no
repository at any depth and no file that matches `protect`, and in use by no process. The in-use check answering
UNKNOWN refuses like IN USE. Whatever fails a test is listed with its reason and left alone: it then needs
classification, and `workspace-housekeeping`'s manifest if it is to go. `--dry-run` shows the set first.

Unique source, recordings, sealed candidates, reference data and anything unclassified are never candidates, because
nothing here can make them one.

## Concurrent sessions

Sessions of one checkout share its budget. A passing `run` reserves what it needs (`--need`) under a lock, and the
next session's preflight counts it. A reservation ends with its command, when its time is up, or when its holder is
found dead, so an interrupted session blocks nobody for long. If the shared state file is malformed the answer is
unknown, with the file to move aside. The minimum free space and the cache budget are measured on the machine, so
they are shared by construction.

## With `budget.py`

`budget.py` remains the tool for work that needs an estimate with a basis, a ledger, shared-location charges and
registered workspaces: a qualification campaign, a paid sweep. The guard is the floor under everything else.

- Limits declared with `budget.py project limit` stay in force: `retained_gib`, `min_free_gib` and `scratch_gib` take
  the place of the profile's defaults, and where one meets an override here the stricter applies.
- A run's scratch from `budget.py run --scratch` is not the guard's: its removal keeps its own rules.

## What it does not enforce

- It stops only what it runs. A command started without it is seen at the next check, as less free space.
- The agent command gate of `development-coordination` (`agent_gate.py`, when the owner has installed it) calls the preflight before builds, installs,
  simulations and renders it recognizes on a command line. A build inside a script, a Makefile target or another
  program is not recognized.
- Polling is not a quota: a burst between two looks overshoots.
- It is per checkout. Nothing limits several projects together except the minimum free space.
- A project outside git has no committed file, so its overrides are taken as written.
- Windows: unsupported.
