#!/usr/bin/env python3
"""Would removing this linked worktree destroy work that exists nowhere else? Inspects; never removes anything.

    python3 worktree_check.py <worktree> [--ignored-moved]     exit 0 PRESERVED, 1 UNPRESERVED, 2 UNKNOWN
    python3 worktree_check.py --self-test

For the one case in which the housekeeping procedure may ask the owner for a forced removal: git refuses to remove a
worktree whose submodules were initialised, and a forced removal deletes the submodules' own git directories with it.

What it inspects:
  the worktree   not the main one, not locked; no modified, staged or untracked file; no ignored file unless
                 --ignored-moved says the ignored evidence was moved and the rest is disposable; no commit that only
                 this worktree's HEAD, its HEAD reflog or its own refs (bisect, rewritten, worktree) still reach;
  repositories   every git directory the removal would delete, found on disk and not by asking git which submodules
                 are active: under the worktree's `modules`, to any depth, whether its submodule is checked out or was
                 deinitialised, and every `.git` inside the worktree (old-style submodules, clones left there);
  each of them   a checked-out one has no modified, staged, untracked or ignored file; one that is not checked out has
                 an index equal to its HEAD; no operation in progress; and every commit that any ref, HEAD, stash,
                 reflog or unreachable object still holds is contained in a tip the remote advertises NOW
                 (`git ls-remote`). A remote-tracking ref is the last fetch's memory, not the remote: it proves nothing here.

UNKNOWN whenever something could not be established: a command failed or timed out, a remote did not answer, a folder
could not be read, an entry under `modules` was not recognised, an advertised tip is not in the local objects while
local commits remain unexplained. UNKNOWN and UNPRESERVED both mean: do not remove.

Limits. PRESERVED describes the moment of the inspection: nothing holds the worktree still between this and a removal.
It asks no remote to keep what it advertises, and a remote on the same disk is no backup: remotes that are local paths
are named. A submodule's local configuration, hooks and excludes go with it unexamined. Whether a process uses the path
is `path_in_use.py`'s question, not this tool's.

Standard library and `git`; macOS and Linux. Runs git with prompts off, optional locks off and inherited GIT_* variables removed.
"""

from __future__ import annotations

import argparse
import os
import shutil
import stat
import subprocess
import sys
import tempfile

PRESERVED, UNPRESERVED, UNKNOWN = 0, 1, 2
VERDICT = {PRESERVED: "PRESERVED", UNPRESERVED: "UNPRESERVED", UNKNOWN: "UNKNOWN"}
IN_PROGRESS = ("rebase-merge", "rebase-apply", "MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD", "BISECT_LOG")
TIMEOUT, SLOW = 120, 1800                                           # seconds: one git command; an object check of a large repository


class Unknown(Exception):
    """Something could not be established. Never a pass."""


def env() -> dict:
    e = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    return e | {"GIT_TERMINAL_PROMPT": "0", "GIT_OPTIONAL_LOCKS": "0", "LC_ALL": "C"}


def git(*args: str, cwd: str, ok=(0,), stdin: str | None = None, timeout: int = TIMEOUT) -> tuple[int, str]:
    """Run git; any status outside `ok`, a timeout or a missing git is Unknown. Decisions go by the status, never by empty output."""
    try:
        run = subprocess.run(["git", *args], cwd=cwd, env=env(), input=stdin, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise Unknown(f"git {' '.join(args[:3])} in {cwd}: {type(e).__name__}") from e
    if run.returncode not in ok:
        raise Unknown(f"git {' '.join(args[:3])} in {cwd}: exit {run.returncode}: {run.stderr.strip()[:200]}")
    return run.returncode, run.stdout


def is_git_dir(path: str) -> bool:
    return os.path.isfile(os.path.join(path, "HEAD")) and os.path.isdir(os.path.join(path, "objects"))


def listing(path: str) -> list:
    try:
        return sorted(os.scandir(path), key=lambda e: e.name)
    except OSError as e:
        raise Unknown(f"cannot read {path}: {e.strerror}") from e


def under_modules(modules: str) -> list[str]:
    """Every git directory under a `modules` folder, with those of nested submodules. Anything else found there is Unknown."""
    found = []
    if not os.path.lexists(modules):
        return found
    for entry in listing(modules):
        if entry.is_symlink() or not entry.is_dir(follow_symlinks=False):
            raise Unknown(f"{entry.path}: not a folder; the list of submodule repositories may be incomplete")
        if is_git_dir(entry.path):
            found.append(entry.path)
            found += under_modules(os.path.join(entry.path, "modules"))
        else:                                                       # a submodule name with a slash: its repository is further down
            deeper = under_modules(entry.path)
            if not deeper:
                raise Unknown(f"{entry.path}: no repository in it; the list of submodule repositories may be incomplete")
            found += deeper
    return found


def checked_out(worktree: str) -> dict[str, str]:
    """git directory -> its checked-out folder, for every `.git` below the worktree's top. Does not follow symlinks."""
    found = {}

    def walk(folder: str, top: bool) -> None:
        for entry in listing(folder):
            if entry.is_symlink():
                continue
            if entry.name == ".git" and not top:
                found[os.path.realpath(git("rev-parse", "--absolute-git-dir", cwd=folder)[1].strip())] = folder
            elif entry.name != ".git" and entry.is_dir(follow_symlinks=False):
                walk(entry.path, False)
    walk(worktree, True)
    return found


def dirty(folder: str, ignored_moved: bool) -> list[str]:
    lines = git("status", "--porcelain", "--untracked-files=all", "--ignored", cwd=folder)[1].splitlines()
    kinds = {"untracked": [l for l in lines if l.startswith("??")], "ignored": [l for l in lines if l.startswith("!!")]}
    kinds["modified or staged"] = [l for l in lines if l[:2] not in ("??", "!!")]
    if ignored_moved:
        kinds.pop("ignored")
    return [f"{folder}: {len(v)} {k} ({', '.join(l[3:] for l in v[:3])}{', ...' if len(v) > 3 else ''})" for k, v in kinds.items() if v]


def repository(gitdir: str, folder: str | None, worktree: str, ignored_moved: bool) -> tuple[list[str], list[str]]:
    """(what removal would destroy, notes) for one repository the removal deletes."""
    # --work-tree: a repository whose checkout is gone still names it in its configuration, and git would stop there.
    # Nothing asked through `g` reads a working tree.
    g = lambda *a, **k: git(f"--git-dir={gitdir}", f"--work-tree={gitdir}", *a, cwd=gitdir, **k)
    where = folder or f"{gitdir} (not checked out)"
    found, notes = [], []
    if os.path.lexists(os.path.join(gitdir, "worktrees")):
        raise Unknown(f"{gitdir} has worktrees of its own: not inspected")
    found += [f"{where}: {name} present: an operation is in progress" for name in IN_PROGRESS if os.path.lexists(os.path.join(gitdir, name))]
    if folder:
        found += dirty(folder, ignored_moved)
    elif g("rev-parse", "--verify", "--quiet", "HEAD^{commit}", ok=(0, 1))[0] == 0:
        if g("diff-index", "--cached", "--quiet", "HEAD", ok=(0, 1))[0] == 1:
            found.append(f"{where}: its index holds changes that are in no commit")
    tips = []
    for remote in g("remote")[1].split():
        url = g("remote", "get-url", remote)[1].strip()
        if "://" not in url and os.path.exists(url):
            if os.path.commonpath([os.path.realpath(url), worktree]) == worktree:
                found.append(f"{where}: remote {remote} is inside the worktree: it goes with it")
                continue
            notes.append(f"{where}: remote {remote} is a path on this machine, which is no backup")
        tips += [line.split()[0] for line in g("ls-remote", "--quiet", remote)[1].splitlines() if line.strip()]
    kinds = dict(line.split()[:2] for line in g("cat-file", "--batch-check", stdin="".join(f"{t}\n" for t in tips))[1].splitlines()) if tips else {}
    here = [t for t in dict.fromkeys(tips) if kinds.get(t) == "commit"]
    lost = set(g("fsck", "--unreachable", "--no-progress", timeout=SLOW)[1].splitlines())    # a failed object check is Unknown
    dangling = [line.split()[2] for line in lost if line.startswith("unreachable commit ")]
    local = g("rev-list", "--all", "--reflog", "--stdin", stdin="".join(f"{c}\n" for c in dangling) + "".join(f"^{t}\n" for t in here))[1].split()
    if local:
        absent = [t for t in dict.fromkeys(tips) if t not in kinds or kinds[t] == "missing"]
        if absent:
            raise Unknown(f"{where}: {len(local)} commits are in no advertised tip that is in the local objects, and {len(absent)} advertised "
                          "tips are not local: fetch there, then check again")
        found.append(f"{where}: {len(local)} commits are on no remote as it answers now ({', '.join(c[:12] for c in local[:5])}"
                     f"{', ...' if len(local) > 5 else ''}): branches, a detached HEAD, stashes, reflogs or unreachable objects hold them"
                     + ("" if tips else "; it has no remote, or the remote advertises nothing"))
    return found, notes


def inspect(target: str, ignored_moved: bool = False) -> tuple[int, list[str]]:
    try:
        if not os.path.isdir(target):
            raise Unknown(f"{target} is not a folder")
        worktree = os.path.realpath(target)
        top = os.path.realpath(git("rev-parse", "--show-toplevel", cwd=worktree)[1].strip())
        if top != worktree:
            raise Unknown(f"{target} is not the top of a worktree (that is {top})")
        gitdir = os.path.realpath(git("rev-parse", "--absolute-git-dir", cwd=worktree)[1].strip())
        common = os.path.realpath(os.path.join(worktree, git("rev-parse", "--git-common-dir", cwd=worktree)[1].strip()))
        if gitdir == common:
            raise Unknown(f"{target} is the main worktree, not a linked one: this check is not for removing a checkout")
        found, notes = [], []
        if os.path.lexists(os.path.join(gitdir, "locked")):
            found.append(f"{worktree}: locked: someone asked git to keep it")
        found += [f"{worktree}: {name} present: an operation is in progress" for name in IN_PROGRESS if os.path.lexists(os.path.join(gitdir, name))]
        found += dirty(worktree, ignored_moved)
        own = git("for-each-ref", "--format=%(objectname)", "refs/bisect/", "refs/rewritten/", "refs/worktree/", cwd=worktree)[1].split()
        if git("rev-parse", "--verify", "--quiet", "HEAD^{commit}", cwd=worktree, ok=(0, 1))[0] == 0:
            own += ["HEAD"] + git("reflog", "show", "--format=%H", "HEAD", cwd=worktree)[1].split()
        kept = git("for-each-ref", "--format=%(objectname)", "refs/heads/", "refs/tags/", "refs/remotes/", "refs/backup/", cwd=worktree)[1].split()
        only_here = git("rev-list", "--stdin", cwd=worktree, stdin="".join(f"{c}\n" for c in own) + "".join(f"^{k}^{{commit}}\n" for k in dict.fromkeys(kept)), ok=(0, 128))
        if only_here[0] != 0:                                       # a tag of something that is not a commit: ask again without the tags
            kept = git("for-each-ref", "--format=%(objectname)", "refs/heads/", "refs/remotes/", "refs/backup/", cwd=worktree)[1].split()
            only_here = git("rev-list", "--stdin", cwd=worktree, stdin="".join(f"{c}\n" for c in own) + "".join(f"^{k}\n" for k in dict.fromkeys(kept)))
        if only_here[1].split():
            commits = only_here[1].split()
            found.append(f"{worktree}: {len(commits)} commits are held only by this worktree's HEAD, its reflog or its own refs "
                         f"({', '.join(c[:12] for c in commits[:5])}): no branch of the repository keeps them")
        folders = checked_out(worktree)
        repos = dict.fromkeys(os.path.realpath(p) for p in under_modules(os.path.join(gitdir, "modules")))
        for path in folders:
            inside = any(os.path.commonpath([path, base]) == base for base in (worktree, gitdir))
            if not inside:
                raise Unknown(f"{folders[path]} keeps its repository at {path}, outside this worktree: not a submodule of it")
            repos.setdefault(path)
            for deeper in under_modules(os.path.join(path, "modules")):      # an embedded repository keeps its submodules' repositories in itself
                repos.setdefault(os.path.realpath(deeper))
        for path in repos:
            if not is_git_dir(path):
                raise Unknown(f"{path} is not a repository git recognises")
            f, n = repository(path, folders.get(path), worktree, ignored_moved)
            found, notes = found + f, notes + n
        lines = [f"repositories inspected: {len(repos)} ({sum(p in folders for p in repos)} checked out, {sum(p not in folders for p in repos)} not)"]
        return (UNPRESERVED if found else PRESERVED), lines + [f"note: {n}" for n in notes] + [f"would be destroyed: {f}" for f in found]
    except Unknown as e:
        return UNKNOWN, [f"could not establish: {e}"]


# --- self-test: disposable repositories only -------------------------------------------------------------------------------------------

def self_test() -> list[str]:
    failures: list[str] = []
    base = tempfile.mkdtemp(prefix="worktree-check-")
    ident = ("-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "protocol.file.allow=always", "-c", "init.defaultBranch=main")
    alone = env() | {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}     # the fixtures are built without this machine's git settings

    def run(*args: str, cwd: str, ok=(0,)) -> str:
        r = subprocess.run(["git", *ident, *args], cwd=cwd, env=alone, capture_output=True, text=True, timeout=TIMEOUT)
        if r.returncode not in ok:
            raise RuntimeError(f"fixture: git {' '.join(args)} in {cwd}: exit {r.returncode}: {r.stderr.strip()[:300]}")
        return r.stdout

    def commit(repo: str, name: str, text: str = "x") -> None:
        with open(os.path.join(repo, name), "w") as f:
            f.write(text)
        run("add", "--", name, cwd=repo)
        run("commit", "-q", "-m", name, cwd=repo)

    count = [0]

    def fixture() -> tuple[str, str, str, str]:
        """A project with submodule `lib`, which has submodule `inner`; a linked worktree with both initialised. Returns
        (root, worktree, its lib folder, its inner folder). The remotes are folders beside it."""
        count[0] += 1
        root = os.path.join(base, f"f{count[0]}")
        for name in ("inner", "lib", "main"):
            os.makedirs(os.path.join(root, name))
            run("init", "-q", cwd=os.path.join(root, name))
        commit(os.path.join(root, "inner"), "i.txt")
        commit(os.path.join(root, "lib"), "l.txt")
        run("submodule", "--quiet", "add", os.path.join(root, "inner"), "inner", cwd=os.path.join(root, "lib"))
        run("commit", "-q", "-m", "inner", cwd=os.path.join(root, "lib"))
        commit(os.path.join(root, "main"), "m.txt")
        with open(os.path.join(root, "main", ".gitignore"), "w") as f:
            f.write("*.log\n")
        run("add", ".gitignore", cwd=os.path.join(root, "main"))
        run("submodule", "--quiet", "add", os.path.join(root, "lib"), "lib", cwd=os.path.join(root, "main"))
        run("commit", "-q", "-m", "lib", cwd=os.path.join(root, "main"))
        wt = os.path.join(root, "wt")
        run("worktree", "add", "-q", "-b", "side", wt, cwd=os.path.join(root, "main"))
        run("submodule", "--quiet", "update", "--init", "--recursive", cwd=wt)
        for remote in ("inner", "lib"):                             # so that a push to the remote's checked-out branch is accepted
            run("config", "receive.denyCurrentBranch", "ignore", cwd=os.path.join(root, remote))
        return root, wt, os.path.join(wt, "lib"), os.path.join(wt, "lib", "inner")

    def judge(what: str, wt: str, want: int, said: str = "", **kw) -> None:
        """The verdict, and what a removal gated on it does: `worktree_check.py WT && git worktree remove --force WT`."""
        modules = git("rev-parse", "--absolute-git-dir", cwd=wt)[1].strip()
        code, lines = inspect(wt, **kw)
        text = "\n".join(lines)
        if code != want or said not in text:
            failures.append(f"{what}: {VERDICT[code]}, wanted {VERDICT[want]}" + (f" naming {said!r}" if said else "") + f": {text[:400]}")
        had_modules = os.path.isdir(os.path.join(modules, "modules"))
        if code == PRESERVED:
            run("worktree", "remove", "--force", wt, cwd=os.path.dirname(wt) + "/main")
        if want == PRESERVED and os.path.exists(wt):
            failures.append(f"{what}: the gated removal did not remove a preserved worktree")
        if want != PRESERVED and not (os.path.isdir(wt) and os.path.isdir(os.path.join(modules, "modules")) == had_modules and had_modules):
            failures.append(f"{what}: the worktree or its submodule repositories did not survive the gated removal")

    try:
        root, wt, lib, inner = fixture()
        plain = subprocess.run(["git", "worktree", "remove", wt], cwd=root + "/main", env=env(), capture_output=True, text=True)
        if plain.returncode == 0 or "submodules" not in plain.stderr:
            failures.append(f"git no longer refuses to remove a worktree with initialised submodules as the procedure describes: exit {plain.returncode}: {plain.stderr.strip()}")
        each = run("submodule", "foreach", "--quiet", "--recursive", "echo $displaypath", cwd=wt).split()
        if each != ["lib", "lib/inner"]:
            failures.append(f"fixture: submodule foreach saw {each}")
        run("switch", "-q", "main", cwd=lib)
        commit(lib, "pushed.txt")
        run("push", "-q", "origin", "main", cwd=lib)
        run("add", "lib", cwd=wt)                                   # the project records the submodule's new commit, on a branch it keeps
        run("commit", "-q", "-m", "lib moved", cwd=wt)
        judge("clean, with a submodule commit that was pushed", wt, PRESERVED, "repositories inspected: 2 (2 checked out, 0 not)")

        _, wt, lib, _ = fixture()
        run("switch", "-q", "-c", "local", cwd=lib)
        commit(lib, "local.txt")
        judge("initialised submodule, unpushed commit on a branch", wt, UNPRESERVED, "1 commits are on no remote")

        _, wt, lib, _ = fixture()
        run("switch", "-q", "-c", "local", cwd=lib)
        commit(lib, "local.txt")
        run("checkout", "-q", "--detach", "origin/main", cwd=lib)
        run("submodule", "--quiet", "deinit", "--all", cwd=wt)
        if run("status", "--porcelain", cwd=wt).strip() or run("submodule", "foreach", "--quiet", "--recursive", "echo $displaypath", cwd=wt).strip():
            failures.append("fixture: the deinitialised case is not the reported one (the parent is not clean, or foreach still visits a submodule)")
        judge("deinitialised submodule, unpushed commit in the git directory that stayed", wt, UNPRESERVED, "not checked out): 1 commits are on no remote")

        _, wt, lib, _ = fixture()
        run("submodule", "--quiet", "deinit", "--all", cwd=wt)
        judge("deinitialised submodules, nothing local", wt, PRESERVED, "(0 checked out, 2 not)")

        _, wt, lib, _ = fixture()
        with open(os.path.join(lib, "l.txt"), "w") as f:
            f.write("staged")
        run("add", "l.txt", cwd=lib)
        run("submodule", "--quiet", "deinit", "--force", "--all", cwd=wt)
        judge("a staged change left in the index of a submodule deinitialised by force", wt, UNPRESERVED, "its index holds changes")

        _, wt, _, inner = fixture()
        run("switch", "-q", "-c", "local", cwd=inner)
        commit(inner, "deep.txt")
        judge("nested submodule, unpushed commit", wt, UNPRESERVED, "lib/inner: 1 commits")

        _, wt, lib, inner = fixture()
        run("switch", "-q", "-c", "local", cwd=inner)
        commit(inner, "deep.txt")
        run("checkout", "-q", "--detach", "origin/main", cwd=inner)
        run("submodule", "--quiet", "deinit", "--all", cwd=lib)
        judge("nested submodule deinitialised, unpushed commit in its git directory", wt, UNPRESERVED, "modules/inner (not checked out): 1 commits")

        _, wt, lib, _ = fixture()
        commit(lib, "detached.txt")                                 # a submodule is checked out detached: this commit is on no branch
        judge("detached HEAD with a commit of its own", wt, UNPRESERVED, "1 commits are on no remote")

        _, wt, lib, _ = fixture()
        with open(os.path.join(lib, "l.txt"), "w") as f:
            f.write("changed")
        run("stash", "-q", cwd=lib)
        judge("a stash in a submodule, tree clean", wt, UNPRESERVED, "commits are on no remote")

        _, wt, lib, _ = fixture()
        commit(lib, "gone.txt")
        run("checkout", "-q", "--detach", "origin/main", cwd=lib)
        judge("a commit only the reflog holds", wt, UNPRESERVED, "1 commits are on no remote")
        run("reflog", "expire", "--expire=now", "--all", cwd=lib)
        judge("a commit nothing refers to any more (unreachable object)", wt, UNPRESERVED, "1 commits are on no remote")

        _, wt, lib, _ = fixture()
        run("switch", "-q", "main", cwd=lib)
        commit(lib, "never-pushed.txt")
        run("update-ref", "refs/remotes/origin/main", "HEAD", cwd=lib)
        if run("rev-list", "--count", "--all", "--not", "--remotes", cwd=lib).strip() != "0":
            failures.append("fixture: the stale-tracking-ref case does not fool a check against --remotes")
        judge("a remote-tracking ref that claims a push which never happened", wt, UNPRESERVED, "1 commits are on no remote")

        root, wt, lib, _ = fixture()
        commit(os.path.join(root, "lib"), "newer.txt")              # the remote moved on; nothing local is unpushed
        judge("the remote moved on and this clone never fetched: nothing can be shown without a fetch", wt, UNKNOWN, "fetch there, then check again")
        run("fetch", "-q", "origin", cwd=lib)
        judge("the same after a fetch", wt, PRESERVED)

        root, wt, lib, _ = fixture()
        commit(os.path.join(root, "lib"), "newer.txt")
        run("switch", "-q", "-c", "local", cwd=lib)
        commit(lib, "local.txt")
        judge("local commits, and advertised tips that are not in the local objects", wt, UNKNOWN, "fetch there, then check again")

        root, wt, _, _ = fixture()
        os.rename(os.path.join(root, "lib"), os.path.join(root, "lib-moved"))
        judge("a remote that does not answer", wt, UNKNOWN, "ls-remote")

        _, wt, lib, _ = fixture()
        run("remote", "remove", "origin", cwd=lib)
        judge("a submodule with no remote at all", wt, UNPRESERVED, "it has no remote")

        _, wt, _, _ = fixture()
        modules = os.path.join(git("rev-parse", "--absolute-git-dir", cwd=wt)[1].strip(), "modules")
        os.makedirs(os.path.join(modules, "stray"))
        judge("an entry under modules that is not a repository", wt, UNKNOWN, "may be incomplete")

        _, wt, lib, _ = fixture()
        libgit = git("rev-parse", "--absolute-git-dir", cwd=lib)[1].strip()
        os.rename(os.path.join(libgit, "packed-refs"), os.path.join(libgit, "packed-refs.x")) if os.path.exists(os.path.join(libgit, "packed-refs")) else None
        shutil.rmtree(os.path.join(libgit, "refs"))
        os.remove(os.path.join(libgit, "HEAD"))
        judge("a submodule git directory git cannot open", wt, UNKNOWN)

        if os.geteuid() != 0:
            _, wt, _, _ = fixture()
            modules = os.path.join(git("rev-parse", "--absolute-git-dir", cwd=wt)[1].strip(), "modules")
            os.chmod(modules, 0)
            try:
                judge_code, judge_lines = inspect(wt)
            finally:
                os.chmod(modules, stat.S_IRWXU)
            if judge_code != UNKNOWN:
                failures.append(f"an unreadable modules folder: {VERDICT[judge_code]}: {judge_lines}")

        _, wt, _, _ = fixture()
        open(os.path.join(wt, "new.txt"), "w").close()
        judge("an untracked file in the worktree", wt, UNPRESERVED, "1 untracked (new.txt)")

        _, wt, lib, _ = fixture()
        open(os.path.join(lib, "new.txt"), "w").close()
        judge("an untracked file in a submodule", wt, UNPRESERVED, "lib: 1 untracked")

        _, wt, _, inner = fixture()
        with open(os.path.join(inner, "i.txt"), "w") as f:
            f.write("edited")
        judge("a modified file in a nested submodule", wt, UNPRESERVED, "inner: 1 modified or staged")

        _, wt, _, _ = fixture()
        open(os.path.join(wt, "run.log"), "w").close()
        judge("an ignored file, not declared moved", wt, UNPRESERVED, "1 ignored (run.log)")
        judge("an ignored file, declared disposable", wt, PRESERVED, ignored_moved=True)

        root, wt, _, _ = fixture()
        run("worktree", "lock", wt, cwd=root + "/main")
        judge("a locked worktree", wt, UNPRESERVED, "locked")

        root, wt, _, _ = fixture()
        run("checkout", "-q", "--detach", cwd=wt)
        commit(wt, "wt-only.txt")
        judge("a commit only the worktree's detached HEAD holds", wt, UNPRESERVED, "held only by this worktree")
        run("switch", "-q", "side", cwd=wt)
        judge("a commit only the worktree's own reflog holds", wt, UNPRESERVED, "held only by this worktree")

        root, wt, _, _ = fixture()
        commit(wt, "on-branch.txt")                                 # on branch `side`, which the repository keeps
        judge("a commit on the worktree's branch, kept by the repository", wt, PRESERVED)

        root, wt, _, _ = fixture()
        clone = os.path.join(wt, "vendor")
        run("clone", "-q", os.path.join(root, "inner"), clone, cwd=root)
        commit(clone, "in-clone.txt")
        code, lines = inspect(wt)
        if code != UNPRESERVED or "vendor: 1 commits" not in "\n".join(lines):
            failures.append(f"a clone left inside the worktree with a commit of its own: {VERDICT[code]}: {lines}")

        root, wt, _, _ = fixture()
        clone = os.path.join(wt, "vendor.log")                      # ignored by the project, so only its own content can stop the removal
        run("clone", "-q", "--recurse-submodules", os.path.join(root, "lib"), clone, cwd=root)
        judge("an ignored clone with a submodule, nothing local", wt, PRESERVED, "repositories inspected: 4", ignored_moved=True)
        root, wt, _, _ = fixture()
        clone = os.path.join(wt, "vendor.log")
        run("clone", "-q", "--recurse-submodules", os.path.join(root, "lib"), clone, cwd=root)
        run("switch", "-q", "-c", "local", cwd=os.path.join(clone, "inner"))
        commit(os.path.join(clone, "inner"), "deep.txt")
        run("checkout", "-q", "--detach", "origin/main", cwd=os.path.join(clone, "inner"))
        run("submodule", "--quiet", "deinit", "--all", cwd=clone)
        code, lines = inspect(wt, ignored_moved=True)
        if code != UNPRESERVED or "modules/inner (not checked out): 1 commits" not in "\n".join(lines):
            failures.append(f"a clone inside the worktree whose deinitialised submodule holds an unpushed commit: {VERDICT[code]}: {lines}")

        root, wt, _, _ = fixture()
        for target, want, said in ((os.path.join(root, "main"), UNKNOWN, "main worktree"), (os.path.join(wt, "lib"), UNKNOWN, ""),
                                   (os.path.join(root, "nowhere"), UNKNOWN, "not a folder"), (base, UNKNOWN, "")):
            code, lines = inspect(target)
            if code != want or said not in "\n".join(lines):
                failures.append(f"{os.path.basename(target)}: {VERDICT[code]}, wanted {VERDICT[want]}: {lines}")
        os.environ["GIT_DIR"] = os.path.join(root, "inner", ".git")  # an inherited GIT_DIR must not redirect the inspection
        try:
            code, lines = inspect(wt)
        finally:
            del os.environ["GIT_DIR"]
        if code != PRESERVED or "2 checked out" not in lines[0]:
            failures.append(f"with GIT_DIR set in the environment: {VERDICT[code]}: {lines}")
        for argv, want in (([wt], 0), ([wt, "--ignored-moved"], 0), ([os.path.join(root, "main")], 2), ([], 2), (["--help"], 0), ([wt, "--force"], 2)):
            r = subprocess.run([sys.executable, os.path.abspath(__file__), *argv], capture_output=True, text=True, timeout=600)
            if r.returncode != want or (argv == [wt] and "WORKTREE_CHECK PRESERVED" not in r.stdout):
                failures.append(f"command line {argv}: exit {r.returncode}, wanted {want}: {(r.stdout + r.stderr)[-200:]}")
        if not os.path.isdir(wt):
            failures.append("the tool removed a worktree: it must only inspect")
    except (RuntimeError, Unknown, OSError) as e:
        failures.append(f"self-test could not run: {e}")
    finally:
        shutil.rmtree(base, ignore_errors=True)
    return failures


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="worktree_check.py", allow_abbrev=False, description="Would removing this linked worktree destroy work that exists "
                                 "nowhere else? Inspects the worktree and every repository the removal deletes; removes nothing.",
                                 epilog="exit 0 PRESERVED, 1 UNPRESERVED, 2 UNKNOWN or a usage error. UNKNOWN is not a pass.")
    ap.add_argument("worktree", nargs="?", help="the top folder of a linked worktree")
    ap.add_argument("--ignored-moved", action="store_true", help="ignored evidence was moved out and what is left ignored is disposable: do not report ignored files")
    ap.add_argument("--self-test", action="store_true", help="check the tool against disposable repositories")
    args = ap.parse_args(argv)
    if args.self_test:
        failures = self_test()
        print("worktree_check.py self-test: " + ("ok" if not failures else f"{len(failures)} FAILED"), f"(git {git('version', cwd='.')[1].split()[2]})")
        for f in failures:
            print(f"  {f}")
        return 1 if failures else 0
    if not args.worktree:
        ap.error("a worktree is needed")
    code, lines = inspect(args.worktree, args.ignored_moved)
    for line in lines:
        print(line)
    print(f"WORKTREE_CHECK {VERDICT[code]}" + ("" if code == PRESERVED else ": do not remove"))
    return code


if __name__ == "__main__":
    if sys.platform not in ("darwin", "linux"):
        print(f"NOTE: unsupported and untested on {sys.platform}", file=sys.stderr)
    sys.exit(main())
