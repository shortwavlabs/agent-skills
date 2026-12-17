# Housekeeping procedures

The general recipes. Restic, APFS clones, macOS archive options and audio projects: [macos-audio.md](macos-audio.md).

## Contents
- [Snapshot work in progress without touching the checkout](#snapshot-work-in-progress-without-touching-the-checkout)
- [Private bundle backups and remote verification](#private-bundle-backups-and-remote-verification)
- [Whole-tree digest](#whole-tree-digest)
- [Restore verification](#restore-verification)
- [Removing a worktree or checkout](#removing-a-worktree-or-checkout)
- [Pre-deletion revalidation](#pre-deletion-revalidation)

## Snapshot work in progress without touching the checkout

Commit the working tree from a temporary index. HEAD, branches, the real index and the files stay as they are:

```bash
tmp=$SCRATCH/index-$repo; cp "$(git rev-parse --git-dir)/index" "$tmp"
GIT_INDEX_FILE=$tmp git add -A -- . ':!*.DS_Store'
tree=$(GIT_INDEX_FILE=$tmp git write-tree)
c=$(git commit-tree "$tree" -p HEAD -m "backup: working-tree snapshot (preservation only)")
git update-ref refs/backup/wip-$(date +%F) "$c"
```

Pin stashes and reflog-only commits the same way (`git update-ref refs/backup/stash-N <sha>`), because reflogs
expire. Afterwards, check that `git status` and the staged-file count are unchanged.

For a private repository you may push these refs as non-branch refs:
```bash
git push origin 'refs/backup/*:refs/backup/*'
```
They create no branch and trigger no CI.

**Never do this for a public repository.** A pushed ref there is published. Use a private backup repository instead.

## Private bundle backups and remote verification

- Create the private repository first, disable Actions, and check `private == true` before every push.
- Build bundles, one per project:
  ```bash
  git bundle create <project>-<date>.bundle --glob='refs/backup/*'
  git bundle verify <project>-<date>.bundle
  ```
  A bundle that "records a complete history" restores without the original remote.
- Before uploading, scan every object that is not already public (`git rev-list --objects --glob='refs/backup/*' --not --remotes`):
  - credentials and tokens;
  - e-mail addresses;
  - large binaries;
  - third-party assets.
- Record a manifest and `SHA256SUMS`: the origin URL, every ref with its commit, date, kind and source branch.
- **Verify from the remote, not the local file:**
  1. Fetch the backup repository into a temporary bare repository.
  2. Extract each bundle, compare its SHA-256 with the manifest, and `git clone --bare` from it.
  3. Run `git fsck --full`.
  4. Compare every ref and commit id with the original.

## Whole-tree digest

A bundle or tree matches only if this digest matches. It covers every entry's relative path, type, permission bits,
file SHA-256 and symlink target:

```python
def digest(root):
    h = hashlib.sha256()
    for dp, dns, fs in os.walk(root, followlinks=False):
        dns.sort()
        for name in sorted(dns + fs):
            p = os.path.join(dp, name); rel = os.path.relpath(p, root); st = os.lstat(p)
            mode = stat.S_IMODE(st.st_mode)
            if stat.S_ISLNK(st.st_mode):  h.update(f"L {rel} {mode:o} {os.readlink(p)}\n".encode())
            elif stat.S_ISDIR(st.st_mode): h.update(f"D {rel} {mode:o}\n".encode())
            else: h.update(f"F {rel} {mode:o} {hashlib.sha256(open(p,'rb').read()).hexdigest()}\n".encode())
    return h.hexdigest()
```

A copy installed by a host or an installer often differs in permission bits even when every byte is equal. That is
not a preserved copy of the build output.

## Restore verification

A backup or archive passes only when the restored tree matches the original in **file contents, permission bits and
symlink targets**. An archive checksum proves only that the archive file is intact.

1. **Restore from the remote or external copy**, not the local staging file: download the release asset, read the
   bundle from a fresh fetch, or `restic restore`.
2. **Compare whole-tree digests** (above) of each original folder and its restored copy. They must be equal.
3. **Optionally**, `rsync -nac --delete --itemize-changes <orig>/ <restored>/` locates differences. Ignore only
   group-ownership flags (`g`), which differ naturally in a scratch restore. Check file, symlink and executable
   counts as well.
4. **For standalone archives:**
   ```bash
   tar -cf - <dirs> | zstd -10 -T0 --long=27 -o archive.tar.zst                       # create (macOS: see macos-audio.md)
   zstd -dc --long=27 archive.tar.zst | tar -xf - -C "$SCRATCH/restore"               # restore
   ```

## Removing a worktree or checkout

1. **The branch is safe:** it is clean (`git status --short` empty), and its commits are reachable from a remote
   (`git rev-list --count <branch> --not --remotes` is 0), or backed up under `refs/backup/*` in a private store.
2. **Ignored evidence is moved:** test outputs, logs and renders go into an ignored folder of the primary checkout
   (`mv` on the same volume costs nothing). Record a README of the origins.
3. **No process uses it.** Run [`path_in_use.py`](../scripts/path_in_use.py) from this skill's `scripts/` folder:
   ```bash
   python3 scripts/path_in_use.py "$WORKTREE"     # exit 0 CLEAR, 1 IN USE, 2 UNKNOWN
   ```
   It checks the working directory **and** the open files (including executables and mapped libraries) of every
   process in one `lsof` pass. It never filters by process name, because a name filter misses `make`, `ninja`, `bun`,
   `java`, agents and anything else not on the list. It resolves the path first, because `lsof` reports resolved
   paths (on macOS, `/tmp` is `/private/tmp`). It matches by path prefix, so a sibling `<path>-old` is not matched.
   - **CLEAR:** the path resolved, no process uses it, and visibility was *complete* (every process inspected) or
     *owner-complete* (every process of the path's owner inspected; other users' processes not). Run it as root when
     another user's processes could use the path.
   - **IN USE:** each process and the entry that matched are listed. Stop leftover dev servers only with the owner's
     agreement.
   - **UNKNOWN:** the path did not resolve, or visibility was *partial* (a live process of the owner could not be
     inspected) or *failed* (no `lsof` or `ps`). Unknown is not idle: do not proceed.
4. **Revalidate and remove in one step**, so that nothing can change between the checks and the removal. Repeat the
   checks of steps 1 and 3, and remove only if every one passes:
   ```bash
   test -z "$(git -C "$WORKTREE" status --porcelain)" \
     && [ "$(git -C "$WORKTREE" rev-list --count HEAD --not --remotes --glob='refs/backup/*')" = 0 ] \
     && python3 scripts/path_in_use.py "$WORKTREE" \
     && git worktree remove "$WORKTREE"
   ```
   **Never use `--force`.** Plain `git worktree remove` already removes a worktree that holds only ignored files. It
   refuses one with modified or untracked files, or a lock, and those refusals protect work. If git refuses, stop and
   find out why; never escalate to a forced removal. `path_in_use.py --self-test` checks these git behaviours.

   Then run `git worktree prune`. Confirm the path is gone and stays gone: a still-running watcher can recreate it.

### A worktree with initialised submodules

One refusal of plain `git worktree remove` is not about your work, and no amount of tidying makes it go away:

```text
fatal: working trees containing submodules cannot be moved or removed
```

Observed with git 2.54.0 (2026-12-17): a worktree whose submodules were never initialised is removed plainly; once
`git submodule update --init` has run in it, plain removal is refused, clean or not, and `git submodule deinit --all`
does not change that. Other versions may differ: go by the message git prints, not by this paragraph.

This does not make `--force` an ordinary step. With `--force`, git also drops the check that protects modified and
untracked files, and the removal deletes the submodules' own git directories, which live under the worktree's entry
in the main repository: commits, branches, stashes and reflogs made only inside a submodule of that worktree are gone.
That includes a submodule that was **deinitialised**: its folder is empty, `git submodule foreach` no longer visits
it, the worktree reports clean, and its git directory with any local history is still there and still deleted.

So the rule above stands, with one named case, and only when all of this holds:

1. **It is this refusal and no other.** The message is the one above. A refusal that mentions modified or untracked
   files, or a lock, is the ordinary kind: stop and find out why.
2. **Steps 1 to 3 pass for the worktree,** as for any removal.
3. **[`worktree_check.py`](../scripts/worktree_check.py) answers PRESERVED:**
   ```bash
   python3 scripts/worktree_check.py "$WORKTREE" --ignored-moved     # exit 0 PRESERVED, 1 UNPRESERVED, 2 UNKNOWN
   ```
   It finds every repository the removal would delete on disk (under the worktree's `modules`, nested ones and
   deinitialised ones included, and any `.git` inside the worktree) instead of asking git which submodules are
   active. For each it requires a clean tree or index, no operation in progress, and that every commit a branch, a
   detached HEAD, a stash, a reflog or an unreachable object still holds is contained in a tip the remote advertises
   when asked now. A remote-tracking ref is not accepted: it records the last fetch, not the remote. It also refuses
   a locked worktree, the main worktree, and commits that only the worktree's own HEAD or reflog hold. Pass
   `--ignored-moved` only after step 2 of the ordinary procedure; without it, ignored files are reported.
   UNPRESERVED and UNKNOWN both end here. UNKNOWN is what it says when a remote does not answer, a folder cannot
   be read, or something under `modules` is not recognised; when it asks for a fetch, fetch in that repository and
   run it again. Do not work around either answer, and do not replace the tool by commands of your own: a shell
   test such as `test -z "$(git status --porcelain)"` takes a failed command for a clean result.
4. **The owner authorizes that removal:** this worktree, this command, after seeing the tool's output. Name the
   prohibition when asking ("the procedure never force-removes a worktree; this one cannot be removed otherwise
   because of its submodules; the checks passed, here is their output"). An earlier or general approval, or the
   authorization that created the worktree, is not it.
5. **Check again, then remove,** each gated on the one before:
   ```bash
   python3 scripts/worktree_check.py "$WORKTREE" --ignored-moved \
     && python3 scripts/path_in_use.py "$WORKTREE" \
     && git worktree remove --force "$WORKTREE"
   ```
   One `--force`, never two: the second overrides a lock. Chaining repeats the checks as late as possible; it does
   not close the gap between a check and the removal. A process that starts writing in between, or a commit made
   in a submodule in that moment, is not seen: remove only a worktree nobody is working in.

What the tool cannot establish, it does not excuse. It does not ask whether the remote will keep what it advertises,
and it only names a remote that is a path on the same machine, which is no backup. A submodule's local
configuration, hooks and excludes go unexamined. If history is preserved some other way (a bundle in a private
backup), the tool cannot know: that removal is the owner's own to make.

Without a PRESERVED answer and that authorization, the worktree stays, and is reported as blocked with the reason.
Never remove its folder by hand instead: that leaves git's record of the worktree behind and skips the same checks.

When a worktree of a project with submodules is authorized, say then that its removal will need this step. Such a
worktree also starts with empty submodule folders: a build in it fails on missing sources without naming the cause
until `git submodule update --init --recursive` has run there.

## Pre-deletion revalidation

Run immediately before deleting:
1. The current set of directories equals the manifest's set; every manifest enumerates completely
   (`artifact_ops.py count`), and "unreferenced" holds over complete manifests and searches with a passing control.
2. No file is newer than the manifest's preparation time.
3. `python3 scripts/path_in_use.py <target>` reports CLEAR for every target: no process has its working directory or
   an open file inside it ([above](#removing-a-worktree-or-checkout)). UNKNOWN drops the entry, exactly like IN USE.
4. Every bundle with a binary has a whole-bundle twin in the preserved set. If one has none, copy it and verify it
   first, or drop the entry.
5. Logs, test reports and captures inside the directories are preserved.
6. Every entry that is not a demonstrably disposable cache has a verified independent backup of whatever it is
   needed for.
7. Record each directory's allocated size. Delete only the literal approved paths. Measure the tree afterwards.
