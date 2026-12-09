# Workspace policy (revision 6)

This applies to every project under the workspace root and to every person or agent working there. Revision 3 added lessons from
a real workspace cleanup; revision 4, from a storage incident and its remediation; revision 5 generalizes the policy beyond
audio projects and macOS and consolidates it with the operational skills (RFC 0001, Phase 4a); revision 6 adds section 2, item 7. It restates no global instruction:
those are the owner's, through `instruction-governance`, and apply beside it. Specifics: [macos-audio.md](macos-audio.md).

**Precedence:** a project's own preservation rules (for example a protected-set file, or research freeze manifests) override this
generic policy wherever they are stricter. Between this policy and another skill, the stricter rule applies.

## Contents
- [0. Principles](#0-principles)
- [1. Checkouts](#1-checkouts)
- [2. Builds](#2-builds)
- [3. Preserved binaries](#3-preserved-binaries)
- [4. Storage classes](#4-storage-classes)
- [5. Research evidence](#5-research-evidence)
- [6. Deletion](#6-deletion)
- [7. Backups and archives](#7-backups-and-archives)
- [8. Reporting](#8-reporting)
- [9. Accepted, not implemented](#9-accepted-not-implemented)

## 0. Principles
1. **Never publish unreviewed work.** Work in progress, stashes and reflog-only commits from public repositories go to a
   private backup repository as git bundles. Never push them to the public repository, including as a "preservation"
   push. A public remote receives only commits the owner has approved for publication.
2. **Back up what cannot be regenerated, and verify the backup.**
   - **Needs a backup:** irreplaceable and expensive data must have an independent copy that has been restored and compared
     before anything it protects is deleted.
   - **Does not:** data that is demonstrably disposable: reproducible from committed source and recorded inputs, and not
     referenced by any document, manifest, verifier or project rule. A re-obtainable dependency (class 6) is not
     demonstrably disposable by being downloadable.
3. **Full bundle preservation checks.** A bundle (a plug-in, an application, a tree) is preserved only when its whole tree
   matches: every path, file content, permission bit and symlink target, not just the main binary's hash.
4. **Project-specific retention rules come first** (protected sets, freeze manifests, "never delete" records).
5. **Manifest-driven destructive operations.** Deliberate workspace cleanup, destructive operations and evidence-sensitive
   deletion (RFC 0001, D11) go through a written, owner-approved manifest, revalidated against the filesystem immediately
   before execution; any entry that fails a precondition is dropped and reported. This covers deleting, moving and rewriting. It does not
   cover routine source edits, test-fixture teardown, or ordinary deletion of demonstrably disposable temporary files your own
   task created. Stricter project rules stay. One exception: a run's own scratch (section 6, item 7).
6. **No unauthorized worktrees or duplicate checkouts.** One checkout per project. Agents must not create worktrees
   (including tool-managed ones), clones or copies of a checkout without the owner's explicit authorization. A temporary bare
   restore in a scratch folder, used only to verify a backup, is not a working copy.
7. **Do not interrupt or needlessly block development.**
   - Never switch branches, reset, clean or rebuild in a checkout someone else is using. How to tell is
     `development-coordination`'s; without it, ask.
   - Keep working environments (virtual environments, root `node_modules`) and each project's primary builds.
   - Run destructive steps only when the project is idle. Snapshot others' work from a temporary index.
   - Housekeeping never holds a checkout or a PR hostage.
8. **Archival integrity is not scientific reproducibility.** An archive proves that exact bytes are kept. It does not prove
   that a result can be regenerated: that needs committed source, recorded inputs and the same toolchain. Keep both
   claims separate in records, and never present one as the other.
9. **Retrospective commits are not historical provenance.** Committing code after the fact preserves it, but does not show
   that it is the code that produced earlier results. Label such commits as preservation. Qualification claims rest only on
   provenance recorded at the time (locks, source hashes, run records).
10. **Measure reclaimed space per tree.** Whole-disk free space is not attributable while other processes write to the same
    volume, and clones may share blocks. Record the tree's allocated size before and after deletion. The volume's change may
    be reported beside it, named as such, with its other writers.

## 1. Checkouts
1. One primary checkout per project: `<workspace>/<project>`.
2. No additional clones, worktrees or duplicate checkouts without the owner's explicit authorization. This covers
   agent-generated ones. An authorized one is named in the task that needs it and removed once its work is pushed.
3. Branching and stacking follow the owner's instructions. The minimum here: preserve uncommitted work before switching
   branches (commit it, or stash it with a descriptive message), and never switch over someone else's.
4. Before removing a worktree or checkout:
   - check the **complete** process list (never a truncated one) for servers, watchers or builds whose working directory is
     inside it;
   - move any ignored evidence (test outputs, logs, renders) into the primary checkout.

## 2. Builds
What this means for each build system, and the evaluation of shared caches: [build-storage.md](build-storage.md).
1. **One canonical persistent build tree per justified compatibility configuration,** reused across branches. A
   configuration is justified when its outputs cannot be built in an existing tree: another source, generator, toolchain,
   target or configuration (for example a sanitizer). A branch, an experiment or an agent session is not one.
2. **No unnecessary duplicate trees.** An additional persistent tree needs a documented reason and an end condition, inside
   the project's storage budget (`resource-budgeting`).
3. **The owner's global limit stays in force** until it is changed through `instruction-governance`: at most three persistent
   build directories per project by default, e.g. a release, a debug, and one sanitizer or experiment directory. Both rules apply, and
   the stricter one wins.
4. **Exceptions, each recorded in the project's docs with a reason and an end condition:** build trees that active research
   reads; protected qualification builds; build trees an integrity manifest or preservation verifier fingerprints; builds cited by
   name in committed documents.
5. A one-off experiment directory is removed once its results are written up and its cited binaries have been preserved (see 3).
6. Shared pinned dependencies are referenced by path, never patched in place. No project may build against another project's
   build directory.
7. **Discover before creating** another tree, environment, toolchain, dependency store, cache or copy: [lifecycle.md](lifecycle.md). Reuse needs known
   compatibility; unknown is isolated; a duplicate needs a recorded reason. What discovery finds authorizes nothing.

## 3. Preserved binaries
Auditions, approved and released builds, rollback targets, cited diagnostic builds.
1. Never audition, approve or cite a binary straight from a build directory. Copy it into the project's preserved folder
   (audio projects: `<project>/auditions/<name>/`), excluded from git through `.git/info/exclude`.
2. **Every preserved binary gets a manifest entry:**
   - full SHA-256 of the executable and a whole-tree digest;
   - build time and signing status;
   - source commit, marked **verified** (recorded at the time, or named by a committed document) or **inferred**;
   - build configuration and external inputs (e.g. asset manifests and their hashes);
   - the documents that cite it.

   A `release-governance` artifact manifest is accepted as this entry when it covers these points; add what it lacks.
3. A binary whose hash a committed document cites is evidence: a rebuild rarely reproduces it. Keep the bundle.
4. External build inputs (assets, models, impulse responses) that a committed manifest names by hash must exist in a versioned,
   content-addressed store (see 7.6).
5. A candidate recorded by `release-governance` as released, published or a rollback target is never in a deletion manifest. The scratch removal of `resource-budgeting` refuses
   what a release record names, whatever its class and whoever asks; still keep no candidate's only bytes in a run's scratch: a record that it cannot see protects nothing.

## 4. Storage classes
1. **Every entry has exactly one class, by evidence.** Directory names are hints. Unknown is a class, and never disposable.

| # | Class | Older class names in manifests | `research-provenance` retention |
|---|---|---|---|
| 1 | Authoritative source and user data | essential evidence | `original` |
| 2 | Unique research and qualification evidence | essential evidence | `original`, `qualification` |
| 3 | Qualified release artifacts | essential evidence (preserved binaries) | `qualification` |
| 4 | Persistent development state: local databases and emulated services, volumes, device data, auto-saves | none | none |
| 5 | Reproducible build intermediates | expensive reproducible; disposable cache | `reference`, `diagnostic`, `disposable` |
| 6 | Re-obtainable shared dependencies: package stores, toolchains, images, downloaded models | disposable cache (not accurate) | none |
| 7 | Registered temporary scratch | none (run-owned) | `disposable` |
| 8 | Unknown or unclassified | unknown | none |

   **The last column is guidance, not a classification.** A retention says how long something is meant to be kept; it is no evidence that it can be made again, or thrown away. What is registered, with whatever retention, and not classified is 8. Class 5 needs the evidence of item 4; class 7 is a run's
   own scratch, with its record, marker, directory and volume verified; protected evidence has its higher class. Registering lowers nothing.
2. **"Redundant" is a relation,** not a class: an entry with a verified identical twin in the preserved set keeps its class, and
   the twin is named. Manifests that use the older names stay valid and are read through this table; where it is ambiguous,
   the higher protection applies.
3. **Moving up is free, moving down needs evidence.** A project record can hold a class beside the retention (`--storage-class`, optional): no class is no statement, and lowering a recorded one needs the owner. An entry moves up when it is committed; when a document, manifest, register,
   release record or handoff names it; when it holds data not derivable from committed inputs; or when nobody can say what wrote it. `workspace candidates` is a proposal: it offers only a run's own established
   scratch, and none that git tracks, that holds a repository, that a record it reads names, or that holds or lies in what is registered to be kept (`resource-budgeting`, storage reference, with what it does not see). Everything else registered is shown by `status` and waits for classification and a manifest
   (section 6); a recorded class 5, 6 or 7 is a statement and does not replace either.
4. **How a regeneration claim is established:**

| Level | Means | Enough for |
|---|---|---|
| Unknown | Nothing shown: the default | Nothing |
| Documented | Someone wrote how | Planning |
| Inputs present | Source committed, lock file present, toolchain named, network inputs listed | Proposing an unreferenced class 5 intermediate |
| Re-obtainable | A network offers it **today**, at a stated size and cost. Yanked, gated, deleted and private inputs are not | Proposing class 6 to the owner; it is not evidence |
| Demonstrated | Regenerated once and compared, by content or by the project's checks | Calling it reproducible |

5. **Who depends on it.** Copies, clones and hard links survive the removal of a shared store; symlinks and references to it
   break; an index-only cache costs time; state is lost. The in-use check sees processes, not dependants: ask what links to it.
6. **An agent never proposes classes 1 to 4 or 8 for cleanup.** Moving or retiring class 2 or 3 data is the owner's initiative, with its own
   manifest, the verified backup of section 7 and, for research outputs, a retirement record. Class 6 is removed by the owner, or with
   the owner's approval of that entry, never as a by-product of a project's cleanup.
7. These are classes for manifests and reports. The only record of one is the optional field of item 3.

## 5. Research evidence
1. **Committed source provenance is mandatory for any qualification run.** `research-provenance` owns how it is recorded. What stays
   here: the producing code (tools, gates and locks included) is committed **before** a result is cited, each run records its commit,
   command line, input hashes, machine and CPU time, and results produced from uncommitted code stay "unknown" provenance even after
   that code is committed later (principle 9).
2. **Evidence** is committed or stored with a manifest; **expensive reproducible runs** and **disposable caches** are kept apart from it, in
   folders the project names (for example `runs/` and `cache/`). The folder does not decide the class, and a disposable cache is never cited
   by a document.
3. **Frozen evidence** (locked gates, sealed held-out cases, freeze and integrity manifests, and the files they hash) is never
   deleted, moved, compressed in place or modified without a **versioned amendment**: a committed record that names the change,
   the reason and the owner's approval, and that updates the manifests. `research-provenance` describes amendments; a missing one means no change.
4. **Caches referenced by an integrity or freeze manifest are never deleted automatically**, even when they are duplicates or
   cheap to regenerate.
5. Failed experiments are not disposable by default: a failure cited by a decision is evidence.
6. Sealed held-out data is preserved without being opened.
7. **Retention classes** (`research-provenance`): original and qualification evidence are class 2 here; reference artifacts are expensive
   reproducible intermediates; diagnostic and disposable ones are disposable only once nothing references them. An output recorded as
   retired is not present, whatever an older manifest lists.
8. **Scratch workspaces** registered by `resource-budgeting` are inventory, not a deletion list: eligibility, age and an exceeded storage
   limit authorize nothing.

## 6. Deletion
1. Every deletion in the scope of principle 5 goes through a written manifest: path, class and its evidence, logical and allocated size, reason,
   references checked, regeneration command or source, dependants. The owner approves it before anything is removed.
2. A deletion manifest never contains:
   - uncommitted work, unpushed commits, stashes or reflog-only commits (pin these to `refs/backup/*` first);
   - frozen evidence without its amendment;
   - anything unknown, anything published or a rollback target, persistent state that was not exported or backed up, or another project's
     infrastructure. Classes 2 and 3 only as in section 4, item 6.
3. Demonstrably disposable data (principle 2) needs no backup. Anything else needs a verified independent backup, or a whole-tree twin in the
   preserved set, first.
4. **Recoverable space is measured, not assumed.** Clones share blocks, so deleting one may free nothing. Count a clone group once, and only
   if every member is deleted.
5. Delete only the literal approved paths. A project's or tool's own cleanup command is preferred where one exists **and** its documented scope
   lies inside the approved entries: some remove more than a path. Verify afterwards against the project's preservation checks.
6. **Failures propagate.** A failed removal stops every dependent one. Record what was removed and what is left; re-establish identities
   before resuming. Never hide a status behind a pipe or an ignored error.
7. **Two things are removed without a manifest.** (a) Classified disposable artifacts, by `resource-budgeting`'s storage guard, with no approval: a session's own marked
   scratch, and folders the committed, owner-authorized `ops/storage.json` lists as disposable, each only if it is a real directory in the project, ignored by git, with no tracked file, no repository
   and no unique-looking file inside, and unused. (b) A run's own registered scratch from `budget.py run --scratch` (RFC 0001, D11), which keeps its stricter path: the owner's words
   for that removal, `artifact_ops.py`'s one deletion path, marker, device, inode, volume and in-use checks, and complete, declared dependency coverage.
8. Reconcile counts and identities against the exact manifest, each under its own name. Report the tree's change, and the volume's free space before and
   after with concurrent writers as its uncertainty, named apart; never an estimate as if measured.
9. **No blanket cleaning,** whatever a limit, an age or a tool's documentation says: no purge of a shared cache, no recursive removal of environments across projects,
   no removal of a local-state folder as a whole, no broad container pruning. Nothing is cleaned on a schedule. The storage guard's cleanup (item 7a) is not blanket cleaning: it
   takes named, classified folders one by one and refuses each that fails a test. A shared cache is reduced only by its own tool's pruning command, within its budget.

## 7. Backups and archives
1. **Irreplaceable local-only evidence must have an independent backup.** A second copy on the same disk, including a filesystem clone, does not
   count.
   - Small material goes to the project's private remote repository: committed, or as a backup commit under `refs/backup/*`, which creates no
     branch and triggers no CI.
   - Unpublished work from public repositories goes to the private backup repository as git bundles.
   - Bulk data goes to an encrypted, deduplicating backup on the owner's independent storage (approved: **Restic** on an external SSD). Keep its
     password in the owner's password manager, never in a repository or in plain text.
2. Public repositories never receive backups of unreviewed work (principle 1).
3. **Verification:** for the backup tool, a check that reads the data (or a subset, for routine runs) plus a restore of a representative subset to a
   scratch folder; for archives, a full restore test before any original is removed. Either way, compare the restored files with the originals by
   **full file contents, permission bits and symlink targets**. Checksums of the archive alone are not enough.
4. Lossless only: the backup tool's compression, or zstd / xz for standalone archives. Check free space first. A minimum the owner
   declared (`min_free_gib`) governs. Where none is declared, 20 % free is the conservative guidance for archives. This reduces no limit that is already configured.
5. Converting text numerics to binary, or float64 to float32, is allowed only where every value round-trips exactly.
6. Unversioned build inputs (for example exported assets named by manifests) are copied into a content-addressed store, `assets/<sha256>/<name>`, before
   any build that uses them is cited.

## 8. Reporting
1. Monthly, and at the end of every phase: a per-project table of disk use, covering source and `.git`; build trees; research by class; caches and
   environments; preserved binaries; local state. Plus the worktrees, unpushed branches, stashes, reflog-only commits and local-only evidence without an
   independent backup.
2. Use consistent units (GiB) and say whether figures are logical, allocated or recoverable.
3. This reporting is part of the definition of done for a phase.

## 9. Accepted, not implemented
Accepted designs (RFC 0001, document 08) that this revision only describes. **Nothing below exists yet:**

| Increment | Until then |
|---|---|
| Executable inventory queries | The static inventory says "unknown"; none is run |
| A machine-wide record | Shared locations are accounted per project ([shared and external](shared-and-external.md)); limits over several projects do not exist |
| Canonical build-tree wording, discovery triggers | Through `instruction-governance`, separately; the current global instructions stay in force |
