---
name: workspace-housekeeping
description: Keep a workspace of many projects recoverable and lean without blocking development or losing evidence. Covers classifying storage by evidence rather than by folder name; preserving unique evidence, cited and released builds, and local development state; private verified backups and restore checks; never publishing unreviewed work; owner-approved deletion manifests revalidated before execution; in-use checks; one canonical build tree per justified configuration; no unauthorized worktrees, clones or duplicate checkouts; and honest storage figures. Use before creating clones, worktrees, environments, toolchains or another build tree; before switching branches in a shared checkout; before deleting, moving or archiving builds, caches, environments, research output or preserved binaries; before cleaning or pruning anything; when backing up work in progress; before citing a binary or research result; or when reporting disk usage. Not for spending limits, coordination claims or release decisions.
---

# Workspace Housekeeping

Rules and procedures that keep a workspace of many projects (software, plug-ins, research code, simulation output, media)
small, without losing evidence and without getting in the way of development. It owns retention, preservation, backups and
**every deletion**.

- The full policy, storage classes and deletion rules: [references/policy.md](references/policy.md).
- Commands and verification recipes: [references/procedures.md](references/procedures.md).
- Before creating anything, and what its record needs: [references/lifecycle.md](references/lifecycle.md).
- Build storage for JUCE and CMake, Cargo, Tauri, Node, SPICE and Blender: [references/build-storage.md](references/build-storage.md).
- Retiring a project while keeping its technical value: [references/retirement.md](references/retirement.md).
- By ecosystem, with dated sources: [Rust](references/eco-rust.md), [Python](references/eco-python.md), [Node, Nuxt, Vite, Nitro](references/eco-node.md), [Cloudflare](references/eco-cloudflare.md),
  [native and Apple](references/eco-native.md), [Docker](references/eco-docker.md), [Blender](references/eco-blender.md), [research and AI](references/eco-research-ai.md).
  Read the one that applies before creating, reusing or proposing anything of it. A documented default is not this machine's setting.
- What several projects use, and other volumes: [references/shared-and-external.md](references/shared-and-external.md).
- macOS, APFS, Restic and audio projects (audition builds, plug-in bundles): [references/macos-audio.md](references/macos-audio.md).
- The shared risk, authorization and evidence rules: [references/operational-core.md](references/operational-core.md)
  (a generated copy; do not edit it).
- What already exists, statically and read-only: [scripts/inventory.py](scripts/inventory.py).
- What a forced worktree removal would destroy (submodule repositories): [scripts/worktree_check.py](scripts/worktree_check.py).
- The in-use check: [scripts/path_in_use.py](scripts/path_in_use.py). Measuring, counting and searching without
  overclaiming, and removing a run's own scratch: [scripts/artifact_ops.py](scripts/artifact_ops.py).

## When to use it, and when not

Use it before any cleanup, deletion, move, archiving, backup, worktree or checkout operation; before creating another
persistent build tree, environment, toolchain, dependency store, cache or copy of a project; before citing a binary or research result; and when reporting disk usage.

Do **not** use it for routine edits, test-fixture teardown, temporary files your own task created, or the storage
guard's cleanup of classified disposable artifacts (all R0). It is not a budget (`resource-budgeting`), a claim (`development-coordination`) or a release
decision (`release-governance`).

## Principles

1. **Never publish unreviewed work.** Work in progress, stashes and reflog-only commits from public repositories go to a
   private backup as git bundles, never to the public repository, including as a "preservation" push.
2. **Evidence decides what something is.** A folder called `build`, `cache`, `tmp` or `target` is a hint, not proof that
   its content is disposable. **Unknown never means disposable.**
3. **Back up what cannot be regenerated,** restored and compared **before** anything it protects is deleted. A second copy
   on the same disk is not a backup. Only demonstrably disposable data needs none: regenerable from committed source and
   recorded inputs, and referenced by nothing.
4. **Reproducible, re-obtainable and unique are three things.** Reproducible means a regeneration was demonstrated.
   Re-obtainable means a network still offers it today. Unique evidence is neither.
5. **Whole-tree preservation.** A preserved bundle or tree matches in paths, contents, permission bits and symlinks.
6. **Project rules come first** where stricter: protected sets, freeze manifests, "never delete" records.
7. **Classified disposable is cleaned without asking; everything else by manifest.** A session's own marked scratch,
   and folders the project's committed, owner-authorized storage file lists as disposable, are removed by `resource-budgeting`'s storage
   guard after its checks, at checkpoints and at the end of a session: no approval, no manifest. Every other cleanup,
   and anything evidence-sensitive, goes through a written, owner-approved manifest, revalidated immediately before
   execution ([policy](references/policy.md#6-deletion)).
8. **No unauthorized worktrees, clones or duplicate checkouts,** including tool-managed ones.
9. **Do not interrupt or block development.** Never switch branches, reset, clean or rebuild in a checkout someone else is
   using (`development-coordination` says whether); keep working environments and primary builds; run destructive steps
   only when the project is idle.
10. **One canonical build tree per justified configuration,** reused across branches; another persistent one needs a
    recorded reason and an end condition, inside the owner's current limit ([policy](references/policy.md#2-builds)).
11. **Discover before creating.** Look for what exists, reuse it only where every row of compatibility is known equal, isolate
    where it is unknown, and create with a recorded reason ([lifecycle](references/lifecycle.md)). Discovery authorizes nothing.
12. **Archival integrity is not reproducibility,** and a commit made afterwards is preservation, not provenance.

## Classify by evidence

| Class | Examples | Removal |
|---|---|---|
| 1 Source and user data | Committed or uncommitted work, original files, secrets | Never here |
| 2 Unique evidence | Cited results, failed experiments a decision cites, sealed data, baselines | Never proposed; the owner's initiative, after a verified backup and a `research-provenance` retirement |
| 3 Qualified release artifacts | Released, approved, cited or rollback builds; archives with debug symbols | Never while published, cited or a rollback target |
| 4 Persistent development state | Local databases and service state, volumes, auto-saves | Owner, after export or backup |
| 5 Reproducible intermediates | Build trees whose inputs are committed and present | Approved manifest, idle, nothing depends on them |
| 6 Re-obtainable dependencies | Package stores, toolchains, downloaded models | Owner; dependants known; not a by-product of a project task |
| 7 Registered scratch | A run's own marked scratch | The one existing path, with the owner's words |
| 8 Unknown | Anything not established | Nobody; classify first |

When in doubt, the higher protection. Anything cited, committed, registered, released or of unknown origin moves up.
Details, and how the older class names map: [policy](references/policy.md#4-storage-classes).

## Before creating

An environment, toolchain, dependency store, build tree, cache or copy: run `inventory.py` on the project folder once, read what it could not establish,
then reuse, isolate or create as in [lifecycle](references/lifecycle.md#discover-before-creating). It starts no process, reads only named files and variables, opens no
secret file, writes nothing and searches nothing. Its output is private by default, and finds candidates rather than verdicts. Never start an installer or a version manager to find out what is there. Not needed for using what the project already uses,
or for a temporary file.

## Workflow

1. **Inventory**, per project: source and `.git`; builds; research by class; caches and environments; preserved binaries;
   local state; worktrees (agent-made ones too); unpushed branches, stashes, reflog-only commits; local-only evidence without
   an independent backup. Say whether each figure is logical, allocated or recoverable, in one unit.
2. **Protect before reclaiming.** Push only to remotes where the commits are approved for publication, after checking open
   PRs and CI triggers. Pin stashes and reflog-only commits to `refs/backup/*`. Snapshot uncommitted work without
   touching the tree. Bundle public-repository refs into a private backup, and verify a restore from the remote copy.
3. **Preserve binaries that must survive** (approved, cited, auditioned, released): whole tree, digests, provenance, citing
   documents, independent backup. A `release-governance` manifest serves as the entry.
4. **Classify** every candidate into exactly one class, by evidence. Failed experiments cited by a decision are evidence.
   Caches named by an integrity manifest are frozen.
5. **Write the manifest:** path, class and its evidence, logical and allocated size, reason, references checked,
   regeneration command or source, what depends on it. The owner approves it.
6. **Revalidate and execute.** Immediately before deleting: the set is unchanged and nothing was written recently;
   **no process uses it** (`path_in_use.py` CLEAR; UNKNOWN blocks like IN USE); bundles have a whole-tree twin in the
   preserved set; diagnostic files are kept; required backups are verified. Drop and report any entry that fails. Delete only the approved literal paths; a tool's
   own cleanup command only if its documented scope is inside the approved entries. Then measure.
7. **Report:** what was protected, with links; what remains local-only; preserved binaries and digests; deleted entries;
   the tree's change and the volume's change, named apart; blocked items; remaining risks.

## The tools

```bash
H=skills/workspace-housekeeping/scripts             # or this skill's installed scripts/ folder
python3 $H/inventory.py PROJECT [--also FOLDER] [--need KIND.ROW=VALUE] [--sizes]     # JSON; exit 0, or 2 not inspected
python3 $H/path_in_use.py PATH                      # exit 0 CLEAR, 1 IN USE, 2 UNKNOWN
python3 $H/worktree_check.py WORKTREE                # exit 0 PRESERVED, 1 UNPRESERVED, 2 UNKNOWN; inspects, removes nothing
python3 $H/artifact_ops.py measure PATH...          # allocated and logical bytes, each inode once; unreadable is UNKNOWN
python3 $H/artifact_ops.py count MANIFEST           # entries, paths, objects, digests and bytes kept apart
python3 $H/artifact_ops.py references TARGET... --root DIR... --control FILE:TOKEN...
python3 $H/artifact_ops.py unreferenced MANIFEST... --candidate PATH...
```

A path that is not there is UNKNOWN to `measure`, not 0 bytes: it may be on a volume that is not mounted. `resource-budgeting` records the identity
of the volumes of registered locations and refuses when one is absent, wrong or unverifiable. For anything unregistered, confirm yourself that
**that volume** is mounted before trusting a figure, and before deleting because something "is gone".

## Composition

- **`resource-budgeting`**: limits, reservations, scratch registration. A passed limit authorizes no deletion.
- **`research-provenance`**: sources, runs, retention classes, retirement, amendments. It records; housekeeping preserves.
- **`release-governance`**: candidates, decisions, rollback targets. Housekeeping keeps their bytes.
- **`development-coordination`**: claims and activity. **`instruction-governance`**: the owner's global instructions, which
  this skill neither restates nor changes. **`agent-handoff`**: an important handoff is preserved like evidence.

If a sibling is not installed: keep the stricter reading, delete nothing that is not your own demonstrably disposable
temporary file, and ask the owner.

**Accepted design, not implemented** (do not act as if it were): executable inventory queries; a machine-wide record, so nothing
here excludes or limits several checkouts together. Nothing is cleaned on a schedule: the storage guard cleans when
an agent calls it, and only what is classified.

## Pitfalls

| Mistake | Correction |
|---|---|
| "It is in `cache/`, so it can go" | Establish the class; a name is a hint |
| "There is already an environment, so I can use it" | Existence is not compatibility: every row known equal, else isolate |
| "No references found" from a search that could not have found them | `references`, `unreferenced` with a passing control; otherwise UNKNOWN |
| Counting entries as files, or clones and hard links as separate space | Name what is counted; allocated size is an upper bound on recovery |
| A pipe, `\|\| true` or `ignore_errors` around a deletion | Check its own status; stop everything that depends on it |
| A truncated or name-filtered process list | `path_in_use.py`: every process, directories and open files. A watcher can recreate a removed path |
| "Nothing uses it now, so nothing needs it" | Another project's environment may link to an idle store: ask what depends on it |
| "The tool says its prune is safe" | Safe for the tool, not for your data; compare its scope with the approval |
| Forcing a worktree removal | Plain `git worktree remove`; its refusals protect work. One refusal is structural (initialised submodules): [`worktree_check.py` PRESERVED, and the owner's authorization of that one removal](references/procedures.md#a-worktree-with-initialised-submodules) |
| Whole-disk free space as proof of recovery | Report the tree's change; name the volume's other writers |
| A shared cache's size or charge as this project's use | Four quantities, four names; what a project caused is unknown |
| Compressing frozen evidence in place; rebuilding a cited binary | Both change its digest: archive externally, keep the original |
| Unversioned external build inputs | Store them by content digest, or historical builds become unbuildable |
| `chmod -R` on a read-only extraction | Only on your own scratch extraction |
