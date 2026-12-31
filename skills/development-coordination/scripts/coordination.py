#!/usr/bin/env python3
"""Coordinate cooperating coding agents in one shared git checkout: claims, ownership transfer and activity checks.

    coordination.py acquire  --scope SCOPE --intent TEXT [--mode exclusive|shared] [--ttl MIN] [--agent NAME]
    coordination.py renew    --id ID [--ttl MIN]                       (the current holder only)
    coordination.py release  --id ID                                   (the current holder only)
    coordination.py transfer --id ID [--to REQUEST] [--ttl MIN]        (offer, addressed to one requesting session)
    coordination.py accept   --id ID [--agent NAME]                    (request the offer; take over once addressed)
    coordination.py adopt    --id ID [--agent NAME]                    (recovery once the holder has provably died)
    coordination.py status
    coordination.py check    [--scope S] [--claim ID] [--disruptive [--own PATH]... | --commit --own PATH [--own PATH]... |
                             --destructive] [--own-preexisting PATH]... [--all]
    coordination.py guard    [the options of check] -- COMMAND...      (runs COMMAND only when the check is idle)
    coordination.py gate     [--kind ref|destructive] [--branch NAME]...   (claims only, fast: what the hooks ask)
    coordination.py hook     NAME [ARGS...]                            (called by the installed git hooks)
    coordination.py install-hooks | uninstall-hooks                    (writes, or removes, the git hooks of one checkout)
    coordination.py archive-stale [--dead]
    coordination.py migrate                                            (claims of an earlier revision: drop their tokens)
    coordination.py --self-test
Every command takes [--repo DIR]; all but status, archive-stale and migrate take [--holder-pid PID]. A claim is named
by its public ID; no command prints, takes or stores a secret an agent could copy.

SCOPE is `checkout`, `branch=NAME`, `paths=GLOB[,GLOB...]` or `resource=ID[@PATH]`, relative to the checkout root.
Exit status: 0 granted, idle or done; 1 conflict, busy or requested (accept: the holder addresses the offer next);
2 unknown, refused, unavailable or error. `guard` returns
COMMAND's own status once the check is idle, and never starts it otherwise.

What this enforces, and what it does not:
- Every registry change runs inside one critical section: an exclusive advisory `fcntl.flock` on
  `.agent-state/claims.lock`, non-blocking with a bounded retry, held only for check-and-publish. The lock file is never
  deleted or replaced. Cooperating agents never both hold overlapping claims, and a transfer leaves no window.
- Ownership is the verified process identity (host, boot, PID, process start time) of the session's long-lived process.
  One identity, two authorities: renew, release, transfer, --claim and the activity check need the holder's exact
  identity (holder_problem: no relay or nested agent); the gate and the hooks let the holder's own git commands through
  (gate_problem: the holder is an ancestor, nothing nearer holds a claim). A runtime that runs several sessions from one
  process (Codex: CODEX_THREAD_ID) is held as runtime process plus a digest of the thread, version 3 claims, provided
  the runtime itself does not carry the thread ID (read exactly, never from ps); the ID is never stored or printed.
  A claim ID is public: it names a claim; renew, release, transfer and --claim need the holder's identity, adopt a
  provably dead holder, and accept an open offer the holder addressed to the caller's own process. A successor asks
  first: `accept` against an offer addressed to nobody records a request (a public request ID with the caller's
  process identity) and takes nothing; the holder then addresses the offer to that request (`transfer --to`). Only the
  process the offer names can accept it; the claim ID, the request ID and --agent decide nothing, and --holder-pid
  names only this process or an ancestor. An addressed offer stays reserved for its recipient until it lapses, even
  after the holder exits. An offer nobody was addressed to dies with its holder: `adopt` recovers the claim at once and
  clears the offer and its credential in the same locked update. Each offer also gets a random secret in
  `.agent-state/credentials/<id>.transfer` (mode 0600, in a 0700 directory, never followed through a symlink) whose
  SHA-256 the claim records: it marks an offer this revision made (an earlier revision printed its token, so such an
  offer is never accepted) and never appears in output, arguments or records. This protects against accidents,
  mistaken sessions and transcript leaks, not against a hostile process of the same OS user, which can read and write
  `.agent-state/` like this tool does. Claims written by an earlier revision (version 1, with a session token) are
  read and honoured by identity; their token is never printed or accepted, and any write, or `migrate`, drops it.
- A claim is stale only when it has expired, its holder is established to be dead and no transfer is pending.
- Anything that cannot be inspected or relied on (a malformed record, an unexpected registry file, a symlinked or
  git-tracked registry, a lock timeout, no `fcntl`, a network or unidentified filesystem, an isolated PID namespace,
  partial process visibility) yields unknown: never a grant, never "idle".
- The activity check reuses `path_in_use.py` (a generated copy of `workspace-housekeeping`'s): working directories and
  open files of every readable process. It excludes only this session's own processes: its holder (found through
  ancestry and validated as a session boundary) and the holder's descendants. It never excludes a process by name.
  A process's presence is not a conflict: an idle terminal, an open or resumed agent session, read-only work. What
  conflicts is what the evidence shows: a file in the scope open for writing (or whose access mode cannot be read),
  and, for a plain disruptive check, a process tree still working (running, or starting and ending processes) after a
  brief resampling. A commit of declared paths (`--commit`) and an ordinary check are not blocked by work that writes
  nothing in the scope; a branch switch, reset or other disruptive step is, even with declared paths. A destructive
  check is busy while any process is in the scope. Claims, git operations in progress and uncommitted work are checked
  as before.
- A claim file is bounded. `acquire` records the uncommitted paths present when the claim is taken (`preexisting`,
  kept through renewal and transfer); beyond PREEXISTING_LIMIT entries the deepest paths are replaced by their
  directory, which then stands for everything beneath it, so the record only ever covers more. Nothing larger than
  MAX_CLAIM_BYTES is written; a larger claim written by an earlier revision is still read, renewed and released.
- The holder found automatically must have been running for MIN_HOLDER_AGE seconds: a `timeout`, `make` or script
  between the session and this tool would otherwise become the holder and end at once, leaving a claim nobody can
  renew. `--holder-pid` names a holder explicitly, at any age.
- `gate` and the git hooks ask one fast question: does another session's claim cover this checkout or branch, or is
  the registry unreadable? They need no claim of the caller's own and scan no open files; whose a claim is, they judge
  by delegated authority (gate_problem), which never renews or releases. A hook refuses by exiting
  non-zero, which git enforces for whoever runs it; `git -c core.hooksPath=`, an unhooked clone and commands that are
  not git are not covered. `reference-transaction` is not skipped by `--no-verify`. A hook protects refs, not files:
  git rewrites the working tree before it updates a ref, so a refused `reset --hard`, branch switch or stash has
  already changed files. Such commands are stopped before they start only by `guard` or an agent's command gate. Declared paths among them are refused unless acknowledged with `--own-preexisting`; for a commit only,
  undeclared ones are preserved instead of blocking. A commit check also requires that what is staged lies within the
  declared paths.
- The check is read-only: it creates no registry, runs git without optional locks and writes no bytecode.
Standard library only; tested on macOS and Linux. On Windows, claims are unavailable and the result is unknown.
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import importlib.util
import json
import os
import re
import secrets
import shlex
import shutil
import signal
import socket
import stat
import subprocess
import sys
import tempfile
import time
import unicodedata
from contextlib import contextmanager
from pathlib import Path, PurePosixPath

sys.dont_write_bytecode = True                       # never write bytecode next to an installed skill
try:
    import fcntl
except ImportError:                                   # Windows: claims are unavailable, never faked
    fcntl = None

STATE = ".agent-state"
CLAIM_ID = re.compile(r"^\d{8}T\d{6}Z-[0-9a-f]{8}$")
CLAIM_VERSION = 2                                     # 1: an earlier revision's, with a session token; read, never written
SECRET = re.compile(r"^[0-9a-f]{64}$")                # a transfer credential, as stored in its private file
REQUEST_ID = re.compile(r"^r-[0-9a-f]{8}$")           # a successor's request for an open offer: public, no authority
MAX_REQUESTS = 8                                      # open requests one offer keeps, one per live session
MAX_AGENT_LABEL = 64                                  # a self-declared label, as a request records it
RETIRED = {"--session": "claims are no longer tied to a token: this session's process identity is its authority. "
                        "Name a claim with --claim ID (check, guard) or --id ID (renew, release, transfer, adopt)",
           "--transfer-token": "accept --id ID reads the offer's credential from this checkout's private state"}
TMP_PREFIX = ".tmp-"
METADATA_FILES = {".DS_Store"}                        # harmless filesystem metadata: reported, never deleted
MAX_CLAIM_BYTES = 65536                               # the most `publish` writes
MAX_CLAIM_READ_BYTES = 16 * 1024 * 1024               # larger claims of earlier revisions stay readable and releasable
PREEXISTING_LIMIT = 400                               # recorded paths; beyond it they collapse to directories
MIN_HOLDER_AGE = 10.0                                 # seconds a process found automatically must have been running
THREAD_MARKERS = {"CODEX_THREAD_ID": ("CODEX_SESSION_ID", "CODEX_TOOL_CALL_ID")}   # a runtime that serves several
# sessions from one process names each command's thread with the key; its companions name that runtime without a thread
RUNTIME_VARIABLES = tuple(THREAD_MARKERS) + tuple(c for cs in THREAD_MARKERS.values() for c in cs)
DIGEST_DOMAIN = "agent-skills.development-coordination.runtime-session.v3"
MAX_MARKER_VALUE = 256
HOOKS = ("pre-commit", "pre-merge-commit", "pre-rebase", "pre-push", "reference-transaction")
HOOK_MARK = "# agent-skills coordination gate"
# Refs a claim protects: a transaction that touches one is gated. Branches are judged by name against branch claims;
# HEAD is the current branch; tags answer only to a claim on the whole checkout. Every other namespace is exempt:
# refs/remotes/ (a fetch), refs/stash, refs/notes/, refs/original/, refs/bisect/, and pseudo-refs such as ORIG_HEAD.
PROTECTED_REFS = ("HEAD", "refs/heads/", "refs/tags/")
ANY_BRANCH = "*"                                      # a target that cannot be named: every branch claim applies
DISPLAY_LIMIT = 10
GLOB_CHARS = set("*?[")
NO_TTY = {"", "?", "??", "-"}
SETTLE_ROUNDS, SETTLE_INTERVAL = 3, 0.5           # resampling of processes seen working
WRAPPER = re.compile(r"^(?:\S*/)?(?:(?:sh|bash|zsh|dash|ksh|fish)\s+-[A-Za-z]*c\b|env(?:\s|$))")
NETWORK_FS = {"nfs", "nfs4", "cifs", "smbfs", "smb3", "afpfs", "webdav", "fuse.sshfs", "sshfs", "9p", "ncpfs",
              "glusterfs", "ceph", "lustre", "fuse.rclone", "davfs"}
GIT_IN_PROGRESS = {"index.lock": "a git command holds the index lock", "MERGE_HEAD": "a merge is in progress",
                   "CHERRY_PICK_HEAD": "a cherry-pick is in progress", "REVERT_HEAD": "a revert is in progress",
                   "BISECT_LOG": "a bisect is in progress", "rebase-merge": "a rebase is in progress",
                   "rebase-apply": "a rebase or am is in progress"}
VISIBILITY_RANK = ("complete", "owner-complete", "not checked", "partial", "failed")
COMPLETE = ("complete", "owner-complete")
HERE = Path(__file__).resolve().parent


class Unknown(Exception):
    """Something needed for a safe answer cannot be established. Never treated as success."""


class Usage(Exception):
    """An invalid request."""


# ------------------------------------------------------------------------------------------------------ basics

def utcnow() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0)


def stamp(t: datetime.datetime) -> str:
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_stamp(value) -> datetime.datetime | None:
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", value):
        return None
    try:
        return datetime.datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.timezone.utc)
    except ValueError:
        return None


def strict_json(text: str):
    def pairs(items):
        out = {}
        for key, value in items:
            if key in out:
                raise ValueError(f"duplicate key {key!r}")
            out[key] = value
        return out
    return json.loads(text, object_pairs_hook=pairs)


def git(root: Path, *args: str) -> subprocess.CompletedProcess:
    """git without optional locks, so read-only commands never rewrite the index."""
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, timeout=60,
                          env={**os.environ, "GIT_OPTIONAL_LOCKS": "0"})


def checkout_root(repo) -> Path:
    try:
        r = git(Path(repo), "rev-parse", "--show-toplevel")
    except (OSError, subprocess.SubprocessError) as e:
        raise Unknown(f"git is not available: {e}")
    if r.returncode != 0 or not r.stdout.strip():
        raise Usage(f"{repo} is not inside a git checkout")
    return Path(r.stdout.strip()).resolve()


# ------------------------------------------------------------------------------------- processes and identity

def process_table() -> dict[int, tuple[int, str, str, str]]:
    """{pid: (ppid, controlling terminal, command, state)} for every process; state is `ps`'s STAT, whose flags mark a
    session leader (`s`) and the foreground process group of its terminal (`+`) on macOS and Linux alike."""
    try:
        r = subprocess.run(["ps", "-A", "-o", "pid=,ppid=,tty=,stat=,command="], capture_output=True, text=True,
                           timeout=30)
    except (OSError, subprocess.SubprocessError) as e:
        raise Unknown(f"the process table cannot be read: {e}")
    table = {}
    for line in r.stdout.splitlines():
        parts = line.strip().split(None, 4)
        if len(parts) >= 4 and parts[0].isdigit() and parts[1].isdigit():
            table[int(parts[0])] = (int(parts[1]), parts[2], parts[4] if len(parts) > 4 else "", parts[3])
    if r.returncode != 0 or not table:
        raise Unknown("the process table cannot be read")
    return table


def work(pid: int, before: dict, after: dict) -> str | None:
    """Why pid's process tree worked between two process snapshots, or None if it stayed quiet: the same processes on
    both sides, none running (`ps` STAT R) or in uninterruptible wait (D, U). Name-free; also catches PID reuse."""
    if pid not in before or pid not in after or before[pid][2] != after[pid][2]:
        return "it started, ended or changed during the check"
    tree = {pid} | descendants(pid, after)
    if tree != {pid} | descendants(pid, before):
        return "its processes started or ended others during the check"
    for p in sorted(tree):
        if before[p][3][:1] in "RDU" or after[p][3][:1] in "RDU":
            return f"process {p} was running during the check"
    return None


MAPPED = {"txt", "mem", "rtd", "mmap", "ltx"}         # program text and mapped files: read


def open_modes(pids, lsof: str = "lsof") -> dict[tuple[int, str, str], str]:
    """{(pid, fd, name): access mode} for the open files of pids, from lsof's `a` field ("r", "w", "u", or "" when
    lsof gives none). Records lsof cannot read are simply absent: their callers treat an absent mode as writing."""
    try:
        r = subprocess.run([lsof, "-w", "-n", "-P", "-a", "-p", ",".join(str(p) for p in sorted(pids)), "-F", "pfan"],
                           capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return {}
    modes, pid, fd, mode = {}, None, None, ""
    for line in r.stdout.splitlines():
        tag, val = line[:1], line[1:]
        if tag == "p":
            pid = int(val) if val.isdigit() else None
        elif tag == "f":
            fd, mode = val, ""
        elif tag == "a":
            mode = val.strip()
        elif tag == "n" and pid is not None and fd is not None:
            modes[(pid, fd, val)] = mode
    return modes


def write_reason(pid: int, rows, modes: dict) -> str | None:
    """Why pid writes in the scope, or None. rows: its (command, fd, name) entries in the scope. A working directory or
    a mapped file is not a write; a descriptor opened for reading is not; an absent or unrecognized mode counts as one."""
    for _, fd, name in rows:
        if fd == "cwd" or fd in MAPPED:
            continue
        mode = modes.get((pid, fd, name))
        if mode != "r":
            return f"has {name} open for writing" if mode in ("w", "u") else \
                f"has {name} open ({fd}) and its access mode cannot be read: counted as writing"
    return None


def ancestry(pid: int, table: dict) -> list[int]:
    chain, seen = [], set()
    while pid in table and pid > 1 and pid not in seen:
        chain.append(pid)
        seen.add(pid)
        pid = table[pid][0]
    return chain


def descendants(pid: int, table: dict) -> set[int]:
    children: dict[int, list[int]] = {}
    for child, row in table.items():
        children.setdefault(row[0], []).append(child)
    out, todo = set(), [pid]
    while todo:
        for child in children.get(todo.pop(), []):
            if child not in out:
                out.add(child)
                todo.append(child)
    return out


def broad_reason(pid: int, table: dict, claims=(), chain=(), terminals: bool = True) -> str | None:
    """Why pid cannot stand for one session (and so must not own its descendants), or None.

    Name-free tests: a session boundary hosts no controlling terminal other than its own and those of this session's
    own chain (terminal multiplexers, IDEs and terminal applications host others), and contains no other registered
    claim holder (sibling agents that coordinate)."""
    allowed = {table[pid][1]} | {table[p][1] for p in chain if p in table}   # its own terminal and this session's ptys
    below = descendants(pid, table)
    for d in sorted(below):
        tty = table[d][1]
        if terminals and tty not in NO_TTY and tty not in allowed:
            return f"it hosts another terminal ({tty}, process {d})"
    for claim in claims:
        other = claim["holder"]["pid"]
        if other and other in below and other not in chain:
            return f"it contains another session's claim holder (process {other})"
    return None


def process_age(pid: int) -> float | None:
    """Seconds since pid started, from `ps -o etime=` ([[DD-]HH:]MM:SS); None when it cannot be read."""
    try:
        r = subprocess.run(["ps", "-o", "etime=", "-p", str(pid)], capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    m = re.fullmatch(r"(?:(?:(\d+)-)?(\d+):)?(\d+):(\d+)", r.stdout.strip())
    if r.returncode != 0 or not m:
        return None
    d, h, mi, sec = (int(x or 0) for x in m.groups())
    return float(((d * 24 + h) * 60 + mi) * 60 + sec)


def process_environment(pid: int) -> dict[str, bytes] | None:
    """Exactly the environment pid started with, or None when it cannot be read (another user's process, a protected
    one, a process gone). Linux: /proc/PID/environ. macOS: sysctl KERN_PROCARGS2, which keeps arguments and environment
    apart; `ps -E` runs them together, so a process's arguments could pass for its environment. Never printed."""
    if sys.platform.startswith("linux"):
        try:
            data = Path(f"/proc/{pid}/environ").read_bytes()
        except OSError:
            return None
        return {k.decode(errors="replace"): v for k, s, v in (e.partition(b"=") for e in data.split(b"\0")) if s}
    if sys.platform != "darwin":
        return None
    try:
        import ctypes
        import ctypes.util
        libc = ctypes.CDLL(ctypes.util.find_library("c"), use_errno=True)
        mib = (ctypes.c_int * 3)(1, 49, pid)          # CTL_KERN, KERN_PROCARGS2: argc, executable, arguments, environment
        size = ctypes.c_size_t(0)
        if libc.sysctl(mib, 3, None, ctypes.byref(size), None, 0) != 0 or size.value < 4:
            return None
        buf = ctypes.create_string_buffer(size.value)
        if libc.sysctl(mib, 3, buf, ctypes.byref(size), None, 0) != 0:
            return None
    except (OSError, AttributeError, ValueError, TypeError):
        return None
    raw = buf.raw[:size.value]
    argc, parts = int.from_bytes(raw[:4], sys.byteorder), raw[4:].split(b"\0")
    i = 1                                             # after the executable's path and its padding
    while i < len(parts) and parts[i] == b"":
        i += 1
    i += argc
    if argc < 1 or i > len(parts):
        return None
    env = {}
    for entry in parts[i:]:
        if not entry:
            break
        k, s, v = entry.partition(b"=")
        if s:
            env[k.decode(errors="replace")] = v
    return env


def runtime_marker(env=None) -> tuple[str | None, bytes | None, tuple[str, str] | None]:
    """(marker, value, None) when this command names its thread in a runtime that serves several sessions from one
    process (Codex: CODEX_THREAD_ID); (None, None, None) when it names no such runtime; (None, None, (cause, why)) when
    it names the runtime without a usable thread (its session or tool-call marker alone, or an empty or malformed
    thread ID): that fails closed. The value is kept in memory only, never printed or recorded."""
    env = os.environ if env is None else env
    for marker, companions in THREAD_MARKERS.items():
        if marker in env:
            value = os.fsencode(env[marker])
            if not value or len(value) > MAX_MARKER_VALUE or b"\0" in value or value.strip() != value:
                return None, None, ("missing-runtime-identity", f"{marker} is set but empty or malformed: no thread "
                                                                "can be established for this command")
            return marker, value, None
        if any(c in env for c in companions):
            return None, None, ("missing-runtime-identity",
                                f"this command carries the markers of a runtime that serves several sessions from "
                                f"one process ({', '.join(c for c in companions if c in env)}) but no {marker}: "
                                "it cannot be bound to a thread, and the runtime process stands for none")
    return None, None, None


def runtime_digest(marker: str, host: str, boot, pid: int, start: str, value: bytes) -> str:
    """The recorded identity of a thread: SHA-256 over a domain-separated, self-delimiting JSON prefix naming the
    marker and the runtime process (host, boot, PID, start time), a NUL, then the thread ID. It binds the thread to
    that one runtime process: the same thread under a restarted runtime is another identity. It is not a secret and
    proves nothing against a process of the same user that copies the thread ID deliberately."""
    prefix = json.dumps([DIGEST_DOMAIN, marker, host, boot, pid, start], separators=(",", ":")).encode()
    return hashlib.sha256(prefix + b"\0" + value).hexdigest()


def session_process(chain: list[int], table: dict) -> int | None:
    """The nearest ancestor of this command that is not a `sh -c`-style wrapper: the process that stands for it."""
    return next((p for p in chain[1:] if not WRAPPER.match(table[p][2])), None)


def runtime_holder(marker: str, value: bytes, chain: list[int], table: dict, claims=()
                   ) -> tuple[int | None, tuple[str, str] | None]:
    """The runtime process a thread-marked command runs under: its nearest non-wrapper ancestor, which must be the
    process that supplied the marker. Its own environment, read exactly, must not carry the same thread ID (if it
    does, the marker was inherited: an agent or relay started inside a thread, or a runtime holding a stale ID), and
    unreadable is unknown. Terminals beneath it belong to its threads and do not count; another session's process-based
    claim holder beneath it still does. It must have run for MIN_HOLDER_AGE seconds."""
    pid = session_process(chain, table)
    if pid is None:
        return None, ("missing-process-evidence", "no ancestor of this command can stand for its runtime")
    env = process_environment(pid)
    if env is None:
        return None, ("missing-process-evidence", f"the environment of process {pid}, the nearest long-lived process, "
                                                  f"cannot be read: whether it supplied this command's {marker} is "
                                                  "unknown")
    if env.get(marker) == value:
        return None, ("inherited-runtime-marker", f"process {pid}, the nearest long-lived process, carries this "
                                                  f"command's {marker} itself, so it did not supply it: an agent or "
                                                  "relay started inside a thread, or a runtime that inherited a stale "
                                                  "thread ID, cannot stand for that thread")
    why = broad_reason(pid, table, [c for c in claims if not c["holder"].get("runtime")], chain, terminals=False)
    if why:
        return None, ("ambiguous-session-identity", f"the runtime process ({pid}) cannot stand for this thread: {why}")
    if MIN_HOLDER_AGE:
        age = process_age(pid)
        if age is None:
            return None, ("missing-process-evidence", f"the age of the runtime process ({pid}) cannot be read")
        if age < MIN_HOLDER_AGE:
            return None, ("short-lived-process", f"the runtime process ({pid}) started less than {MIN_HOLDER_AGE:g} s "
                                                 "ago: a relay between the runtime and this tool, or a runtime that has "
                                                 "just begun")
    return pid, None


def runtime_host_problem(pid: int, chain: list[int], table: dict, claims=()) -> tuple[str, str] | None:
    """For a command that names no runtime thread: (cause, why) when its session process is a runtime that serves
    several sessions, on positive evidence only: a claim records it as a thread's runtime, or it supplies thread markers
    itself (a descendant whose exact environment names a thread has it as its nearest non-wrapper ancestor). A runtime
    nested further down, such as a Codex run inside a Claude Code session, does not make the outer process one. With no
    thread claim and no thread command running beneath it, nothing distinguishes it from one session's process."""
    for c in claims:
        if c["holder"].get("runtime") and c["holder"]["pid"] == pid and process_start(pid) == c["holder"]["process_start"]:
            return ("missing-runtime-identity", f"process {pid} is recorded as the runtime of a thread's claim, so it "
                                                "serves several sessions; this command names no thread")
    for d in sorted(descendants(pid, table) - set(chain)):
        env = process_environment(d)
        if env and any(m in env for m in THREAD_MARKERS) and session_process(ancestry(d, table), table) == pid:
            return ("missing-runtime-identity", f"process {pid} runs commands that name a runtime thread (such as "
                                                f"process {d}), so it serves several sessions; this command names none")
    return None


def thread_own(pid: int, me: dict) -> bool:
    """True when pid's exact environment carries this command's own thread ID: positive evidence only."""
    if not me.get("thread"):
        return False
    env = process_environment(pid)
    return bool(env) and env.get(me["thread"][0]) == me["thread"][1]


def resolve_holder(explicit: int | None, table: dict, claims=(), start: int | None = None
                   ) -> tuple[int | None, tuple[str, str] | None]:
    """(pid, None) for the long-lived process that stands for this session: the nearest ancestor that is not a
    `sh -c`-style wrapper, provided it is a session boundary and it has been running for
    MIN_HOLDER_AGE seconds. Otherwise (None, (cause, why)): the conservative fallback. A younger process is not
    established as long-lived: it may be a `timeout`, a `make` or a script between the session and this tool, and a
    claim held by it would die with it. An explicit PID must be this process or an ancestor, and must itself be a
    session boundary."""
    chain = ancestry(os.getpid() if start is None else start, table)
    if explicit is not None:
        if explicit not in chain:
            raise Usage(f"--holder-pid {explicit} is not this process or one of its ancestors")
        why = broad_reason(explicit, table, claims, chain)
        if why:
            raise Usage(f"--holder-pid {explicit} is not a session boundary: {why}")
        return explicit, None
    for pid in chain[1:]:
        if not WRAPPER.match(table[pid][2]):
            why = broad_reason(pid, table, claims, chain)
            if why:
                return None, ("ambiguous-session-identity", f"the nearest long-lived process ({pid}) cannot stand for "
                                                            f"one session: {why}")
            if MIN_HOLDER_AGE:
                age = process_age(pid)
                if age is None:
                    return None, ("missing-process-evidence", f"the age of the nearest long-lived process ({pid}) "
                                                              "cannot be read")
                if age < MIN_HOLDER_AGE:
                    return None, ("short-lived-process", f"the nearest long-lived process ({pid}) started less than "
                                                         f"{MIN_HOLDER_AGE:g} s ago: a timeout, make or script between "
                                                         "the session and this tool, or a session that has just begun")
            return pid, None
    return None, ("missing-process-evidence", "no ancestor of this command can stand for the session")


def _sibling(name: str):
    """A generated copy installed next to this script, loaded by path (no bytecode is written)."""
    spec = importlib.util.spec_from_file_location(f"{name}_copy", HERE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_identity = _sibling("process_identity")              # shared with agent-handoff: one implementation
process_start, boot_id, here = _identity.process_start, _identity.boot_id, _identity.here


def identity_token(pid: int, start: str) -> str:
    """A short, revalidatable name for one process: its PID and a digest of its start time."""
    return f"{pid}:{hashlib.sha256(start.encode()).hexdigest()[:16]}"


def caller_identity(holder_pid: int | None, claims=(), table: dict | None = None) -> dict:
    """This session's identity, as a holder is recorded and as every authority check compares it: the process that
    stands for this command (resolve_holder), or, for a command that names its thread in a runtime serving several
    sessions, that runtime process and a digest of the thread (runtime_holder). pid and start are None when nothing
    can be established, and cause and why then say why. chain and table serve the gate and the activity check."""
    table = table if table is not None else process_table()
    local, chain = here(), ancestry(os.getpid(), table)
    me = {"host": local["host"], "boot": local["boot"], "pid": None, "start": None, "runtime": None, "thread": None,
          "cause": None, "why": None, "explicit": holder_pid is not None, "chain": chain, "table": table}
    marker, value, problem = runtime_marker()
    if marker and holder_pid is not None:
        raise Usage(f"--holder-pid cannot name a thread's runtime: {marker} binds this command to a thread, which only "
                    "the runtime that supplied it stands for")
    pid = None
    if not problem and marker:
        pid, problem = runtime_holder(marker, value, chain, table, claims)
    elif not problem:
        pid, problem = resolve_holder(holder_pid, table, claims)
        if pid and not problem:
            problem = runtime_host_problem(pid, chain, table, claims)
    start = process_start(pid) if pid and not problem else None
    if pid and not problem and not start:
        problem = ("missing-process-evidence", f"the start time of process {pid} cannot be read")
    if problem:
        me["cause"], me["why"] = problem
        return me
    me["pid"], me["start"] = pid, start
    if marker:
        me["runtime"] = {"marker": marker, "digest": runtime_digest(marker, me["host"], me["boot"], pid, start, value)}
        me["thread"] = (marker, value)
    return me


def same_holder(holder: dict, who: dict) -> bool:
    """A recorded holder matches a caller only when every established identity element matches: the process (host,
    boot, PID, start time) and, for a thread-bound holder, the thread's digest. A process-based holder never matches a
    thread-bound caller, nor the reverse."""
    return (holder["pid"] is not None and who["pid"] is not None and holder["pid"] == who["pid"]
            and holder["process_start"] == who["start"] and holder["host"] == who["host"]
            and (not holder.get("boot") or not who["boot"] or holder["boot"] == who["boot"])
            and (holder.get("runtime") or None) == (who.get("runtime") or None))


LEGACY_SHARED = ("the claim's holder is the shared runtime process itself, recorded by an earlier revision without a "
                 "thread, so none of its threads can establish that it took the claim. It clears by the ordinary rules "
                 "once that process ends (archive-stale, or adopt), or the owner moves it to claims/stale/ after expiry")


def holder_problem(holder: dict, me: dict) -> tuple[str, str] | None:
    """None when this session is the claim's recorded holder; otherwise (cause, why). Holder authority: renew, release,
    transfer, accepting an addressed offer, `check --claim`, the activity check's own claims (and so disruptive and
    commit checks). Exact identity only: a relay process or an agent started beneath the holder is not the holder,
    since the process tree cannot tell one from the other (owner decision of 2026-12-31). The claim ID never counts."""
    if me["pid"] is None:
        return me["cause"] or "missing-process-evidence", me["why"] or "this session's identity cannot be established"
    if same_holder(holder, me):
        return None
    if me["runtime"] and not holder.get("runtime") and holder["pid"] == me["pid"]:
        return "not-holder", LEGACY_SHARED
    kind = "a thread of process" if holder.get("runtime") else "process"
    return "not-holder", f"this session is not the recorded holder ({kind} {holder['pid']})"


def gate_problem(holder: dict, claims, ctx: dict) -> tuple[str, str] | None:
    """None when a git operation of this command acts on behalf of the claim's holder; otherwise (cause, why).
    Delegated authority, for `gate`, the git hooks and the agent gate, where git (or a hook runner) sits between the
    session and the check: the recorded holder (PID, start time, host, boot) is an ancestor, no other claim's live
    holder lies between, and, for a thread-bound claim, this command's thread ID gives the recorded digest with that
    runtime process, while a process-based holder must still be one session's process. It never grants renew, release
    or transfer. Limitation: an agent started inside the session without a claim of its own (and, under a runtime,
    inheriting the thread's marker) is not told apart from an ordinary subprocess here."""
    chain, pid = ctx["chain"], holder["pid"]
    if pid is None or pid not in chain or not (holder["host"] == ctx["host"] and process_start(pid) ==
                                               holder["process_start"]):
        return "not-holder", f"this command does not run under the recorded holder (process {pid})"
    local = {"host": ctx["host"], "boot": ctx["boot"]}
    for p in chain[:chain.index(pid)]:
        for c in claims:
            if c["holder"]["pid"] == p and holder_state(c["holder"], local)[0] == "live":
                return "not-holder", (f"this command belongs to the session of process {p}, which holds a claim of its "
                                      f"own beneath the recorded holder (process {pid})")
    marker, value, problem = ctx["marker"]
    rt = holder.get("runtime")
    if rt:
        if problem or marker != rt["marker"] or runtime_digest(marker, holder["host"], holder.get("boot"), pid,
                                                               holder["process_start"], value) != rt["digest"]:
            return "not-holder", f"this command does not belong to the thread that holds the claim (process {pid})"
        return None
    if marker or problem:
        return "not-holder", LEGACY_SHARED
    why = broad_reason(pid, ctx["table"], claims, chain)
    if why:
        return "ambiguous-session-identity", f"the recorded holder (process {pid}) no longer stands for one session: {why}"
    return None


def holder_state(holder: dict, local: dict) -> tuple[str, str]:
    return _identity.liveness(holder["pid"], holder["process_start"], holder["host"], holder.get("boot"), local)


def filesystem_type(path: Path) -> str | None:
    """Best effort: the filesystem type holding path, or None if it cannot be determined."""
    best, kind = "", None
    try:
        if Path("/proc/mounts").exists():
            rows = [line.split()[1:3] for line in Path("/proc/mounts").read_text().splitlines() if len(line.split()) > 2]
            rows = [(m.replace("\\040", " "), t) for m, t in rows]
        else:
            out = subprocess.run(["mount"], capture_output=True, text=True, timeout=10).stdout
            rows = [(m.group(1), m.group(2)) for m in re.finditer(r" on (.+?) \(([^,)]+)", out)]
    except (OSError, subprocess.SubprocessError):
        return None
    target = str(path)
    for mount, fstype in rows:
        if (target == mount or target.startswith(mount.rstrip("/") + "/")) and len(mount) > len(best):
            best, kind = mount, fstype
    return kind


def pid_namespace_isolated() -> bool:
    """True when this process runs in a Linux PID namespace other than the kernel's initial one (most containers):
    processes and claim holders outside it are then invisible or ambiguous. Best effort; macOS has no PID namespaces."""
    try:
        return os.readlink("/proc/self/ns/pid") != "pid:[4026531836]"    # PROC_PID_INIT_INO
    except FileNotFoundError:
        return False
    except OSError:
        return True


def coordination_problem(root: Path) -> str | None:
    """Why reliable coordination is unavailable for this checkout, or None. Shared by every command, read-only or not."""
    if fcntl is None:
        return "advisory locking (fcntl) is unavailable on this platform"
    kind = filesystem_type(root)
    if kind is None:
        return "the checkout's filesystem type could not be identified"
    if kind in NETWORK_FS:
        return f"the checkout is on a network filesystem ({kind}): advisory claims are unreliable there"
    if pid_namespace_isolated():
        return "this runs in an isolated PID namespace (a container): processes and holders outside it cannot be verified"
    return None


# ------------------------------------------------------------------------------------------------- scopes

def safe_relpath(text: str) -> bool:
    return (bool(text) and "\\" not in text and not text.startswith("/") and ".." not in PurePosixPath(text).parts
            and text == PurePosixPath(text).as_posix())


def parse_scope(text: str) -> dict:
    if text == "checkout":
        return {"type": "checkout", "value": "."}
    kind, sep, rest = text.partition("=")
    if not sep or not rest:
        raise Usage(f"unknown scope {text!r}: use checkout, branch=NAME, paths=GLOB[,GLOB] or resource=ID[@PATH]")
    if kind == "branch":
        name = rest.removeprefix("refs/heads/")
        if not re.fullmatch(r"[A-Za-z0-9._/-]+", name) or ".." in name:
            raise Usage(f"invalid branch name {name!r}")
        return {"type": "branch", "value": name}
    if kind == "paths":
        globs = [g.strip() for g in rest.split(",") if g.strip()]
        bad = [g for g in globs if not safe_relpath(g)]
        if not globs or bad:
            raise Usage(f"paths must be canonical, relative and inside the checkout: {bad or rest!r}")
        return {"type": "paths", "value": globs}
    if kind == "resource":
        rid, _, path = rest.partition("@")
        if not re.fullmatch(r"[A-Za-z0-9._:-]+", rid) or (path and not safe_relpath(path)):
            raise Usage(f"invalid resource {rest!r}")
        return {"type": "resource", "value": rid, **({"path": path} if path else {})}
    raise Usage(f"unknown scope type {kind!r}")


def literal_prefix(glob: str) -> str:
    parts = []
    for part in PurePosixPath(glob).parts:
        if any(c in part for c in GLOB_CHARS):
            break
        parts.append(part)
    return "/".join(parts)


def scope_paths(scope: dict, root: Path) -> list[Path] | None:
    """Resolved path prefixes of a scope (symlinks followed), or None when they cannot be resolved inside the
    checkout. None means overlap cannot be determined, which counts as a conflict."""
    globs = scope["value"] if scope["type"] == "paths" else ([scope["path"]] if scope.get("path") else [])
    out = []
    for glob in globs:
        if not isinstance(glob, str) or not safe_relpath(glob):
            return None
        try:
            resolved = (root / literal_prefix(glob)).resolve()
            resolved.relative_to(root)
        except (OSError, RuntimeError, ValueError):
            return None
        out.append(resolved)
    return out


def case_insensitive(root: Path) -> bool:
    try:
        return (root / ".GIT").exists() and os.path.samefile(root / ".GIT", root / ".git")
    except OSError:
        return False


def overlap(a: dict, b: dict, root: Path) -> bool:
    """Conservative: True when the scopes may touch the same thing, or when that cannot be determined."""
    if "checkout" in (a["type"], b["type"]):
        return True                                   # a checkout claim overlaps every narrower claim
    if "branch" in (a["type"], b["type"]):
        return a["type"] == b["type"] and a["value"] == b["value"]   # a branch is not the working tree
    if a["type"] == b["type"] == "resource" and a["value"] == b["value"]:
        return True
    ka, kb = prefix_keys(a, root), prefix_keys(b, root)
    if ka is None or kb is None:
        return True
    return any(x == y or x in y.parents or y in x.parents for x in ka for y in kb)


def prefix_keys(scope: dict, root: Path) -> list[PurePosixPath] | None:
    paths = scope_paths(scope, root)
    if paths is None:
        return None
    fold = case_insensitive(root)
    out = []
    for path in paths:
        text = unicodedata.normalize("NFC", str(path))
        out.append(PurePosixPath(text.casefold() if fold else text))
    return out


def covers(held: dict, wanted: dict, root: Path) -> bool:
    """True only when everything the wanted scope touches lies inside the held scope; undeterminable: False."""
    if held["type"] == "checkout":
        return True
    if held["type"] in ("branch", "resource"):
        return wanted["type"] == held["type"] and wanted["value"] == held["value"]
    if wanted["type"] not in ("paths", "resource") or (wanted["type"] == "resource" and not wanted.get("path")):
        return False
    hk, wk = prefix_keys(held, root), prefix_keys(wanted, root)
    if not hk or not wk:
        return False
    return all(any(w == h or h in w.parents for h in hk) for w in wk)


def conflicts_with(mode_a: str, mode_b: str) -> bool:
    return not (mode_a == "shared" and mode_b == "shared")


# ------------------------------------------------------------------------------------------------ registry

def status_paths(root: Path, untracked: str = "all") -> list[list[str]] | None:
    """Uncommitted and untracked paths, one list per entry (a rename or copy: [path, source]); None if git fails."""
    st = git(root, "status", "--porcelain=v1", "-z", f"--untracked-files={untracked}")
    if st.returncode != 0:
        return None
    entries, fields = [], st.stdout.split("\0")
    while fields:
        entry = fields.pop(0)
        if len(entry) > 3:                            # "XY path"; a rename or copy is followed by its source path
            entries.append([entry[3:]] + ([fields.pop(0)] if entry[0] in "RC" and fields else []))
    return entries


def within(path: str, declared) -> bool:
    return any(d == "." or path == d or path.startswith(d + "/") for d in declared)


def compact_paths(paths, limit: int | None = None) -> list[str]:
    """A bounded cover of paths: while there are more than the limit, the deepest are replaced by their directory,
    which then stands for everything beneath it (`within`); `.` stands for the whole checkout. It only ever covers
    more than it was given, so a path recorded as present before a claim stays recorded."""
    limit = PREEXISTING_LIMIT if limit is None else limit
    out = set(paths)
    while len(out) > limit:
        depth = max(len(PurePosixPath(p).parts) for p in out)
        if depth <= 1:
            return ["."]
        out = {p if len(PurePosixPath(p).parts) < depth else PurePosixPath(p).parent.as_posix() for p in out}
    return sorted(p for p in out if not within(p, out - {p}))


def valid_runtime(rt) -> bool:
    """A recorded thread identity: the marker that named it and the digest of runtime_digest, nothing else."""
    return (isinstance(rt, dict) and set(rt) == {"marker", "digest"} and rt["marker"] in THREAD_MARKERS
            and isinstance(rt["digest"], str) and bool(re.fullmatch(r"[0-9a-f]{64}", rt["digest"])))


def valid_request(r) -> bool:
    """A successor's request (or the recipient an offer names): a request ID and one process identity, with the
    thread's identity when the request came from a thread."""
    return (isinstance(r, dict) and ("runtime" not in r or valid_runtime(r["runtime"])) and isinstance(r.get("id"), str) and bool(REQUEST_ID.match(r["id"]))
            and bool(parse_stamp(r.get("at"))) and isinstance(r.get("agent"), str)
            and 0 < len(r["agent"]) <= MAX_AGENT_LABEL and type(r.get("pid")) is int and r["pid"] > 0
            and isinstance(r.get("process_start"), str) and 0 < len(r["process_start"]) <= 128
            and isinstance(r.get("host"), str) and 0 < len(r["host"]) <= 255
            and (r.get("boot") is None or (isinstance(r["boot"], str) and len(r["boot"]) <= 128)))


def validate_claim(data, stem: str) -> list[str]:
    where = f"claim {stem}"
    if not isinstance(data, dict):
        return [f"{where}: not an object"]
    if data.get("kind") != "claim" or type(data.get("version")) is not int or data.get("version") not in (1, 2, 3):
        return [f"{where}: not a version 1, 2 or 3 claim"]
    p = []
    if data.get("id") != stem:
        p.append(f"{where}: id does not match the file name")
    h = data.get("holder")
    if not isinstance(h, dict):
        return p + [f"{where}: holder is not an object"]
    for key in ("agent", "host") + (("session",) if data["version"] == 1 else ()):
        if not isinstance(h.get(key), str) or not h[key]:
            p.append(f"{where}: holder.{key} missing")
    if data["version"] >= 2 and "session" in h:
        p.append(f"{where}: a version {data['version']} claim holds no session token")
    # A thread's identity only in version 3, which earlier revisions refuse; version 3 always has one for its holder.
    t = data.get("transfer") if isinstance(data.get("transfer"), dict) else {}
    others = [x for x in [t.get("recipient"), *(t.get("requests") or [])] if isinstance(x, dict)]
    if "runtime" in h and not valid_runtime(h["runtime"]):
        p.append(f"{where}: invalid holder thread identity")
    if data["version"] == 3 and not any(valid_runtime(x.get("runtime")) for x in [h, *others]):
        p.append(f"{where}: a version 3 claim records a thread identity (its holder's, or a request's)")
    if data["version"] < 3 and any("runtime" in x for x in [h, *others]):
        p.append(f"{where}: a thread identity in a version {data['version']} claim, which an earlier revision would "
                 "ignore")
    pid, start = h.get("pid"), h.get("process_start")
    if (pid is None) != (start is None) or (pid is not None and (type(pid) is not int or pid < 1
                                                                 or not isinstance(start, str) or not start)):
        p.append(f"{where}: holder pid and process_start must be a positive PID and a string, or both null")
    if h.get("boot") is not None and not isinstance(h["boot"], str):
        p.append(f"{where}: holder.boot must be a string")
    s = data.get("scope")
    try:
        if not isinstance(s, dict) or s.get("type") not in ("checkout", "branch", "paths", "resource"):
            raise ValueError
        if s["type"] == "paths":
            if not isinstance(s.get("value"), list) or not s["value"] or not all(isinstance(g, str) and safe_relpath(g)
                                                                                for g in s["value"]):
                raise ValueError
        elif not isinstance(s.get("value"), str) or (s.get("path") is not None and not (
                isinstance(s["path"], str) and safe_relpath(s["path"]))):
            raise ValueError
    except (ValueError, KeyError):
        p.append(f"{where}: invalid scope")
    if data.get("mode") not in ("exclusive", "shared"):
        p.append(f"{where}: invalid mode")
    if not isinstance(data.get("intent"), str) or not data["intent"]:
        p.append(f"{where}: intent missing")
    created, expires = parse_stamp(data.get("created")), parse_stamp(data.get("expires"))
    if not created or not expires or expires <= created:
        p.append(f"{where}: created and expires must be UTC timestamps with expires after created")
    t = data.get("transfer")
    if t is not None and not (isinstance(t, dict) and isinstance(t.get("token_sha256"), str)
                              and re.fullmatch(r"[0-9a-f]{64}", t["token_sha256"])
                              and parse_stamp(t.get("offered")) and parse_stamp(t.get("expires"))
                              and parse_stamp(t["expires"]) > parse_stamp(t["offered"])
                              and (t.get("recipient") is None or valid_request(t["recipient"]))
                              and (t.get("requests") is None or (isinstance(t["requests"], list)
                                                                and len(t["requests"]) <= MAX_REQUESTS
                                                                and all(valid_request(r) for r in t["requests"])))):
        p.append(f"{where}: invalid pending transfer")
    hist = data.get("history")
    if hist is not None and not (isinstance(hist, list) and all(
            isinstance(e, dict) and e.get("event") in ("transferred", "recovered") and parse_stamp(e.get("at"))
            for e in hist)):
        p.append(f"{where}: invalid ownership history")
    pre = data.get("preexisting")
    if "preexisting" in data and not (isinstance(pre, list) and all(isinstance(x, str) and safe_relpath(x) for x in pre)):
        p.append(f"{where}: invalid record of pre-existing changes")
    return p


class Registry:
    def __init__(self, root: Path):
        self.root = root
        self.state = root / STATE
        self.claims = self.state / "claims"
        self.stale = self.claims / "stale"
        self.credentials = self.state / "credentials"   # transfer credentials: private, never printed

    def _safe_dir(self, d: Path, create: bool) -> bool:
        if d.is_symlink() or (d.exists() and not d.is_dir()):
            raise Unknown(f"{d.relative_to(self.root)} is a symlink or not a directory: unsafe registry location")
        if not d.exists():
            if not create:
                return False
            try:
                d.mkdir(mode=0o700)
            except FileExistsError:                   # another agent created it first: verify what is there now
                pass
            if d.is_symlink() or not d.is_dir():
                raise Unknown(f"{d.relative_to(self.root)} is a symlink or not a directory: unsafe registry location")
        if d.resolve() != self.root / d.relative_to(self.root):
            raise Unknown(f"{d.relative_to(self.root)} resolves outside the checkout: unsafe registry location")
        return True

    def ignored(self) -> bool:
        return git(self.root, "check-ignore", "-q", f"{STATE}/claims/probe.json").returncode == 0

    def ensure(self) -> None:
        for d in (self.state, self.claims, self.stale, self.credentials):
            self._safe_dir(d, create=True)
        st = os.lstat(self.credentials)
        if st.st_uid != os.getuid() or st.st_mode & 0o077:
            raise Unknown(".agent-state/credentials is not private to this user (owner and mode 0700): refusing it")
        ignore = self.state / ".gitignore"
        if ignore.is_symlink():
            raise Unknown(".agent-state/.gitignore is a symlink: unsafe registry location")
        if not ignore.exists():
            try:
                fd = os.open(ignore, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
                with os.fdopen(fd, "w") as fh:
                    fh.write("*\n")
            except FileExistsError:
                pass
        if not self.ignored():
            raise Unknown("git would track the claim registry (.agent-state is not ignored): refusing to use it")

    def exists(self) -> bool:
        return self._safe_dir(self.state, create=False) and self._safe_dir(self.claims, create=False)

    @contextmanager
    def locked(self, timeout: float):
        if fcntl is None:
            raise Unknown("advisory locking (fcntl) is unavailable on this platform: claims are unavailable")
        try:
            fd = os.open(self.state / "claims.lock", os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0), 0o600)
        except OSError as e:
            raise Unknown(f"the registry lock cannot be opened safely: {e}")
        try:
            if not stat.S_ISREG(os.fstat(fd).st_mode):
                raise Unknown("the registry lock is not a regular file")
            deadline = time.monotonic() + timeout
            while True:
                try:
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except BlockingIOError:
                    if time.monotonic() >= deadline:
                        raise Unknown(f"the claim registry stayed locked for {timeout:g}s: try again later")
                    time.sleep(0.02)
                except OSError as e:
                    raise Unknown(f"advisory locking failed on this filesystem: {e}")
            yield
        finally:
            os.close(fd)                              # closing releases the lock; the file itself is never removed

    def read(self) -> tuple[list[dict], list[str], list[str], list[str]]:
        """(claims, leftover temporary files, problems, metadata files). Any problem: the registry is uninspectable."""
        claims, leftovers, problems, metadata = [], [], [], []
        for entry in sorted(os.scandir(self.claims), key=lambda e: e.name):
            name = entry.name
            if name == "stale" and entry.is_dir(follow_symlinks=False):
                continue
            regular = entry.is_file(follow_symlinks=False) and not entry.is_symlink()
            if name in METADATA_FILES and regular:
                metadata.append(name)
                continue
            if name.startswith(TMP_PREFIX) and regular:
                leftovers.append(name)
                continue
            stem = name[:-5] if name.endswith(".json") else ""
            if not CLAIM_ID.match(stem):
                problems.append(f"unexpected entry {name!r} in the registry")
                continue
            if not regular:
                problems.append(f"{name} is not a regular file")
                continue
            try:
                if entry.stat(follow_symlinks=False).st_size > MAX_CLAIM_READ_BYTES:
                    problems.append(f"{name} is too large to be a claim")
                    continue
                data = strict_json(Path(entry.path).read_text(encoding="utf-8"))
            except FileNotFoundError:                 # released or archived while an unlocked reader scanned
                continue
            except (OSError, ValueError, RecursionError) as e:
                problems.append(f"{name} cannot be read: {e}")
                continue
            errors = validate_claim(data, stem)
            if errors:
                problems.extend(errors)
            else:
                claims.append(data)
        return claims, leftovers, problems, metadata

    def publish(self, claim: dict) -> None:
        if "preexisting" in claim:                    # bounded on every write, so an older large claim shrinks too
            claim["preexisting"] = compact_paths(claim["preexisting"])
        # Version 3 exactly when a thread's identity is recorded anywhere in the claim, so that an earlier revision,
        # which would ignore it and let every thread of the runtime match, refuses the registry instead. Otherwise 2.
        t = claim.get("transfer") or {}
        threads = [claim["holder"], *([t["recipient"]] if t.get("recipient") else []), *t.get("requests", [])]
        claim["version"] = 3 if any(x.get("runtime") for x in threads) else CLAIM_VERSION
        claim["holder"].pop("session", None)
        text = json.dumps(claim, indent=2) + "\n"
        if len(text.encode("utf-8")) > MAX_CLAIM_BYTES:
            raise Unknown(f"claim {claim['id']} would be larger than {MAX_CLAIM_BYTES} bytes: not written")
        tmp = self.claims / f"{TMP_PREFIX}{claim['id']}-{secrets.token_hex(4)}"
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, self.claims / f"{claim['id']}.json")
        dfd = os.open(self.claims, os.O_RDONLY)
        try:
            os.fsync(dfd)
        finally:
            os.close(dfd)

    def archive(self, claim_id: str) -> None:
        target = self.stale / f"{claim_id}.json"
        if target.exists():
            target = self.stale / f"{claim_id}-{secrets.token_hex(4)}.json"
        os.replace(self.claims / f"{claim_id}.json", target)
        self.drop_credential(claim_id)

    # The transfer credential of a claim: written and read only here, under the registry lock. Its value never leaves
    # this class: callers get its digest, and no error message includes it.
    def _credential(self, claim_id: str) -> Path:
        return self.credentials / f"{claim_id}.transfer"

    def new_credential(self, claim_id: str) -> str:
        """A fresh transfer credential, replacing any earlier one atomically. Returns its SHA-256."""
        self._safe_dir(self.credentials, create=True)
        secret = secrets.token_hex(32)
        tmp = self.credentials / f"{TMP_PREFIX}{claim_id}-{secrets.token_hex(4)}"
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o600)
        with os.fdopen(fd, "w", encoding="ascii") as fh:
            fh.write(secret + "\n")
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, self._credential(claim_id))
        return hashlib.sha256(secret.encode()).hexdigest()

    def credential_digest(self, claim_id: str) -> str | None:
        """The SHA-256 of a claim's stored transfer credential; None when there is none. Unknown when the file is not a
        private regular file of this user (a symlink, another owner, readable by others) or holds no credential."""
        if not self.credentials.is_dir() or self.credentials.is_symlink():
            return None
        try:
            fd = os.open(self._credential(claim_id), os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        except FileNotFoundError:
            return None
        except OSError:
            raise Unknown(f"the transfer credential of claim {claim_id} cannot be opened safely (a symlink?)")
        try:
            st = os.fstat(fd)
            if not stat.S_ISREG(st.st_mode) or st.st_uid != os.getuid() or st.st_mode & 0o077:
                raise Unknown(f"the transfer credential of claim {claim_id} is not a private file of this user")
            text = os.read(fd, 128).decode("ascii", "replace").strip()
        finally:
            os.close(fd)
        if not SECRET.match(text):
            raise Unknown(f"the transfer credential file of claim {claim_id} holds no credential")
        return hashlib.sha256(text.encode()).hexdigest()

    def drop_credential(self, claim_id: str) -> None:
        self._credential(claim_id).unlink(missing_ok=True)


def transfer_pending(claim: dict, now: datetime.datetime) -> bool:
    t = claim.get("transfer")
    return bool(t) and parse_stamp(t["expires"]) > now


def blocking_state(claim: dict, state: str, now: datetime.datetime) -> str | None:
    """None when the claim is stale (expired, holder dead, no pending transfer); otherwise why it still blocks."""
    expired = parse_stamp(claim["expires"]) <= now
    if transfer_pending(claim, now) and state != "live":
        return "transfer-pending"
    if state == "dead":
        return None if expired else "holder-dead-unexpired"
    if state == "live":
        return "expired-held" if expired else "live"
    return "expired-unknown" if expired else "unknown"


def describe(claim: dict, state: str, reason: str) -> dict:
    return {"id": claim["id"], "state": state, "reason": reason, "scope": claim["scope"], "mode": claim["mode"],
            "intent": claim["intent"], "agent": claim["holder"]["agent"], "expires": claim["expires"],
            "transfer_pending": bool(claim.get("transfer")), "ownership_changes": len(claim.get("history", [])),
            "version": claim["version"]}


def holder_record(agent: str, me: dict) -> dict:
    """How a holder (or a request, or a history entry) is recorded: the process, and for a thread its digest."""
    record = {"agent": agent, "host": me["host"], "pid": me["pid"], "process_start": me["start"], "boot": me["boot"]}
    if me.get("runtime"):
        record["runtime"] = dict(me["runtime"])
    return record


def public_identity(holder: dict) -> dict:
    """What output shows of a holder: never the thread's digest, only whether the holder is bound to a thread."""
    return {**{k: holder.get(k) for k in ("agent", "host", "boot", "pid", "process_start")},
            "thread_bound": bool(holder.get("runtime"))}


def public_request(r: dict) -> dict:
    return {**{k: r.get(k) for k in ("id", "at", "agent", "host", "pid")}, "thread_bound": bool(r.get("runtime"))}


def public_claim(claim: dict) -> dict:
    """What any output may show of a claim: an allowlist, so no field added later (or left by an earlier revision, such
    as holder.session) can leak. A pending offer is shown by its times, never by its digest."""
    out = {k: claim[k] for k in ("id", "scope", "mode", "intent", "created", "expires", "preexisting") if k in claim}
    out["holder"] = public_identity(claim["holder"])
    if claim.get("transfer"):
        t = claim["transfer"]
        out["transfer"] = {"offered": t["offered"], "expires": t["expires"],
                           "addressed_to": public_request(t["recipient"]) if t.get("recipient") else None,
                           "requests": [public_request(r) for r in t.get("requests", [])]}
    if claim.get("history"):
        out["history"] = [{"event": e.get("event"), "at": e.get("at"),
                           **{side: public_identity(e[side]) for side in ("from", "to") if isinstance(e.get(side), dict)}}
                          for e in claim["history"]]
    return out


# ------------------------------------------------------------------------------------------------ operations

def _ttl(minutes) -> datetime.timedelta:
    if type(minutes) not in (int, float) or not 1 <= minutes <= 1440:
        raise Usage("--ttl must be between 1 and 1440 minutes")
    return datetime.timedelta(minutes=minutes)


def _registry(repo) -> Registry:
    root = checkout_root(repo)
    problem = coordination_problem(root)
    if problem:
        raise Unknown(problem)
    registry = Registry(root)
    registry.ensure()
    return registry


def _uninspectable(problems: list[str]) -> dict:
    return {"status": "unknown", "reason": "the claim registry cannot be inspected: " + "; ".join(problems)}


def _unidentified(me: dict) -> dict:
    advice = ("" if me["cause"] in ("missing-runtime-identity", "inherited-runtime-marker") else
              " Run this command directly from the session, or name the session's process with --holder-pid")
    return {"status": "unknown", "cause": me["cause"] or "missing-process-evidence",
            "reason": f"this session's holder process cannot be established as a long-lived session boundary: "
                      f"{me['why'] or 'unknown'}. A claim it made could not be verified, renewed or released.{advice}"}


def acquire(repo, scope: dict, *, mode: str = "exclusive", intent: str, ttl_minutes=120,
            holder_pid: int | None = None, agent: str = "agent", lock_timeout: float = 10.0) -> dict:
    """Serialized conflict-check-and-acquire. Returns {"status": "granted"|"conflict"|"unknown", ...}. A claim this
    session already holds conflicts too: renew it rather than acquire again, or the new record would count this
    session's own edits as earlier work."""
    if mode not in ("exclusive", "shared") or not intent:
        raise Usage("mode must be exclusive or shared, and intent is required")
    ttl = _ttl(ttl_minutes)
    try:
        registry = _registry(repo)
        with registry.locked(lock_timeout):
            claims, _, problems, _ = registry.read()
            if problems:
                return _uninspectable(problems)
            me = caller_identity(holder_pid, claims)  # judged against the claims as they stand under the lock
            if me["pid"] is None:
                return _unidentified(me)
            now, conflicts, archived = utcnow(), [], []
            local = {"host": me["host"], "boot": me["boot"]}
            for claim in claims:
                state, reason = holder_state(claim["holder"], local)
                blocks = blocking_state(claim, state, now)
                if blocks is None:
                    registry.archive(claim["id"])
                    archived.append(claim["id"])
                    continue
                if conflicts_with(mode, claim["mode"]) and overlap(scope, claim["scope"], registry.root):
                    conflicts.append(describe(claim, blocks, reason))
                    if holder_problem(claim["holder"], me) is None:
                        conflicts[-1]["note"] = "this session holds it already: renew it rather than acquire again"
            if conflicts:
                return {"status": "conflict", "conflicts": conflicts, "archived": archived}
            entries = status_paths(registry.root)
            if entries is None:
                return {"status": "unknown", "reason": "git status failed: the changes present before this claim "
                                                       "cannot be recorded"}
            claim = {"kind": "claim", "version": CLAIM_VERSION,
                     "id": now.strftime("%Y%m%dT%H%M%SZ") + "-" + secrets.token_hex(4),
                     "holder": holder_record(agent, me),
                     "scope": scope, "mode": mode, "intent": intent, "created": stamp(now), "expires": stamp(now + ttl),
                     "preexisting": sorted({path for e in entries for path in e})}
            registry.publish(claim)
            return {"status": "granted", "claim": public_claim(claim), "archived": archived}
    except Unknown as e:
        return {"status": "unknown", "reason": str(e)}


def _change(repo, claim_id: str, holder_pid: int | None, lock_timeout: float, change) -> dict:
    """Run change(registry, claim, caller, local, now) inside the critical section, on one claim."""
    if not CLAIM_ID.match(claim_id or ""):
        raise Usage("--id must be a claim ID such as 20261127T184000Z-7f3a1c2b (the value given is not repeated here)")
    try:
        registry = _registry(repo)
        with registry.locked(lock_timeout):
            claims, _, problems, _ = registry.read()
            if problems:
                return _uninspectable(problems)
            me = caller_identity(holder_pid, claims)
            me["claims"] = claims
            claim = next((c for c in claims if c["id"] == claim_id), None)
            if claim is None:
                return {"status": "missing", "reason": f"no active claim {claim_id}"}
            return change(registry, claim, me, {"host": me["host"], "boot": me["boot"]}, utcnow())
    except Unknown as e:
        return {"status": "unknown", "reason": str(e)}


def _holder_only(claim: dict, me: dict) -> dict | None:
    """None when the caller is the claim's recorded holder (holder_problem: exact identity); otherwise why not. The
    claim ID never suffices."""
    if me["pid"] is None:
        return _unidentified(me)
    problem = holder_problem(claim["holder"], me)
    if problem is None:
        return None
    cause, why = problem
    if cause == "not-holder":
        why += ": a claim ID is not ownership; take over with accept after a transfer, or adopt once the holder has died"
    elif cause == "ambiguous-session-identity":
        why += ("; once that has ended, renew or release again. A claim is never handed to a session that cannot be "
                "told apart from another")
    return {"status": "refused", "cause": cause, "reason": why}


def _pending(claim: dict) -> dict:
    return {"status": "refused", "reason": "a transfer of this claim is pending: the successor accepts it, or it lapses "
                                           "at " + claim["transfer"]["expires"]}


def renew(repo, claim_id: str, ttl_minutes=120, *, holder_pid: int | None = None, lock_timeout: float = 10.0) -> dict:
    """Extend a claim: only its current, verified holder may."""
    ttl = _ttl(ttl_minutes)

    def change(registry, claim, me, local, now):
        refused = _holder_only(claim, me)
        if refused:
            return refused
        claim["expires"] = stamp(now + ttl)
        registry.publish(claim)
        return {"status": "renewed", "claim": public_claim(claim)}
    return _change(repo, claim_id, holder_pid, lock_timeout, change)


def release(repo, claim_id: str, *, holder_pid: int | None = None, lock_timeout: float = 10.0) -> dict:
    """End a claim: only its verified holder may. A dead holder's claim is recovered (adopt) or archived for review
    (archive-stale --dead), never deleted by another session."""
    def change(registry, claim, me, local, now):
        refused = _holder_only(claim, me)
        if refused:
            if holder_state(claim["holder"], local)[0] == "dead" and me["pid"] is not None:
                refused["reason"] += ("; its holder has died: recover it with adopt, or archive it with "
                                      "archive-stale --dead (kept for review)")
            return refused
        (registry.claims / f"{claim['id']}.json").unlink()
        registry.drop_credential(claim["id"])
        return {"status": "released", "id": claim["id"]}
    return _change(repo, claim_id, holder_pid, lock_timeout, change)


def offer_transfer(repo, claim_id: str, ttl_minutes=30, *, to: str | None = None, holder_pid: int | None = None,
                   lock_timeout: float = 10.0) -> dict:
    """The current holder offers its claim to one successor. Unaddressed (no `to`), the offer only invites requests:
    nobody can accept it. Addressed (`to`, a request ID a successor's `accept` printed), only the process that made
    that request can, while it is still the same running process. Every offer replaces the earlier one with a fresh
    private credential, so addressing another request, or offering again unaddressed, withdraws the earlier
    recipient's authority; open requests carry over. Nothing secret is printed. The claim stays the holder's until
    accepted; while the offer is open it is never archived as stale."""
    ttl = _ttl(ttl_minutes)
    if to is not None and not REQUEST_ID.match(to):
        raise Usage("--to must be a request ID such as r-1a2b3c4d, as the successor's accept printed it (the value "
                    "given is not repeated here)")

    def change(registry, claim, me, local, now):
        refused = _holder_only(claim, me)
        if refused:
            return refused
        earlier = claim["transfer"] if transfer_pending(claim, now) else {}
        requests = [r for r in earlier.get("requests", []) if holder_state(r, local)[0] == "live"]
        offer = {"offered": stamp(now), "expires": stamp(now + ttl)}
        if to is not None:
            chosen = next((r for r in requests if r["id"] == to), None)
            if chosen is None:
                return {"status": "refused", "reason": f"no open request {to} from a running session: while an offer "
                                                       f"is open, the successor runs `accept --id {claim['id']}`, "
                                                       "which prints its request ID"}
            offer["recipient"] = dict(chosen)
        if requests:
            offer["requests"] = requests
        offer["token_sha256"] = registry.new_credential(claim["id"])
        claim["transfer"] = offer
        if parse_stamp(claim["expires"]) < now + ttl:
            claim["expires"] = stamp(now + ttl)       # the claim outlives its own transfer offer
        registry.publish(claim)
        if to is None:
            note = (f"nobody can accept this offer yet. The successor runs `accept --id {claim['id']}`, which records "
                    "its request and prints a request ID; this session then addresses the offer to it with "
                    f"`transfer --id {claim['id']} --to <request ID>`")
        else:
            note = (f"addressed to request {to} (process {offer['recipient']['pid']}): only that process can accept "
                    f"it, with `accept --id {claim['id']}`, before the offer lapses. Offering again withdraws it")
        return {"status": "offered", "id": claim["id"], "offer_expires": offer["expires"], "addressed_to": to,
                "requests": [public_request(r) for r in requests], "note": note}
    return _change(repo, claim_id, holder_pid, lock_timeout, change)


def _take_over(registry, claim, me, now, event: str, agent: str) -> dict:
    if me["pid"] is None:
        return _unidentified(me)
    noted = ""
    if event == "recovered":                          # what the dead session left is not the adopter's own work
        entries = status_paths(registry.root)
        if entries is None:
            return {"status": "unknown", "reason": "git status failed: the changes the former holder left cannot be "
                                                   "recorded, so the claim is not recovered"}
        left = {path for e in entries for path in e}
        claim["preexisting"] = sorted(set(claim.get("preexisting", [])) | left)
        noted = (f" The {len(left)} uncommitted paths present now are recorded as earlier changes: commit them as this "
                 "session's only with --own-preexisting, and only if the assignment covers them.") if left else ""
    history = claim.get("history", [])
    history.append({"event": event, "at": stamp(now), "from": public_identity(claim["holder"]),
                    "to": public_identity(holder_record(agent, me))})
    claim["holder"] = holder_record(agent, me)
    claim["history"] = history
    claim.pop("transfer", None)
    registry.publish(claim)                           # one atomic replacement under the lock: no window for a third agent
    registry.drop_credential(claim["id"])            # the offer is consumed: its credential is gone with it
    return {"status": event, "claim": public_claim(claim),
            "note": "this session's process is now the holder: renew, check and release the claim by its ID. The "
                    "former holder's process no longer can, and no earlier offer can be accepted." + noted}


def accept_transfer(repo, claim_id: str, *, holder_pid: int | None = None, agent: str = "agent",
                    lock_timeout: float = 10.0) -> dict:
    """The successor takes over a claim whose open offer is addressed to its own process, atomically, and consumes
    the offer: it works once, before it lapses. Against an offer addressed to nobody, it records a request instead
    (status requested), which the holder may address; it changes neither the offer's times nor the claim's. The
    caller's process identity, resolved by this tool, is the only thing compared: never the claim ID, a request ID or
    --agent."""
    def change(registry, claim, me, local, now):
        if not transfer_pending(claim, now):
            return {"status": "refused", "reason": "no open transfer offer for this claim (none was made, it lapsed, "
                                                   "or it was accepted already)"}
        if me["pid"] is None:
            return _unidentified(me)
        digest = registry.credential_digest(claim["id"])
        if digest is None:
            return {"status": "refused", "reason": "the open offer has no credential in this checkout's private state: "
                                                   "an earlier revision made it (its token was printed, so it is not "
                                                   "honoured), or it was removed. The holder offers again with "
                                                   f"transfer; otherwise it lapses at {claim['transfer']['expires']}"}
        if not secrets.compare_digest(claim["transfer"]["token_sha256"], digest):
            return {"status": "refused", "reason": "the stored credential does not match the open offer: the holder "
                                                   "offers again with transfer"}
        if same_holder(claim["holder"], me):
            return {"status": "refused", "reason": "this process already holds the claim"}
        offer = claim["transfer"]
        if offer.get("recipient"):
            if same_holder(offer["recipient"], me):
                return _take_over(registry, claim, me, now, "transferred", agent)
            return {"status": "refused", "reason": f"the offer is addressed to another session (request "
                                                   f"{offer['recipient']['id']}, process {offer['recipient']['pid']}): "
                                                   "a claim or request ID is not ownership. If this session is the "
                                                   "intended successor, the holder offers again, unaddressed, and "
                                                   "this session requests it"}
        if holder_state(claim["holder"], local)[0] == "dead":
            return {"status": "refused", "reason": "the holder died before addressing its offer, so nobody can accept "
                                                   f"it: recover the claim now with `adopt --id {claim['id']}`, which "
                                                   "ends the offer"}
        mine = next((r for r in offer.get("requests", []) if same_holder(r, me)), None)
        others = [r for r in offer.get("requests", []) if r is not mine and holder_state(r, local)[0] == "live"]
        if mine is None:
            if len(others) >= MAX_REQUESTS:
                return {"status": "refused", "reason": f"the offer already has {len(others)} open requests: the "
                                                       "holder addresses one, or offers again"}
            mine = {"id": "r-" + secrets.token_hex(4), **holder_record((agent or "agent")[:MAX_AGENT_LABEL], me)}
        mine["at"] = stamp(now)
        offer["requests"] = others + [mine]
        registry.publish(claim)                       # the offer's times and the claim's expiry are left as they were
        return {"status": "requested", "id": claim["id"], "request": mine["id"], "offer_expires": offer["expires"],
                "note": f"nothing is transferred yet. The holder's session addresses the offer to this request with "
                        f"`transfer --id {claim['id']} --to {mine['id']}`; then this session runs `accept --id "
                        f"{claim['id']}` again. The request ID is no credential: only this process can use it"}
    return _change(repo, claim_id, holder_pid, lock_timeout, change)


def adopt(repo, claim_id: str, *, holder_pid: int | None = None, agent: str = "agent",
          lock_timeout: float = 10.0) -> dict:
    """Recovery: another session takes a claim over once its holder has provably died. A live or unverifiable holder
    is never displaced this way. A pending offer addressed to a successor stays reserved for it until the offer lapses:
    the recipient can still accept after the holder exits. So does an offer an earlier revision made (it has no private
    credential), as before. An offer this revision made and never addressed can be accepted by nobody once its holder
    has died, so recovery ends it at once: the offer and its credential are cleared in the same locked update as the
    takeover, and the sessions that requested it can no longer accept it. What the dead session left uncommitted
    becomes an earlier change in the claim's record, so recovery confers no ownership of that work: it grants nothing
    beyond `archive-stale --dead` followed by `acquire`."""
    def change(registry, claim, me, local, now):
        state, reason = holder_state(claim["holder"], local)
        if state != "dead":
            return {"status": "refused", "reason": f"the holder is {state} ({reason}): ask it to transfer the claim"}
        ended = ""
        if transfer_pending(claim, now):
            offer = claim["transfer"]
            if offer.get("recipient"):
                return {"status": "refused", "reason": "a transfer of this claim is pending, addressed to request "
                                                       f"{offer['recipient']['id']} (process "
                                                       f"{offer['recipient']['pid']}), which can still accept it after "
                                                       f"the holder exited; otherwise it lapses at {offer['expires']}"}
            digest = registry.credential_digest(claim["id"])
            if digest is None or not secrets.compare_digest(offer["token_sha256"], digest):
                return _pending(claim)                # an earlier revision's offer, or an inconsistent one: as before
            ended = (" The dead holder's offer, which it never addressed, is withdrawn with its credential: the "
                     "sessions that requested it can no longer accept it.")
        result = _take_over(registry, claim, me, now, "recovered", agent)
        if ended and result.get("status") == "recovered":
            result["note"] += ended
        return result
    return _change(repo, claim_id, holder_pid, lock_timeout, change)


def migrate(repo, lock_timeout: float = 10.0) -> dict:
    """Rewrite the claims an earlier revision wrote (version 1) as version 2, dropping their session tokens, which that
    revision printed. Holder, scope, expiry, the record of earlier changes and history are kept, and so is a pending
    offer: it still protects the claim, but its token was printed too, so no offer without a credential in private
    state is accepted. Only its holder can replace it (transfer again); otherwise it lapses. Nothing is printed of a
    token."""
    try:
        registry = _registry(repo)
        with registry.locked(lock_timeout):
            claims, _, problems, _ = registry.read()
            if problems:
                return _uninspectable(problems)
            upgraded, offers, now = [], [], utcnow()
            for claim in claims:
                if claim["version"] == 1:
                    registry.publish(claim)
                    upgraded.append(claim["id"])
                if transfer_pending(claim, now) and registry.credential_digest(claim["id"]) is None:
                    offers.append({"id": claim["id"], "lapses": claim["transfer"]["expires"],
                                   "note": "made by an earlier revision: never accepted; its holder offers again with "
                                           "transfer, or it lapses (until then it protects the claim)"})
        return {"status": "done", "upgraded": upgraded, "offers_not_acceptable": offers}
    except Unknown as e:
        return {"status": "unknown", "reason": str(e)}


def status(repo, lock_timeout: float = 10.0) -> dict:
    try:
        root = checkout_root(repo)
        registry = Registry(root)
        if not registry.exists():
            return {"status": "ok", "claims": [], "leftovers": [], "metadata": []}
        with registry.locked(lock_timeout):
            claims, leftovers, problems, metadata = registry.read()
        if problems:
            return _uninspectable(problems)
        local, now = here(), utcnow()
        rows = []
        for claim in claims:
            state, reason = holder_state(claim["holder"], local)
            rows.append(describe(claim, blocking_state(claim, state, now) or "stale", reason))
        return {"status": "ok", "claims": rows, "leftovers": leftovers, "metadata": metadata}
    except Unknown as e:
        return {"status": "unknown", "reason": str(e)}


def archive_stale(repo, lock_timeout: float = 10.0, dead: bool = False) -> dict:
    """Move stale claims to claims/stale/. With dead, also unexpired ones whose holder has provably died and that no
    successor was offered: the recovery after an interrupted session. The work such a session left uncommitted stays
    protected: the next claim records it as present before it."""
    try:
        registry = _registry(repo)
        with registry.locked(lock_timeout):
            claims, _, problems, _ = registry.read()
            if problems:
                return _uninspectable(problems)
            local, now, moved = here(), utcnow(), []
            for claim in claims:
                state, _ = holder_state(claim["holder"], local)
                blocks = blocking_state(claim, state, now)
                if blocks is None or (dead and blocks == "holder-dead-unexpired"):
                    registry.archive(claim["id"])
                    moved.append(claim["id"])
        return {"status": "done", "archived": moved}
    except Unknown as e:
        return {"status": "unknown", "reason": str(e)}


def current_branches(root: Path) -> list[str]:
    """The branch HEAD stands for: the current branch; on a detached HEAD the branch a rebase in progress is
    rewriting, else none (a detached HEAD moves no branch, and only a claim on the checkout stops it)."""
    head = git(root, "symbolic-ref", "-q", "--short", "HEAD")
    if head.returncode == 0 and head.stdout.strip():
        return [head.stdout.strip()]
    d = git(root, "rev-parse", "--absolute-git-dir")
    for folder in ("rebase-merge", "rebase-apply"):
        try:
            name = (Path(d.stdout.strip()) / folder / "head-name").read_text().strip()
        except OSError:
            continue
        if d.returncode == 0 and name.startswith("refs/heads/"):
            return [name[len("refs/heads/"):]]
    return []


def claims_gate(repo, kind: str = "ref", branches=None) -> dict:
    """The fast question the git hooks and agent adapters ask before a mutation: {"status": "pass"|"refuse"|"unknown",
    "reasons": [...]}. It reads claims only: no lock, no process scan, and no claim of the caller's own is needed, so a
    session working alone is never delayed. It refuses when another session's claim covers the checkout or a branch
    the operation changes, and answers unknown when the registry or a holder cannot be read.

    branches: the branches the operation changes. None is what HEAD stands for (current_branches); a list names them, and an empty list is an operation that changes no branch (a tag), which only a
    claim on the checkout stops; ANY_BRANCH is a target that could not be named, which every branch claim stops.
    A claim is the caller's own when gate_problem says so: delegated authority, which never renews or releases. A claim whose holder has
    provably died delays nothing but a destructive step (kind "destructive"): recover it with `archive-stale --dead`.
    A destructive step is stopped by every claim of another session in the checkout, whatever its scope."""
    try:
        root = checkout_root(repo)
        registry = Registry(root)
        if not registry.exists():
            return {"status": "pass", "reasons": []}
        claims, _, problems, _ = registry.read()
        if problems:
            return {"status": "unknown", "reasons": ["the claim registry cannot be inspected: " + "; ".join(problems)]}
        if not claims:
            return {"status": "pass", "reasons": []}
        if branches is None:
            branches = current_branches(root)
        scopes = ([{"type": "checkout", "value": "."}] if branches == ANY_BRANCH else
                  [{"type": "branch", "value": b} for b in branches])
        table, local, now = process_table(), here(), utcnow()
        ctx = {**local, "chain": ancestry(os.getpid(), table), "table": table, "marker": runtime_marker()}
        status, reasons = "pass", []
        for claim in claims:
            holder = claim["holder"]
            state, reason = holder_state(holder, local)
            blocks = blocking_state(claim, state, now)
            problem = gate_problem(holder, claims, ctx) if blocks is not None and state == "live" else ("", "")
            if blocks is None or problem is None:
                continue
            if claim["scope"]["type"] not in ("checkout", "branch") and kind != "destructive":
                continue                              # a paths or resource claim is not a claim on the ref
            if kind != "destructive" and claim["scope"]["type"] != "checkout" and \
                    not any(overlap(scope, claim["scope"], root) for scope in scopes):
                continue
            line = (f"claim {claim['id']} ({claim['mode']} {claim['scope']['type']}, {blocks}: {reason}) of "
                    f"{holder['agent']}: {claim['intent']}")
            if problem[0] not in ("", "not-holder"):
                line += f" [not this session's ({problem[0]}): {problem[1]}]"
            if blocks == "holder-dead-unexpired" and kind != "destructive":
                reasons.append(line + " (its holder died: no conflict; recover it with archive-stale --dead)")
            elif blocks in ("unknown", "expired-unknown"):
                status = "unknown" if status == "pass" else status
                reasons.append(line)
            else:
                status = "refuse"
                reasons.append(line)
        return {"status": status, "reasons": reasons}
    except (Unknown, Usage, OSError, subprocess.SubprocessError) as e:
        return {"status": "unknown", "reasons": [str(e)]}


def hook(name: str, args: list[str], stdin_text: str, repo=".") -> tuple[int, list[str]]:
    """One installed git hook. (exit status, lines for stderr). Git aborts the operation on a non-zero status."""
    if name not in HOOKS:
        return 2, [f"unknown hook {name!r}"]
    branches = None                                   # pre-commit, pre-merge-commit: the current branch
    if name == "reference-transaction":
        if args[:1] != ["prepared"]:
            return 0, []                              # only this state can still abort the transaction
        refs = [line.split(" ", 2)[2] for line in stdin_text.splitlines() if line.count(" ") >= 2]
        refs = [r for r in refs if r == "HEAD" or r.startswith(PROTECTED_REFS[1:])]
        if not refs:
            return 0, []                              # an exempt namespace: see PROTECTED_REFS
        # What the transaction really changes. An operation in progress (a rebase, a merge) is no exemption: a
        # leftover MERGE_HEAD would otherwise open the gate for every ref update.
        branches = [r[len("refs/heads/"):] for r in refs if r.startswith("refs/heads/")]
        if "HEAD" in refs:
            branches += current_branches(Path(repo))
    elif name == "pre-push":                          # "<local ref> <local sha> <remote ref> <remote sha>" per line
        remote = [line.split()[2] for line in stdin_text.splitlines() if len(line.split()) == 4]
        branches = [r[len("refs/heads/"):] for r in remote if r.startswith("refs/heads/")]
        if len(remote) != len(stdin_text.splitlines()):
            branches = ANY_BRANCH
    elif name == "pre-rebase" and len(args) > 1:      # upstream, then the branch being rebased when it was named
        branches = [args[1]]
    r = claims_gate(repo, branches=branches)
    if r["status"] == "pass":
        return 0, [f"coordination: {line}" for line in r["reasons"]]
    what = "another session holds a claim here" if r["status"] == "refuse" else "the claims cannot be established"
    return 1, [f"coordination gate ({name}): refused, {what}."] + [f"  {line}" for line in r["reasons"]] + [
        "  This is a finding, not an obstacle: wait, hand over (transfer and accept), or work on something that does "
        "not collide. Do not retry with --no-verify or another hooks path."]


def install_hooks(repo) -> dict:
    """Write the gate into one checkout's git hooks. Nothing existing is replaced: a hook that is not this gate, or a
    configured core.hooksPath, is the owner's, and is reported instead."""
    root = checkout_root(repo)
    if git(root, "config", "--get", "core.hooksPath").stdout.strip():
        return {"status": "refused", "reason": "core.hooksPath is configured: add `coordination.py hook NAME \"$@\"` "
                                               "to those hooks instead"}
    d = git(root, "rev-parse", "--path-format=absolute", "--git-path", "hooks")
    if d.returncode != 0:
        return {"status": "unknown", "reason": "the hooks folder cannot be found"}
    folder, written, kept = Path(d.stdout.strip()), [], []
    folder.mkdir(exist_ok=True)
    stub = "#!/bin/sh\n{mark} (written by coordination.py install-hooks)\nexec python3 {tool} hook {name} \"$@\"\n"
    for name in HOOKS:
        target = folder / name
        if target.is_symlink() or (target.exists() and HOOK_MARK not in target.read_text(errors="replace")):
            kept.append(name)
            continue
        target.write_text(stub.format(mark=HOOK_MARK, tool=shlex.quote(str(HERE / "coordination.py")), name=name))
        target.chmod(0o755)
        written.append(name)
    return {"status": "installed" if not kept else "partial", "hooks": written, "kept_existing": kept,
            "folder": str(folder)}


def uninstall_hooks(repo) -> dict:
    """The rollback of install_hooks: remove the hooks that carry this gate's mark, and nothing else."""
    root = checkout_root(repo)
    d = git(root, "rev-parse", "--path-format=absolute", "--git-path", "hooks")
    if d.returncode != 0:
        return {"status": "unknown", "reason": "the hooks folder cannot be found"}
    removed = []
    for name in HOOKS:
        target = Path(d.stdout.strip()) / name
        if target.is_file() and not target.is_symlink() and HOOK_MARK in target.read_text(errors="replace"):
            target.unlink()
            removed.append(name)
    return {"status": "removed", "hooks": removed}


def load_path_in_use():
    spec = importlib.util.spec_from_file_location("path_in_use_copy", HERE / "path_in_use.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def worst_visibility(found: list[str]) -> str:
    if not found:
        return "not checked"
    return max(found, key=lambda v: max((i for i, word in enumerate(VISIBILITY_RANK) if v.startswith(word)), default=4))


def activity_check(repo, scope: dict | None = None, *, claim: str | None = None, disruptive: bool = False,
                   destructive: bool = False, commit: bool = False, holder_pid: int | None = None,
                   own=(), own_preexisting=(), lsof: str = "lsof", show_all: bool = False) -> dict:
    """Read-only. {"verdict": "idle"|"busy"|"unknown", "coordination", "visibility", "processes", "evidence", ...}

    This session's own claims are those whose recorded holder is its verified process; nothing else makes a claim
    one's own. claim: a claim ID the caller expects to hold. If it is not active, or another session holds it, the
    check is busy: a claim ID names a claim and never confers it.

    own: the paths this session changed (each a file, or a directory covering what lies beneath it). With them, a
    disruptive check is not blocked by uncommitted work that lies entirely within them. own_preexisting: declared paths
    that also hold changes from before this session's claim, which the assignment covers. Declared paths the claim
    recorded as pre-existing are refused otherwise. commit: a commit of exactly the declared paths, the only operation
    that working processes and recorded pre-existing changes elsewhere do not block; what is staged must lie within the
    declared paths. A destructive check never takes declared paths."""
    scope = scope or {"type": "checkout", "value": "."}
    own = [str(PurePosixPath(o)) for o in own]
    own_preexisting = [str(PurePosixPath(o)) for o in own_preexisting]
    declared = own + own_preexisting
    if commit and (destructive or disruptive):
        raise Usage("--commit is its own kind of check: not with --disruptive or --destructive")
    if commit and not declared:
        raise Usage("--commit needs the paths this session changed: --own PATH, the flag repeated for each path")
    if declared and (destructive or not (disruptive or commit)):
        raise Usage("--own applies to --disruptive and --commit checks only: it never covers a destructive operation")
    if not all(safe_relpath(o) and o != "." for o in declared):
        raise Usage(f"--own paths must be canonical, relative and inside the checkout: {declared!r}")
    if claim is not None and not CLAIM_ID.match(claim):
        raise Usage("--claim must be a claim ID such as 20261127T184000Z-7f3a1c2b (the value given is not repeated)")
    disruptive = disruptive or destructive or commit
    evidence, visibilities, lines = [], [], []
    flags = {"busy": False, "unknown": False}
    info = {"coordination": "available", "holder": None, "excluded": []}
    counts = {"writing": 0, "working": 0, "present": 0, "unidentified": 0}

    def result() -> dict:
        shown = lines if show_all else lines[:DISPLAY_LIMIT]
        summary = [f"{len(lines)} matching processes ({counts['writing']} writing, {counts['working']} working, "
                   f"{counts['present']} present, {counts['unidentified']} unidentified)"] if lines else []
        if len(lines) > len(shown):
            summary.append(f"{len(lines) - len(shown)} more not shown: use --all to list every one")
        worst = worst_visibility([v for _, v in visibilities])
        several = len(visibilities) > 1
        tail = [f"process visibility: {v}" + (f" (for {t.relative_to(root).as_posix()})" if several else "")
                for t, v in visibilities if not v.startswith(COMPLETE)]
        verdict = "busy" if flags["busy"] else "unknown" if flags["unknown"] else "idle"
        return {"verdict": verdict, "coordination": info["coordination"], "visibility": worst, "processes": counts,
                "evidence": evidence + summary + shown + tail, "excluded": info["excluded"], "holder": info["holder"]}

    def unknown(why: str) -> None:
        flags["unknown"] = True
        evidence.append(why)

    def busy(why: str) -> None:
        flags["busy"] = True
        evidence.append(why)

    root = None
    try:
        root = checkout_root(repo)
    except Unknown as e:
        unknown(str(e))
        return result()
    problem = coordination_problem(root)
    if problem:
        info["coordination"] = f"unavailable: {problem}"
        unknown(f"coordination unavailable: {problem}")
    # Claims, read without the lock: claim files are published atomically.
    registry, claims = Registry(root), []
    try:
        if registry.exists():
            if not registry.ignored():
                info["coordination"] = "unavailable: git would track the claim registry"
                unknown("coordination unavailable: git would track the claim registry")
            claims, _, problems, metadata = registry.read()
            if problems:
                claims = []
                unknown("claim registry cannot be inspected: " + "; ".join(problems))
            if metadata:
                evidence.append(f"registry holds filesystem metadata ({', '.join(metadata)}): ignored, never removed")
    except (Unknown, OSError) as e:
        unknown(f"claim registry cannot be inspected: {e}")
    try:
        table = process_table()
        me = caller_identity(holder_pid, claims, table)
    except Unknown as e:
        table, me = None, {**here(), "pid": None, "start": None}
        unknown(f"process inspection failed: {e}")
    local, now, own_exclusive, own_any = {"host": me["host"], "boot": me["boot"]}, utcnow(), None, False
    if claim is not None and not any(c["id"] == claim for c in claims):
        busy(f"claim {claim} is not active here (released, archived or never made in this checkout): acquire one")
    for c in claims:
        state, reason = holder_state(c["holder"], local)
        blocks = blocking_state(c, state, now)
        if not blocks:
            if c["id"] == claim:
                busy(f"claim {claim} is stale (expired, its holder dead): it is no longer this session's")
            continue
        problem = holder_problem(c["holder"], me) if table is not None else \
            ("missing-process-evidence", "the process table cannot be read")
        if problem is None:
            own_any = True
            # A commit of declared paths changes those paths and the current branch: a claim on either covers it.
            ordinary = commit and scope["type"] == "checkout" and (
                (c["scope"]["type"] == "branch" and c["scope"]["value"] in current_branches(root)) or
                (c["scope"]["type"] == "paths" and covers(c["scope"], {"type": "paths", "value": declared}, root)))
            if c["mode"] == "exclusive" and blocks == "live" and (covers(c["scope"], scope, root) or ordinary):
                own_exclusive = own_exclusive if own_exclusive and own_exclusive["scope"]["type"] == "checkout" else c
            continue
        if c["id"] == claim and problem[0] == "not-holder":
            busy(f"claim {claim} is held by another session (process {c['holder']['pid']}, {state}: {reason}): a "
                 "claim ID is not ownership; accept a transfer or adopt it once its holder has died")
        elif c["id"] == claim:
            busy(f"claim {claim} cannot be established as this session's ({problem[0]}): {problem[1]}")
        elif overlap(scope, c["scope"], root):
            line = f"claim {c['id']} ({c['mode']} {c['scope']['type']}, {blocks}: {reason}): {c['intent']}"
            if problem[0] != "not-holder":
                line += f" [not this session's: {problem[0]}]"
            unknown(line) if blocks in ("unknown", "expired-unknown") else busy(line)
    if disruptive and not own_exclusive:
        busy("this session holds no live exclusive claim covering the scope (shared claims never authorize writes): "
             "acquire or renew one" if own_any else "disruptive operations need this session's exclusive claim: "
             "acquire one")
    # Git operations in progress, and uncommitted work.
    r = git(root, "rev-parse", "--absolute-git-dir")
    if r.returncode != 0:
        unknown("git state cannot be read")
    else:
        git_dir = Path(r.stdout.strip())
        for name, meaning in GIT_IN_PROGRESS.items():
            if (git_dir / name).exists():
                busy(f"{meaning} ({name})")
        entries = status_paths(root, "all" if declared else "normal")
        record = own_exclusive.get("preexisting") if own_exclusive else None
        if entries is None:
            unknown("git status failed")
        elif declared and own_exclusive and record is None:
            busy("this session's claim holds no record of the changes present when it was taken (an earlier revision "
                 "took it): declared paths cannot be told apart from earlier work. Defer the step and report it")
        elif entries:
            n, record = len(entries), set(record or ())
            paths = [p for e in entries for p in e]
            earlier = [p for p in paths if within(p, declared) and within(p, record) and not within(p, own_preexisting)]
            kept = [p for p in paths if commit and not within(p, declared) and within(p, record)]
            others = [p for p in paths if not within(p, declared) and p not in kept]
            if not disruptive:
                evidence.append(f"{n} uncommitted or untracked paths")
            elif not declared:
                busy(f"{n} uncommitted or untracked paths: a disruptive operation would put them at risk; preserve or "
                     "attribute them first (or declare this session's own with --own)")
            else:
                if earlier:
                    busy(f"{len(earlier)} declared paths had uncommitted changes when this session's claim was taken, "
                         f"such as {', '.join(earlier[:3])}: those changes predate this session. Leave them out, or "
                         "declare them with --own-preexisting only if the assignment covers them")
                if others:
                    busy(f"{len(others)} uncommitted or untracked paths are not declared as this session's own, such "
                         f"as {', '.join(others[:3])}: preserve or attribute them first")
                if not earlier and not others:
                    evidence.append(f"{n} uncommitted or untracked paths, each declared as this session's own (--own)"
                                    + (", or recorded when the claim was taken and preserved" if kept else ""))
                if kept:
                    evidence.append(f"preserved: {len(kept)} paths changed before this session's claim was taken stay "
                                    f"out of the commit, such as {', '.join(kept[:3])}")
                acknowledged = [p for p in paths if within(p, own_preexisting) and within(p, record)]
                if acknowledged:
                    evidence.append("declared with --own-preexisting (changes from before this session's claim "
                                    f"included, as the assignment covers them): {', '.join(acknowledged[:3])}")
        if commit and entries is not None:
            sc = git(root, "diff", "--cached", "--name-only", "-z", "--no-renames")
            staged = [x for x in sc.stdout.split("\0") if x]
            outside = [x for x in staged if not within(x, declared)]
            if sc.returncode != 0:
                unknown("the staged content cannot be read")
            elif not staged:
                busy("nothing is staged: stage exactly the declared paths, then check, then commit the index")
            elif outside:
                busy(f"{len(outside)} staged paths lie outside the declared paths, such as {', '.join(outside[:3])}: a "
                     "commit would include them")
            else:
                evidence.append(f"staged: {len(staged)} paths, all declared: commit the index as it stands (a plain "
                                "git commit, without -a or paths)")
    # Processes: working directories and open files, through the reused in-use check.
    if table is not None:
        try:
            mine = set(ancestry(os.getpid(), table))
            if me["pid"] is not None and me.get("thread"):
                # A runtime's tree holds every thread's processes: only those whose exact environment carries this
                # thread's ID are its own. Unreadable, or another thread's, is judged like any other process.
                mine |= {d for d in descendants(me["pid"], table) if thread_own(d, me)}
                info["holder"] = f"pid {me['pid']} ({table[me['pid']][2][:80]}), one of its threads"
            elif me["pid"] is not None:
                mine |= {me["pid"]} | descendants(me["pid"], table)
                info["holder"] = f"pid {me['pid']} ({table[me['pid']][2][:80]})"
            elif me.get("cause"):
                info["holder"] = f"not established ({me['cause']}: {me['why']}); only this command excluded"
            info["excluded"] = sorted(mine)
            pin = load_path_in_use()
            targets = [root] if scope["type"] in ("checkout", "branch") else (scope_paths(scope, root) or [root])
            procs = pin.list_processes()
            records, lsof_pid = pin.list_open_files(lsof)
            after = process_table()                   # work is judged across the scan, between two snapshots
            by_pid: dict[int, list[tuple[str, str, str]]] = {}
            for target in targets:
                verdict, visibility, matches = pin.classify(str(target), os.stat(root).st_uid, procs, records,
                                                            mine | {os.getpid(), lsof_pid})
                visibilities.append((target, visibility))
                # Incomplete visibility is unknown even when something matched: a match that turns out to be no
                # conflict must never leave the processes nobody could inspect looking idle.
                if verdict == pin.UNKNOWN or not visibility.startswith(COMPLETE):
                    flags["unknown"] = True
                for pid, cmd, fd, name in matches:
                    if (cmd, fd, name) not in by_pid.setdefault(pid, []):
                        by_pid[pid].append((cmd, fd, name))
            names = [str(t) for t in targets]
            modes = open_modes(by_pid, lsof) if any(fd != "cwd" for rows in by_pid.values() for _, fd, _ in rows) else {}
            starts = {pid: process_start(pid) for pid in by_pid}
            ended = {pid for pid in by_pid if not starts[pid] and not pin.alive(pid)}   # gone since the scan
            writes = {pid: write_reason(pid, rows, modes) for pid, rows in by_pid.items()}
            working = {pid: work(pid, table, after) for pid in by_pid if starts[pid] and not writes[pid]}
            previous = after
            for _ in range(SETTLE_ROUNDS):            # resample only what worked: it may settle, or be seen writing
                if not any(working.values()):
                    break
                time.sleep(SETTLE_INTERVAL)
                current = process_table()
                busy_trees = {pid: {pid} | descendants(pid, current) for pid, why in working.items() if why}
                seen = open_modes(set().union(*busy_trees.values()), lsof)
                for pid, tree in busy_trees.items():
                    if process_start(pid) != starts[pid]:
                        working[pid] = "it ended or was replaced during the check"
                        continue
                    wrote = [n for (p, fd, n), m in seen.items() if p in tree and m in ("w", "u")
                             and any(n == t or n.startswith(t + "/") for t in names)]
                    if wrote:
                        writes[pid], working[pid] = f"its process tree has {wrote[0]} open for writing", None
                    else:
                        working[pid] = work(pid, previous, current)
                previous = current
            for pid in sorted(by_pid):
                rows = by_pid[pid]
                cmd = rows[0][0]
                ident = identity_token(pid, starts[pid]) if starts[pid] else "ended" if pid in ended else None
                where = "; ".join(f"{'works in' if fd == 'cwd' else 'has open'} {name}" for _, fd, name in rows[:3])
                if not ident:
                    flags["busy"] = True
                    counts["unidentified"] += 1
                    lines.append(f"unidentified: process {pid} ({cmd}) {where}; its start time cannot be read, so the "
                                 "evidence cannot be tied to one process")
                elif writes[pid]:
                    flags["busy"] = True
                    counts["writing"] += 1
                    lines.append(f"writing: process {pid} ({cmd}) {where}; {writes[pid]}; identity {ident}")
                elif destructive:
                    flags["busy"] = True
                    counts["present" if not working.get(pid) else "working"] += 1
                    lines.append(f"in the scope: process {pid} ({cmd}) {where}; a destructive operation needs the "
                                 f"scope free of every process; identity {ident}")
                elif pid in ended:
                    counts["present"] += 1
                    lines.append(f"ended (no conflict): process {pid} ({cmd}) {where}; it ended during the check")
                elif working.get(pid):
                    counts["working"] += 1
                    if disruptive and not commit:
                        flags["busy"] = True
                        lines.append(f"working: process {pid} ({cmd}) {where}; {working[pid]}; nothing seen writing "
                                     "in the scope, but a branch switch or reset could disturb it: check again shortly "
                                     f"(not a question for the owner); identity {ident}")
                    else:
                        lines.append(f"working (no conflict for this operation): process {pid} ({cmd}) {where}; "
                                     f"{working[pid]}; nothing seen writing in the scope; identity {ident}")
                else:
                    counts["present"] += 1
                    tty, state = after[pid][1], after[pid][3]
                    kids = len(descendants(pid, after))
                    how = (f"at the prompt of terminal {tty}" if tty not in NO_TTY and "s" in state[1:]
                           and "+" in state[1:] and not kids else
                           f"{'no terminal' if tty in NO_TTY else 'terminal ' + tty}, {kids} child processes, all quiet")
                    lines.append(f"present (no conflict): process {pid} ({cmd}) {where}; {how}; nothing open for "
                                 f"writing in the scope; identity {ident}")
        except (Unknown, OSError, RuntimeError, subprocess.SubprocessError) as e:
            visibilities.append((root, f"failed ({e})"))
            unknown(f"process inspection failed: {e}")
    return result()


# ---------------------------------------------------------------------------------------------------------- CLI

class Parser(argparse.ArgumentParser):
    """argparse without echo: its own errors repeat what was typed ("unrecognized arguments: --session <token>"),
    which would put a pasted credential back into a transcript. No abbreviations either."""
    def __init__(self, *a, **k):
        super().__init__(*a, allow_abbrev=False, **k)

    def error(self, message):
        if "unrecognized arguments" in message:
            message = "unrecognized arguments (not repeated here, in case one was a credential)"
        self.exit(2, f"{self.prog}: error: {message}; see --help\n")


def retired_flag(argv: list[str]) -> str | None:
    """The first retired flag among the options (not a guarded command's own words), or None."""
    for arg in argv[:argv.index("--")] if "--" in argv else argv:
        name = arg.split("=", 1)[0]
        for flag in RETIRED:
            if name == flag or (len(name) >= 5 and name.startswith("--") and flag.startswith(name)):
                return flag
    return None


def main(argv: list[str]) -> int:
    if argv == ["--self-test"]:
        failures = self_test()
        for f in failures:
            print("FAIL:", f)
        print("coordination self-test: " + ("PASS" if not failures else f"{len(failures)} FAILED"))
        return 1 if failures else 0
    flag = retired_flag(argv)
    if flag:
        print(f"error: {flag} was retired: {RETIRED[flag]}. Nothing was done, and the value given is not repeated "
              "here.", file=sys.stderr)
        return 2
    guarded = None
    if argv[:1] == ["guard"]:                         # guard [check options] -- COMMAND...
        if "--" not in argv or not argv[argv.index("--") + 1:]:
            print("error: guard needs a command: guard [check options] -- COMMAND...", file=sys.stderr)
            return 2
        cut = argv.index("--")
        argv, guarded = ["check"] + argv[1:cut], argv[cut + 1:]
    if argv[:1] == ["hook"]:                          # hook NAME [ARGS...]: git's own arguments follow, unparsed
        code, lines = hook(argv[1] if len(argv) > 1 else "", argv[2:], "" if sys.stdin.isatty() else sys.stdin.read())
        if lines:
            print("\n".join(lines), file=sys.stderr)
        return code
    parser = Parser(prog="coordination.py", description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True, parser_class=Parser)
    for name in ("acquire", "renew", "release", "transfer", "accept", "adopt", "status", "check", "archive-stale",
                 "gate", "install-hooks", "uninstall-hooks", "migrate"):
        p = sub.add_parser(name)
        p.add_argument("--repo", default=".")
        if name == "gate":
            p.add_argument("--kind", default="ref", choices=("ref", "destructive"))
            p.add_argument("--branch", action="append", help="a branch the operation changes (default: the current one)")
        if name == "archive-stale":
            p.add_argument("--dead", action="store_true", help="also unexpired claims whose holder provably died")
        if name not in ("status", "archive-stale", "gate", "install-hooks", "uninstall-hooks", "migrate"):
            p.add_argument("--holder-pid", type=int)
        if name in ("acquire", "check"):
            p.add_argument("--scope", default="checkout")
        if name == "check":
            p.add_argument("--claim", help="a claim ID this session expects to hold: busy if it does not")
        if name in ("renew", "release", "transfer", "accept", "adopt"):
            p.add_argument("--id", required=True)
        if name in ("acquire", "accept", "adopt"):
            p.add_argument("--agent", default=os.environ.get("CODING_AGENT", "agent"))
        if name in ("acquire", "renew", "transfer"):
            p.add_argument("--ttl", type=float, default=30 if name == "transfer" else 120)
        if name == "transfer":
            p.add_argument("--to", metavar="REQUEST", help="address the offer to this request (accept prints it)")
        if name == "acquire":
            p.add_argument("--intent", required=True)
            p.add_argument("--mode", default="exclusive", choices=("exclusive", "shared"))
        if name == "check":
            group = p.add_mutually_exclusive_group()
            group.add_argument("--disruptive", action="store_true")
            group.add_argument("--commit", action="store_true")
            group.add_argument("--destructive", action="store_true")
            p.add_argument("--own", action="append", default=[], metavar="PATH",
                           help="a path this session changed and is committing or carrying: one path per --own; repeat the flag for each path")
            p.add_argument("--own-preexisting", action="append", default=[], metavar="PATH",
                           help="a path changed before the claim was taken that the assignment covers: one path per flag")
            p.add_argument("--all", action="store_true")
    args = parser.parse_args(argv)
    ok = {"acquire": {"granted": 0, "conflict": 1}, "renew": {"renewed": 0}, "release": {"released": 0},
          "transfer": {"offered": 0}, "accept": {"transferred": 0, "requested": 1}, "adopt": {"recovered": 0}, "status": {"ok": 0},
          "archive-stale": {"done": 0}, "install-hooks": {"installed": 0, "partial": 1},
          "uninstall-hooks": {"removed": 0}, "migrate": {"done": 0}}
    try:
        c = args.command
        if c == "gate":
            r = claims_gate(args.repo, args.kind, args.branch)
            print(f"gate: {r['status']}")
            for line in r["reasons"]:
                print(f"evidence: {line}")
            return {"pass": 0, "refuse": 1}.get(r["status"], 2)
        if c == "check":
            r = activity_check(args.repo, parse_scope(args.scope), claim=args.claim, disruptive=args.disruptive,
                               destructive=args.destructive, commit=args.commit, holder_pid=args.holder_pid,
                               own=args.own,
                               own_preexisting=args.own_preexisting, show_all=args.all)
            out = sys.stderr if guarded else sys.stdout    # a guarded command keeps standard output to itself
            print(f"verdict: {r['verdict']}", file=out)
            print(f"coordination: {r['coordination']}", file=out)
            print(f"visibility: {r['visibility']}", file=out)
            for line in r["evidence"]:
                print(f"evidence: {line}", file=out)
            print(f"session holder: {r['holder'] or 'not established (only this command excluded)'}", file=out)
            print(f"excluded as this session's own processes: {len(r['excluded'])}", file=out)
            code = {"idle": 0, "busy": 1}.get(r["verdict"], 2)
            if not guarded:
                return code
            if code != 0:                             # the one place the verdict and the command meet: no chain to cut
                print(f"guard: not run ({r['verdict']}): {' '.join(guarded)}", file=sys.stderr)
                return code
            sys.stderr.flush()
            try:
                os.execvp(guarded[0], guarded)
            except OSError as e:
                print(f"guard: {guarded[0]} could not be started: {e}", file=sys.stderr)
                return 127
        if c == "acquire":
            r = acquire(args.repo, parse_scope(args.scope), mode=args.mode, intent=args.intent, ttl_minutes=args.ttl,
                        holder_pid=args.holder_pid, agent=args.agent)
        elif c == "renew":
            r = renew(args.repo, args.id, args.ttl, holder_pid=args.holder_pid)
        elif c == "release":
            r = release(args.repo, args.id, holder_pid=args.holder_pid)
        elif c == "transfer":
            r = offer_transfer(args.repo, args.id, args.ttl, to=args.to, holder_pid=args.holder_pid)
        elif c == "accept":
            r = accept_transfer(args.repo, args.id, holder_pid=args.holder_pid, agent=args.agent)
        elif c == "adopt":
            r = adopt(args.repo, args.id, holder_pid=args.holder_pid, agent=args.agent)
        elif c == "status":
            r = status(args.repo)
        elif c == "install-hooks":
            r = install_hooks(args.repo)
        elif c == "uninstall-hooks":
            r = uninstall_hooks(args.repo)
        elif c == "migrate":
            r = migrate(args.repo)
        else:
            r = archive_stale(args.repo, dead=args.dead)
        print(json.dumps(r, indent=2))
        return ok[c].get(r["status"], 2)
    except Usage as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


# ---------------------------------------------------------------------------------------------------------- self-test

# A cooperating agent: prints {"pid": ...}, performs one action, prints its result, optionally renews its own claim
# when a file appears, and stays alive until the stop file appears.
AGENT = r"""
import json, os, sys, time
sys.dont_write_bytecode = True
sys.path.insert(0, sys.argv[1])
import coordination as c
c.pid_namespace_isolated = lambda: False              # the self-test's processes share one namespace wherever it runs
c.MIN_HOLDER_AGE = 0                                  # fixture agents are seconds old; the age rule has its own case
repo, action, stop = sys.argv[2], sys.argv[3], sys.argv[4]
args = json.loads(sys.argv[5])
me = os.getpid()
print(json.dumps({"pid": me}), flush=True)
if action == "race":
    while not os.path.exists(args["go"]):
        time.sleep(0.002)
    r = c.acquire(repo, c.parse_scope(args["scope"]), mode=args["mode"], intent="race", ttl_minutes=30, holder_pid=me,
                  lock_timeout=30)
elif action == "acquire":
    r = c.acquire(repo, c.parse_scope(args["scope"]), intent="x", ttl_minutes=30, holder_pid=me,
                  agent=args.get("agent", "agent"))
    if r["status"] == "granted" and args.get("offer"):
        r["offer"] = c.offer_transfer(repo, r["claim"]["id"], 30, holder_pid=me)
elif action == "renew":
    r = c.renew(repo, args["id"], 30, holder_pid=me)
elif action == "accept":
    r = c.accept_transfer(repo, args["id"], holder_pid=me, agent=args.get("agent", "successor"))
elif action == "call":                                # one operation by claim ID alone, as another session
    r = getattr(c, args["fn"])(repo, args["id"], holder_pid=me)
elif action == "check":
    r = c.activity_check(repo, claim=args.get("claim"), holder_pid=me)
elif action == "renew-loop":                          # renews as its parent's session (automatic holder resolution)
    out, deadline = [], time.monotonic() + 30             # until the claim has been gone a few times, however long the release takes
    while out.count("missing") < 5 and time.monotonic() < deadline:
        out.append(c.renew(repo, args["id"], 30)["status"])
        if len(out) == 1:
            print("{}", flush=True)                        # one renewal is done: now the release may come, among the next ones
        time.sleep(0.01)
    r = {"status": out}
print(json.dumps(r), flush=True)
for step in args.get("then", []):                     # later steps, each once its file appears (it may name a request)
    while not os.path.exists(step["when"]):
        time.sleep(0.01)
    cid = args.get("id") or r["claim"]["id"]
    if step["do"] == "address":
        out = c.offer_transfer(repo, cid, 30, to=open(step["when"]).read().strip() or None, holder_pid=me)
    elif step["do"] == "accept":
        out = c.accept_transfer(repo, cid, holder_pid=me, agent=args.get("agent", "successor"))
    else:
        out = c.renew(repo, cid, 30, holder_pid=me)
    print(json.dumps(out), flush=True)
if args.get("renew_when"):
    while not os.path.exists(args["renew_when"]):
        time.sleep(0.02)
    print(json.dumps(c.renew(repo, r["claim"]["id"], 30, holder_pid=me)), flush=True)
while not os.path.exists(stop):
    time.sleep(0.05)
"""

# A person's terminal tab: an interactive shell in a real pseudo-terminal, waiting at its prompt in DIR. It prints
# {"helper": ..., "pid": <the shell>}, types `sleep 300` into the shell once TYPE exists, and closes the terminal when
# STOP exists. The shell is the helper's child, never the self-test's descendant.
TERMINAL = r"""
import json, os, pty, select, sys
cwd, typed, stop = sys.argv[1], sys.argv[2], sys.argv[3]
pid, fd = pty.fork()
if pid == 0:
    os.chdir(cwd)
    os.execve("/bin/sh", ["sh"], {"PATH": "/usr/bin:/bin", "PS1": "$ ", "TERM": "dumb"})
print(json.dumps({"helper": os.getpid(), "pid": pid}), flush=True)
sent = False
while not os.path.exists(stop):
    if not sent and os.path.exists(typed):
        os.write(fd, b"sleep 300 >typed.out\n")
        sent = True
    if select.select([fd], [], [], 0.05)[0]:
        try:
            os.read(fd, 4096)
        except OSError:
            break
os.close(fd)
"""

HOLD_LOCK = r"""
import os, sys, time
sys.dont_write_bytecode = True
sys.path.insert(0, sys.argv[1])
import coordination as c
reg = c.Registry(c.checkout_root(sys.argv[2]))
reg.ensure()
with reg.locked(10):
    if sys.argv[3] == "publish":
        (reg.claims / (c.TMP_PREFIX + "interrupted")).write_text('{"kind": "claim", "version"')
    print("locked", flush=True)
    time.sleep(120)
"""


def tree_digest(root: Path) -> str:
    h = hashlib.sha256()
    for p in sorted(root.rglob("*")):
        st = p.lstat()
        h.update(f"{p.relative_to(root).as_posix()}\0{stat.S_IFMT(st.st_mode)}\0{st.st_mtime_ns}\0".encode())
        if p.is_file() and not p.is_symlink():
            h.update(p.read_bytes())
    return h.hexdigest()


def self_test() -> list[str]:
    """Real processes and fixture repositories under one private directory. Explicit checks, so it runs under -O."""
    failures: list[str] = []
    if os.name != "posix" or fcntl is None:
        return ["this self-test needs a POSIX system with fcntl (macOS or Linux)"]
    for tool in ("git", "ps", "lsof"):
        if shutil.which(tool) is None:
            return [f"{tool} is required by this self-test"]
    pycache_before = (HERE / "__pycache__").exists()
    # Run from inside a Codex thread, the fixtures would carry its marker and be refused: they stand for other runtimes.
    markers = {m: os.environ.pop(m) for m in RUNTIME_VARIABLES if m in os.environ}
    base = Path(tempfile.mkdtemp(prefix="coordination-")).resolve()
    children: list[subprocess.Popen] = []
    orphans: dict[int, str | None] = {}               # pid -> start time: never signal a reused PID
    agents: list[int] = []
    stop = base / "stop"
    env = dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", GIT_AUTHOR_NAME="t",
               GIT_AUTHOR_EMAIL="t@example.invalid", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.invalid",
               PYTHONDONTWRITEBYTECODE="1")

    def fail(msg: str) -> None:                       # a credential, real or synthetic, never reaches failure output
        failures.append(re.sub(r"[0-9a-f]{32,}", "<hex withheld>", msg))

    def repo(name: str) -> Path:
        root = base / name
        (root / "src" / "parser").mkdir(parents=True)
        (root / "src" / "parser" / "a.py").write_text("x = 1\n")
        (root / "docs").mkdir()
        for args in (["init", "-q"], ["add", "."], ["commit", "-q", "-m", "init"]):
            subprocess.run(["git", "-C", str(root), *args], env=env, check=True, capture_output=True)
        return root

    def kill(pid: int) -> None:
        """SIGKILL an orphan we started, if it is still that process, and wait until it is gone."""
        if orphans.pop(pid, None) != process_start(pid):
            return
        try:
            os.kill(pid, signal.SIGKILL)
        except ProcessLookupError:
            return
        for _ in range(250):
            if process_start(pid) is None:
                return
            time.sleep(0.02)

    def agent(root: Path, action: str, child: bool = False, **args) -> tuple[subprocess.Popen, int]:
        """Another agent's process: detached (not our descendant) unless child is set."""
        command = [sys.executable, "-B", "-c", AGENT, str(HERE), str(root), action, str(stop), json.dumps(args)]
        if not child:
            command = ["sh", "-c", '"$@" </dev/null &', "sh", *command]
        p = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env)
        children.append(p)
        if not child:
            p.wait(timeout=30)
        first = p.stdout.readline()
        pid = json.loads(first)["pid"] if first else -1
        if not child and pid > 0:
            orphans[pid] = process_start(pid)
            agents.append(pid)
        return p, pid

    def reply(handle) -> dict:
        line = handle[0].stdout.readline()
        if not line:
            return {"status": "crashed: " + ((handle[0].stderr.read().strip().splitlines() or ["?"])[-1])[:150]}
        return json.loads(line)

    def orphan(command: str, cwd: Path) -> int:
        """A process that is not our descendant: another agent's server or shell, as far as the check can tell."""
        out = subprocess.run(["sh", "-c", f"{command} </dev/null >/dev/null 2>&1 & echo $!"], cwd=cwd,
                             capture_output=True, text=True, timeout=30)
        pid = int(out.stdout.strip())
        time.sleep(0.1)
        orphans[pid] = process_start(pid)
        return pid

    terminal_stop = base / "stop-terminals"

    def terminal(cwd: Path) -> tuple[int, Path]:
        """(shell pid, file that makes it type a command): an interactive shell at its prompt in a real terminal,
        working in cwd, not our descendant. Returns once the shell sits idle in its terminal's foreground."""
        typed = base / f"type-{secrets.token_hex(4)}"
        p = subprocess.Popen(["sh", "-c", '"$@" </dev/null &', "sh", sys.executable, "-B", "-c", TERMINAL, str(cwd),
                              str(typed), str(terminal_stop)], cwd=base, stdout=subprocess.PIPE, text=True, env=env)
        children.append(p)
        p.wait(timeout=30)
        info = json.loads(p.stdout.readline())
        for pid in (info["helper"], info["pid"]):
            orphans[pid] = process_start(pid)
        for _ in range(250):
            flags = subprocess.run(["ps", "-o", "stat=", "-p", str(info["pid"])], capture_output=True,
                                   text=True).stdout.strip()[1:]
            if "s" in flags and "+" in flags and not descendants(info["pid"], process_table()):
                break
            time.sleep(0.02)
        else:
            fail(f"the fixture terminal never sat idle at its prompt ({flags!r})")
        time.sleep(0.2)
        return info["pid"], typed

    def fixture_claim(root: Path, scope: dict, *, mode="exclusive", pid=None, start="auto", host=None, boot="auto",
                      expires_in=30, extra=None) -> str:
        reg = Registry(root)
        reg.ensure()
        now = utcnow()
        cid = now.strftime("%Y%m%dT%H%M%SZ") + "-" + secrets.token_hex(4)
        if start == "auto":
            start = process_start(pid) if pid else None
        claim = {"kind": "claim", "version": CLAIM_VERSION, "id": cid,
                 "holder": {"agent": "other-agent", "host": host or socket.gethostname(),
                            "pid": pid, "process_start": start, "boot": boot_id() if boot == "auto" else boot},
                 "scope": scope, "mode": mode, "intent": "fixture", "created": stamp(now - datetime.timedelta(hours=2)),
                 "expires": stamp(now + datetime.timedelta(minutes=expires_in)), **(extra or {})}
        reg.publish(claim)
        return cid

    def clear(root: Path) -> None:
        for p in (root / STATE / "claims").glob("*"):
            if p.is_file() or p.is_symlink():
                p.unlink()

    def end_agents() -> None:
        """Every agent started so far exits; fixture holders such as `holder` keep running."""
        stop.touch()
        for p in children:
            if p.args[0] != "sh":
                try:
                    p.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    p.kill()
        for pid in agents:
            for _ in range(250):
                if pid not in orphans or process_start(pid) != orphans[pid]:
                    break
                time.sleep(0.02)
            kill(pid)
        agents.clear()
        stop.unlink()

    def expect(label: str, res: dict, want: str, fragment: str = "") -> None:
        text = json.dumps(res)
        if res.get("status", res.get("verdict")) != want or fragment not in text:
            fail(f"{label}: expected {want} {fragment!r}, got {text[:320]}")

    def fake_lsof() -> Path:
        """An lsof that sees only PID 1: every other process of the owner is uninspected (partial visibility)."""
        fake = base / "fake-lsof"
        fake.write_text("#!/bin/sh\necho p1\necho fcwd\necho n/\n")
        fake.chmod(0o755)
        return fake

    def refused_usage(label: str, call) -> None:
        try:
            call()
            fail(f"{label}: accepted")
        except Usage:
            pass

    def watchdog(signum, frame):
        raise TimeoutError("the self-test took longer than 300 s: a child process is blocking")
    previous = signal.signal(signal.SIGALRM, watchdog)
    signal.alarm(300)
    checkout = parse_scope("checkout")
    me = os.getpid()
    module = sys.modules[__name__]
    real_namespace_test = module.pid_namespace_isolated
    module.pid_namespace_isolated = lambda: False     # restored in finally; its own case below sets True
    real_age = module.MIN_HOLDER_AGE
    module.MIN_HOLDER_AGE = 0                         # fixture holders are seconds old; the age rule has its own case
    try:
        tool = [sys.executable, "-B", str(HERE / "coordination.py")]

        def cli(root: Path, *args, stdin=None) -> subprocess.CompletedProcess:
            return subprocess.run([*tool, *args], cwd=root, env=env, capture_output=True, text=True, input=stdin,
                                  timeout=120)

        # ---- races between independent agent processes (the first race also creates the registry)
        root = repo("race")
        go = base / "go"

        def race(scopes):
            go.unlink(missing_ok=True)
            racers = [agent(root, "race", scope=s, mode=m, go=str(go)) for s, m in scopes]
            time.sleep(0.3)
            go.touch()
            return [reply(r)["status"] for r in racers]

        results = race([("checkout", "exclusive")] * 8)
        live = sorted((root / STATE / "claims").glob("*.json"))
        if results.count("granted") != 1 or results.count("conflict") != 7 or len(live) != 1:
            fail(f"8 simultaneous overlapping requests: {results}, {len(live)} claims")
        end_agents()
        clear(root)
        results = race([(f"paths=area{i}/**", "exclusive") for i in range(6)])
        if results != ["granted"] * 6:
            fail(f"6 simultaneous non-overlapping requests: {results}")
        end_agents()
        clear(root)

        # ---- registry created concurrently: another agent's mkdir wins between our check and our mkdir
        racing = repo("mkdir-race")
        original_mkdir = Path.mkdir

        def mkdir_after_another_agent(self, *args, **kwargs):
            original_mkdir(self, *args, **{**kwargs, "exist_ok": True})
            return original_mkdir(self, *args, **kwargs)
        Path.mkdir = mkdir_after_another_agent
        try:
            expect("registry created concurrently", acquire(racing, checkout, intent="x", holder_pid=me), "granted")
        finally:
            Path.mkdir = original_mkdir

        # ---- shared, exclusive and branch semantics (fixture holders are independent processes)
        holder = orphan("sleep 300", base)
        fixture_claim(root, parse_scope("paths=docs/**"), mode="shared", pid=holder)
        expect("shared beside shared", acquire(root, parse_scope("paths=docs/**"), mode="shared", intent="read",
                                               holder_pid=me), "granted")
        expect("exclusive beside shared", acquire(root, parse_scope("paths=docs/x/**"), intent="edit", holder_pid=me),
               "conflict", '"state": "live"')
        clear(root)
        fixture_claim(root, checkout, pid=holder)
        expect("shared beside exclusive checkout", acquire(root, parse_scope("paths=docs/**"), mode="shared",
                                                           intent="read", holder_pid=me), "conflict")
        clear(root)
        fixture_claim(root, parse_scope("branch=feature"), pid=holder)
        expect("paths beside a branch claim", acquire(root, parse_scope("paths=src/**"), intent="e", holder_pid=me),
               "granted")
        clear(root)
        fixture_claim(root, parse_scope("branch=feature"), pid=holder)
        expect("checkout beside a branch claim", acquire(root, checkout, intent="switch", holder_pid=me), "conflict")
        expect("same branch twice", acquire(root, parse_scope("branch=feature"), intent="p", holder_pid=me), "conflict")
        clear(root)

        # ---- lifetime: expired-but-running, PID reuse, unknown, another host, reboot, pending transfer
        fixture_claim(root, checkout, pid=holder, expires_in=-5)
        expect("expired claim whose holder runs", acquire(root, checkout, intent="x", holder_pid=me), "conflict",
               "expired-held")
        clear(root)
        fixture_claim(root, checkout, pid=holder, start="lstart:Thu Jan  1 00:00:00 1970")
        expect("reused PID, not expired", acquire(root, checkout, intent="x", holder_pid=me), "conflict",
               "holder-dead-unexpired")
        clear(root)
        cid = fixture_claim(root, checkout, pid=holder, start="lstart:Thu Jan  1 00:00:00 1970", expires_in=-5)
        r = acquire(root, checkout, intent="x", holder_pid=me)
        expect("reused PID and expired: archived as stale", r, "granted")
        if cid not in r.get("archived", []) or not (root / STATE / "claims" / "stale" / f"{cid}.json").exists():
            fail(f"stale claim not archived: {r}")
        clear(root)
        offer = {"transfer": {"token_sha256": "0" * 64, "offered": stamp(utcnow()),
                              "expires": stamp(utcnow() + datetime.timedelta(minutes=10))}}
        fixture_claim(root, checkout, pid=holder, start="lstart:x", expires_in=-5, extra=offer)
        expect("expired, holder dead, transfer pending: still protected", acquire(root, checkout, intent="x",
                                                                                  holder_pid=me), "conflict",
               "transfer-pending")
        clear(root)
        fixture_claim(root, checkout, pid=None, start=None, expires_in=-5)
        expect("holder identity not recorded", acquire(root, checkout, intent="x", holder_pid=me), "conflict",
               "expired-unknown")
        clear(root)
        fixture_claim(root, checkout, pid=holder, host="another-machine.example", expires_in=-60)
        expect("claim from another machine", acquire(root, checkout, intent="x", holder_pid=me), "conflict",
               "another host")
        clear(root)
        recorded_start = process_start(holder)
        saved_reader = _identity.process_start
        _identity.process_start = lambda pid: None
        try:
            state = holder_state({"pid": holder, "process_start": recorded_start, "host": socket.gethostname(),
                                  "boot": boot_id()}, here())[0]
            if state != "unknown":
                fail(f"a live holder whose start time cannot be read was {state}, not unknown")
        finally:
            _identity.process_start = saved_reader
        fixture_claim(root, checkout, pid=holder, boot="previous-boot", expires_in=-5)
        expect("holder from before a reboot, expired", acquire(root, checkout, intent="x", holder_pid=me), "granted")
        clear(root)

        # ---- registry lock: timeout, death inside the critical section, interrupted publication
        locker = subprocess.Popen([sys.executable, "-B", "-c", HOLD_LOCK, str(HERE), str(root), "plain"],
                                  stdout=subprocess.PIPE, text=True, env=env)
        children.append(locker)
        locker.stdout.readline()
        t0 = time.monotonic()
        expect("registry lock held elsewhere", acquire(root, checkout, intent="x", holder_pid=me, lock_timeout=0.5),
               "unknown", "stayed locked")
        if not 0.4 < time.monotonic() - t0 < 5:
            fail(f"lock timeout took {time.monotonic() - t0:.2f}s")
        locker.send_signal(signal.SIGKILL)
        locker.wait()
        t0 = time.monotonic()
        r = acquire(root, checkout, intent="after a crash", holder_pid=me, lock_timeout=5)
        expect("lock after its holder was killed inside the critical section", r, "granted")
        if time.monotonic() - t0 > 2:
            fail("the lock of a killed process was not released promptly")
        release(root, r["claim"]["id"], holder_pid=me)
        inode = os.stat(root / STATE / "claims.lock").st_ino
        writer = subprocess.Popen([sys.executable, "-B", "-c", HOLD_LOCK, str(HERE), str(root), "publish"],
                                  stdout=subprocess.PIPE, text=True, env=env)
        children.append(writer)
        writer.stdout.readline()
        writer.send_signal(signal.SIGKILL)
        writer.wait()
        r = acquire(root, checkout, intent="after an interrupted publication", holder_pid=me)
        expect("acquire after an interrupted publication", r, "granted")
        st = status(root)
        if st.get("leftovers") != [TMP_PREFIX + "interrupted"] or len(st.get("claims", [])) != 1:
            fail(f"interrupted publication: {st}")
        if os.stat(root / STATE / "claims.lock").st_ino != inode:
            fail("the registry lock file was replaced")
        release(root, r["claim"]["id"], holder_pid=me)

        # A machine where not every process can be seen (CI runners) answers unknown where others answer idle.
        seen_here = activity_check(repo("visibility"), holder_pid=me)
        partial_env = seen_here["verdict"] == "unknown" and all(e.startswith("process visibility: partial")
                                                                for e in seen_here["evidence"])
        if partial_env:                               # on standard output, so the validator's log shows the coverage
            print("NOTE: process visibility is partial here: idle checks were asserted as unknown; claims, transfers "
                  "and requests were exercised in full")

        def expect_idle(label: str, res: dict, fragment: str = "") -> None:
            if not partial_env:
                expect(label, res, "idle", fragment)
            elif res["verdict"] != "unknown" or fragment not in json.dumps(res) or not all(
                    e.startswith(("process visibility: partial", "present (no conflict)", "working (no conflict",
                                  "ended (no conflict)"))
                    or re.match(r"\d+ matching processes \(0 writing, \d+ working, \d+ present, 0 unidentified\)", e)
                    or "uncommitted" in e or "more not shown" in e
                    or e.startswith(("staged: ", "preserved: ", "declared with --own-preexisting"))
                    for e in res["evidence"]):
                fail(f"{label} (partial-visibility machine): expected unknown with only partial-visibility evidence, "
                     f"got {json.dumps(res)[:300]}")
        # ---- ownership: the holder's process identity, never the claim ID; renewal by the holder only; renew vs release
        r = acquire(root, checkout, intent="ownership", holder_pid=me)
        cid = r["claim"]["id"]
        expect("acquire prints the public ID and no session token", r, "granted")
        if "session" in json.dumps(r):
            fail("acquire returned a session field")
        for fn in ("renew", "release", "offer_transfer"):
            expect(f"another process with only the claim ID: {fn}", reply(agent(root, "call", fn=fn, id=cid)), "refused",
                   "a claim ID is not ownership")
        expect("another process naming the claim ID in a check", reply(agent(root, "check", claim=cid)), "busy",
               "held by another session")
        expect("another process with only the claim ID: adopt (the holder lives)",
               reply(agent(root, "call", fn="adopt", id=cid)), "refused", "live")
        expect("another process with only the claim ID: accept (nothing offered)",
               reply(agent(root, "call", fn="accept_transfer", id=cid)), "refused", "no open transfer")
        expect("this session acquiring again", acquire(root, checkout, intent="again", holder_pid=me), "conflict",
               "renew it rather than acquire again")
        expect_idle("a check naming this session's claim", activity_check(root, claim=cid, holder_pid=me))
        expect("a check naming a claim that is not active", activity_check(root, claim="20260101T000000Z-00000000",
                                                                           holder_pid=me), "busy", "not active here")
        refused_usage("a check naming something that is not a claim ID", lambda: activity_check(root, claim="x" * 32))
        reused = fixture_claim(root, parse_scope("resource=reuse-test"), pid=me, start="lstart:Thu Jan  1 00:00:00 1970")
        expect("this PID with another start time is not this session's holder",
               renew(root, reused, holder_pid=me), "refused", "a claim ID is not ownership")
        expect("a reused PID's claim is not this session's in a check",
               activity_check(root, parse_scope("resource=reuse-test"), claim=reused, holder_pid=me), "busy",
               "held by another session")
        (root / STATE / "claims" / f"{reused}.json").unlink()
        loop = agent(root, "renew-loop", child=True, id=cid)
        loop[0].stdout.readline()
        rel = release(root, cid, holder_pid=me)
        renewed = reply(loop)["status"]
        if rel["status"] != "released" or (root / STATE / "claims" / f"{cid}.json").exists():
            fail(f"release during renewals: {rel}")
        if not isinstance(renewed, list) or "renewed" not in renewed or "missing" not in renewed:
            fail(f"the renew/release race did not interleave: {renewed}")
        elif "renewed" in renewed[renewed.index("missing"):]:
            fail(f"a claim was renewed after its release: {renewed}")
        expect("renewal of a released claim", renew(root, cid, holder_pid=me), "missing")
        end_agents()

        # ---- transfer: offered by the holder, requested by successors, addressed by the holder to one of them, and
        # accepted by that one process alone, under the lock, audited. The credential stays in private state; this
        # test reads it only to tamper with it and to look for it, and never prints it.
        def trigger(name: str, text: str = "") -> None:
            tmp = base / f".{name}.tmp"
            tmp.write_text(text)
            tmp.replace(base / name)

        def steps(*names: str, do: str) -> list:
            return [{"when": str(base / n), "do": do} for n in names]

        t = repo("transfer")
        (t / "docs" / "earlier.md").write_text("present before the claim\n")
        a = agent(t, "acquire", scope="checkout", agent="claude-code", offer=True,
                  then=steps("addr-1", "addr-2", "addr-3", do="address") + steps("renew-a", do="renew"))
        offered = reply(a)
        cid = offered["claim"]["id"]
        cred = t / STATE / "credentials" / f"{cid}.transfer"
        secret = cred.read_text().strip() if cred.is_file() else ""
        seen_secrets = {secret}
        if offered.get("offer", {}).get("status") != "offered" or not SECRET.match(secret):
            fail("transfer: the offer was not made, or its credential was not stored")
        elif secret in json.dumps(offered) or "token" in json.dumps(offered):
            fail("transfer: the offer's output carries its credential")
        elif offered["offer"].get("addressed_to") is not None:
            fail("transfer: an offer made without --to names a recipient")
        if cred.stat().st_mode & 0o077 or cred.parent.stat().st_mode & 0o077:
            fail("transfer: the credential or its directory is readable by others")
        if secret and secret in (t / STATE / "claims" / f"{cid}.json").read_text():
            fail("transfer: the claim record holds the credential itself")
        expect("a third agent while a transfer is open", reply(agent(t, "acquire", scope="checkout")), "conflict")
        cred.write_text(secrets.token_hex(32) + "\n")                   # a credential that is not the offer's
        expect("accept against a credential that does not match the offer", reply(agent(t, "accept", id=cid)),
               "refused", "does not match")
        cred.write_text(secret + "\n")
        cred.chmod(0o644)
        expect("accept against a credential readable by others", reply(agent(t, "accept", id=cid)), "unknown",
               "not a private file")
        cred.chmod(0o600)
        cred.rename(base / "moved-credential")
        cred.symlink_to(base / "moved-credential")
        expect("accept against a symlinked credential", reply(agent(t, "accept", id=cid)), "unknown", "safely")
        cred.unlink()
        (base / "moved-credential").rename(cred)
        # Two sessions that know the same claim ID, with the same --agent label: neither can take an offer addressed
        # to nobody; each only records a request.
        before = json.loads((t / STATE / "claims" / f"{cid}.json").read_text())
        b = agent(t, "accept", id=cid, agent="successor", then=steps("go-b1", "go-both", do="accept"))
        x = agent(t, "accept", id=cid, agent="successor", then=steps("go-x1", "go-both", do="accept"))
        rb, rx = reply(b), reply(x)
        expect("transfer: an unaddressed offer is only requested (first session)", rb, "requested")
        expect("transfer: an unaddressed offer is only requested (second session, same label)", rx, "requested")
        if not rb.get("request") or rb.get("request") == rx.get("request"):
            fail(f"transfer: two sessions got no request, or the same one: {rb.get('request')} {rx.get('request')}")
        claim = json.loads((t / STATE / "claims" / f"{cid}.json").read_text())
        if (claim["holder"] != before["holder"] or claim["expires"] != before["expires"]
                or {k: claim["transfer"][k] for k in ("offered", "expires", "token_sha256")}
                != {k: before["transfer"][k] for k in ("offered", "expires", "token_sha256")}):
            fail("transfer: a request changed the holder, the claim's expiry or the offer")
        if [r["pid"] for r in claim["transfer"]["requests"]] != [b[1], x[1]]:
            fail(f"transfer: the requests do not name both sessions: {claim['transfer']['requests']}")
        expect("another session cannot address the offer", offer_transfer(t, cid, to=rb["request"], holder_pid=me),
               "refused", "not the recorded holder")
        refused_usage("accept naming another session's process as this one's holder",
                      lambda: accept_transfer(t, cid, holder_pid=b[1]))
        refused_usage("transfer --to with a value that is not a request ID",
                      lambda: offer_transfer(t, cid, to="0ffe" * 16, holder_pid=me))
        trigger("addr-1", "r-00000000")
        expect("the holder cannot address a request nobody made", reply(a), "refused", "no open request")
        trigger("addr-2", rb["request"])
        addressed = reply(a)
        expect("the holder addresses the offer to the first session's request", addressed, "offered", rb["request"])
        seen_secrets.add(cred.read_text().strip())
        trigger("go-x1")
        expect("the other session cannot accept an offer addressed to the first, with its ID and label",
               reply(x), "refused", "addressed to another session")
        trigger("addr-3", rx["request"])
        expect("the holder re-addresses the offer to the second session", reply(a), "offered", rx["request"])
        seen_secrets.add(cred.read_text().strip())
        trigger("go-b1")
        expect("re-addressing withdraws the first session's authority", reply(b), "refused",
               "addressed to another session")
        trigger("go-both")                            # both accept at once: the lock serializes, the identity decides
        results = {reply(b)["status"], reply(x)["status"]}
        if results != {"refused", "transferred"}:
            fail(f"transfer: a concurrent accept by both sessions gave {sorted(results)}")
        if cred.exists():
            fail("transfer: acceptance left the credential in place")
        trigger("renew-a")
        expect("the former holder cannot renew after the transfer", reply(a), "refused", "not the recorded holder")
        claim = json.loads((t / STATE / "claims" / f"{cid}.json").read_text())
        hist = claim.get("history", [])
        if (claim["holder"]["pid"] != x[1] or len(hist) != 1 or hist[0]["event"] != "transferred"
                or hist[0]["from"]["pid"] != a[1] or hist[0]["to"]["pid"] != x[1] or "session" in json.dumps(claim)
                or "transfer" in claim or claim.get("preexisting") != ["docs/earlier.md"] or claim["version"] != 2):
            fail(f"transfer record, 12/21 record of pre-existing changes kept: {json.dumps(claim)[:400]}")
        kill(a[1])
        expect("the transferred claim stays live after the former holder ended", status(t), "ok", '"state": "live"')
        expect("another session cannot release the transferred claim", release(t, cid, holder_pid=me), "refused",
               "not the recorded holder")
        expect("a third agent after the transfer", acquire(t, checkout, intent="x", holder_pid=me), "conflict", "live")
        expect("accepting the same offer twice", reply(agent(t, "accept", id=cid)), "refused", "no open transfer")
        end_agents()
        clear(t)
        # A new offer replaces the earlier one: a kept copy of the earlier credential no longer works.
        mine_t = acquire(t, checkout, intent="offer twice", holder_pid=me)["claim"]["id"]
        expect("offer", offer_transfer(t, mine_t, holder_pid=me), "offered")
        first_secret = (t / STATE / "credentials" / f"{mine_t}.transfer").read_text()
        expect("offer again", offer_transfer(t, mine_t, holder_pid=me), "offered")
        second_secret = (t / STATE / "credentials" / f"{mine_t}.transfer").read_text()
        (t / STATE / "credentials" / f"{mine_t}.transfer").write_text(first_secret)
        expect("an earlier offer's credential after a new offer", reply(agent(t, "accept", id=mine_t)), "refused",
               "does not match")
        (t / STATE / "credentials" / f"{mine_t}.transfer").write_text(second_secret)
        s = agent(t, "accept", id=mine_t, then=steps("go-s", do="accept"))
        asked = reply(s)
        expect("the current offer is requested", asked, "requested")
        expect("the holder addresses it", offer_transfer(t, mine_t, to=asked.get("request"), holder_pid=me), "offered")
        if first_secret.strip() in json.dumps(asked) or second_secret.strip() in json.dumps(asked):
            fail("transfer: a request printed a credential")
        trigger("go-s")
        expect("the addressed session accepts", reply(s), "transferred")
        end_agents()
        clear(t)
        # A holder that dies with its offer addressed: protected until the offer lapses; the recipient can accept.
        d = agent(t, "acquire", scope="paths=docs/**", offer=True, then=steps("addr-d", do="address"))
        offered = reply(d)
        cid = offered["claim"]["id"]
        e = agent(t, "accept", id=cid, then=steps("go-e", do="accept"))
        trigger("addr-d", reply(e).get("request", ""))
        expect("the holder addresses the offer before it ends", reply(d), "offered")
        kill(d[1])
        expect("a third agent while a dead holder's offer is open", acquire(t, parse_scope("paths=docs/**"),
                                                                            intent="x", holder_pid=me), "conflict",
               "transfer-pending")
        expect("adopting while an addressed offer of a dead holder is open", adopt(t, cid, holder_pid=me), "refused",
               "addressed to request")
        expect("releasing a dead holder's claim", release(t, cid, holder_pid=me), "refused", "archive-stale --dead")
        trigger("go-e")
        expect("the addressed successor accepts after the holder died", reply(e), "transferred")
        end_agents()
        clear(t)
        # A holder that dies before addressing its offer: nobody can accept it, so adopt recovers the claim at once and
        # clears the offer and its credential; what the holder left is recorded as earlier changes, as for any recovery.
        d = agent(t, "acquire", scope="paths=docs/**", offer=True)
        cid = reply(d)["claim"]["id"]
        asker = agent(t, "accept", id=cid, then=steps("go-asker", do="accept"))
        expect("a session requests the offer before the holder ends", reply(asker), "requested")
        expect("adopting while the holder of an unaddressed offer runs", adopt(t, cid, holder_pid=me), "refused", "live")
        left = t / "docs" / "left-by-holder.md"
        left.write_text("the ended session's unfinished work\n")
        kill(d[1])
        expect("accept after the holder died unaddressed", reply(agent(t, "accept", id=cid)), "refused",
               f"adopt --id {cid}")
        got = adopt(t, cid, holder_pid=me, agent="codex")
        expect("a dead holder's unaddressed offer does not delay recovery", got, "recovered", "withdrawn")
        recorded = json.loads((t / STATE / "claims" / f"{cid}.json").read_text())
        if "transfer" in recorded or (t / STATE / "credentials" / f"{cid}.transfer").exists():
            fail("recovery left the dead holder's unaddressed offer or its credential")
        if recorded["history"][-1]["event"] != "recovered" or "docs/left-by-holder.md" not in recorded.get("preexisting", []):
            fail("recovery of an offered claim did not record the dead session's changes as earlier ones")
        trigger("go-asker")
        expect("a session that requested the ended offer cannot accept it", reply(asker), "refused",
               "no open transfer")
        left.unlink()
        end_agents()
        clear(t)
        # An offer an earlier revision made (no private credential) still protects a dead holder's claim until it lapses.
        d = agent(t, "acquire", scope="paths=docs/**", offer=True)
        cid = reply(d)["claim"]["id"]
        Registry(t).drop_credential(cid)
        kill(d[1])
        expect("adopting while an earlier revision's offer is open", adopt(t, cid, holder_pid=me), "refused", "pending")
        reg = Registry(t)
        lapsing = json.loads((t / STATE / "claims" / f"{cid}.json").read_text())
        lapsing["transfer"]["offered"] = stamp(utcnow() - datetime.timedelta(minutes=31))
        lapsing["transfer"]["expires"] = stamp(utcnow() - datetime.timedelta(minutes=1))
        reg.publish(lapsing)
        expect("once the offer lapsed, the dead holder's claim is recovered", adopt(t, cid, holder_pid=me),
               "recovered")
        end_agents()
        clear(t)
        lapsed = {"transfer": {"token_sha256": hashlib.sha256(b"t0").hexdigest(),
                               "offered": stamp(utcnow() - datetime.timedelta(minutes=30)),
                               "expires": stamp(utcnow() - datetime.timedelta(minutes=1)),
                               "recipient": {"id": "r-0000aaaa", "at": stamp(utcnow()), "agent": "successor",
                                             "host": socket.gethostname(), "boot": boot_id(), "pid": me,
                                             "process_start": process_start(me)}}}
        cid = fixture_claim(t, checkout, pid=holder, extra=lapsed)
        expect("accepting a lapsed offer addressed to this very process", accept_transfer(t, cid, holder_pid=me),
               "refused", "no open transfer")
        clear(t)
        many = {"transfer": {"token_sha256": hashlib.sha256(b"t1").hexdigest(), "offered": stamp(utcnow()),
                             "expires": stamp(utcnow() + datetime.timedelta(minutes=30)),
                             "requests": [{"id": f"r-{i:08x}", "at": stamp(utcnow()), "agent": "x",
                                           "host": socket.gethostname(), "boot": boot_id(), "pid": holder,
                                           "process_start": process_start(holder)} for i in range(MAX_REQUESTS + 1)]}}
        cid = fixture_claim(t, checkout, pid=holder, extra=many)
        if not any("invalid pending transfer" in p for p in Registry(t).read()[2]):
            fail("transfer: a claim with more requests than MAX_REQUESTS was read as valid")
        clear(t)
        if seen_secrets - {""} and any(s in json.dumps(v) for s in seen_secrets - {""} for v in (rb, rx, addressed)):
            fail("transfer: a request or an addressed offer printed a credential")

        # ---- recovery (adopt): only once the holder has provably died; what it left is not the adopter's work
        rec = repo("recover")
        d = agent(rec, "acquire", scope="checkout")
        held = reply(d)
        cid = held["claim"]["id"]
        expect("adopt while the holder runs", adopt(rec, cid, holder_pid=me), "refused", "live")
        (rec / "docs" / "left.md").write_text("the dead session's unfinished work\n")
        kill(d[1])
        got = adopt(rec, cid, holder_pid=me, agent="codex")
        expect("adopt after the holder died", got, "recovered", "--own-preexisting")
        recorded = json.loads((rec / STATE / "claims" / f"{cid}.json").read_text())
        if recorded["history"][0]["event"] != "recovered" or "docs/left.md" not in recorded.get("preexisting", []):
            fail("recovery was not recorded, or the dead session's changes were not recorded as earlier ones")
        subprocess.run(["git", "-C", str(rec), "add", "docs/left.md"], env=env, check=True)
        expect("the adopter cannot commit the dead session's work as its own",
               activity_check(rec, claim=cid, holder_pid=me, commit=True, own=["docs/left.md"]), "busy",
               "predate this session")
        if "predate" in json.dumps(activity_check(rec, claim=cid, holder_pid=me, commit=True, own=["docs/left.md"],
                                                  own_preexisting=["docs/left.md"])):
            fail("recovery: --own-preexisting does not acknowledge the dead session's work")
        unknown_id = fixture_claim(rec, parse_scope("paths=docs/**"), pid=None, start=None)
        expect("adopting a claim whose holder is unknown", adopt(rec, unknown_id, holder_pid=me), "refused", "unknown")
        unknown_offer = fixture_claim(rec, parse_scope("paths=src/**"), pid=None, start=None)
        ureg = Registry(rec)
        offered = json.loads((rec / STATE / "claims" / f"{unknown_offer}.json").read_text())
        offered["transfer"] = {"token_sha256": ureg.new_credential(unknown_offer), "offered": stamp(utcnow()),
                               "expires": stamp(utcnow() + datetime.timedelta(minutes=30))}
        ureg.publish(offered)
        expect("adopting an unaddressed offer whose holder is unknown", adopt(rec, unknown_offer, holder_pid=me),
               "refused", "unknown")
        if ureg.credential_digest(unknown_offer) is None:
            fail("a refused recovery removed the offer's credential")
        expect("renewing a claim whose holder is unknown", renew(rec, unknown_id, holder_pid=me), "refused")
        expect("releasing a claim whose holder is unknown", release(rec, unknown_id, holder_pid=me), "refused")

        # ---- migration: claims an earlier revision wrote (version 1), whose session tokens it printed. The synthetic
        # tokens below are looked for in every output and record, and never printed by a failure.
        mig = repo("migrate")
        legacy_session, legacy_offer = secrets.token_hex(16), secrets.token_hex(16)
        mreg = Registry(mig)
        mreg.ensure()

        def legacy(pid: int, scope: dict, extra=None, where=None) -> str:
            now = utcnow()
            lid = now.strftime("%Y%m%dT%H%M%SZ") + "-" + secrets.token_hex(4)
            data = {"kind": "claim", "version": 1, "id": lid,
                    "holder": {"agent": "earlier", "session": legacy_session, "host": socket.gethostname(), "pid": pid,
                               "process_start": process_start(pid), "boot": boot_id()},
                    "scope": scope, "mode": "exclusive", "intent": "an earlier revision's claim",
                    "created": stamp(now - datetime.timedelta(hours=1)),
                    "expires": stamp(now + datetime.timedelta(minutes=30)), **(extra or {})}
            path = (where or mreg.claims) / f"{lid}.json"
            path.write_text(json.dumps(data, indent=2))
            path.chmod(0o600)
            return lid

        def leaks(*texts) -> bool:
            return any(legacy_session in str(x) or legacy_offer in str(x) for x in texts)
        offer_v1 = {"transfer": {"token_sha256": hashlib.sha256(legacy_offer.encode()).hexdigest(),
                                 "offered": stamp(utcnow()), "expires": stamp(utcnow() + datetime.timedelta(minutes=20))}}
        mine_l = legacy(me, parse_scope("paths=src/**"))
        theirs_l = legacy(holder, parse_scope("paths=docs/**"), offer_v1)
        archived_l = legacy(holder, parse_scope("paths=old/**"), where=mreg.stale)
        archived_bytes = (mreg.stale / f"{archived_l}.json").read_bytes()
        seen = [status(mig), activity_check(mig, parse_scope("paths=src/x/**"), claim=mine_l, holder_pid=me,
                                            disruptive=True), claims_gate(mig)]
        expect_idle("migration: a live earlier-revision claim is this session's by its process identity", seen[1])
        expect("migration: its legacy offer is never accepted", reply(agent(mig, "accept", id=theirs_l)), "refused",
               "earlier revision")
        expect("migration: nor replaced by another session", offer_transfer(mig, theirs_l, holder_pid=me), "refused",
               "not the recorded holder")
        for label, args in [("--session", ["renew", "--id", mine_l, "--session", legacy_session]),
                            ("--session=", ["check", f"--session={legacy_session}"]),
                            ("an abbreviation", ["renew", "--id", mine_l, "--sess", legacy_session]),
                            ("--transfer-token", ["accept", "--id", theirs_l, "--transfer-token", legacy_offer]),
                            ("an unknown option", ["release", "--id", mine_l, "--token", legacy_session])]:
            r = cli(mig, *args)
            if r.returncode != 2 or leaks(r.stdout, r.stderr):
                fail(f"migration: {label} with a legacy token was accepted, or its value was echoed")
            seen.append(r.stdout + r.stderr)
        r = migrate(mig)
        seen.append(r)
        if r.get("status") != "done" or sorted(r.get("upgraded", [])) != sorted([mine_l, theirs_l]) or \
                [o["id"] for o in r.get("offers_not_acceptable", [])] != [theirs_l]:
            fail(f"migration: {json.dumps(r)[:300] if not leaks(r) else 'output withheld: it held a legacy token'}")
        for lid in (mine_l, theirs_l):
            text = (mreg.claims / f"{lid}.json").read_text()
            if leaks(text) or json.loads(text)["version"] != 2 or "session" in text:
                fail(f"migration: claim {lid} still holds its token or is not version 2")
        if (mreg.stale / f"{archived_l}.json").read_bytes() != archived_bytes:
            fail("migration: an archived claim (history) was changed")
        expect("migration: the migrated claim stays this session's", renew(mig, mine_l, holder_pid=me), "renewed")
        expect("migration: the other session's claim still protects its scope",
               acquire(mig, parse_scope("paths=docs/**"), intent="x", holder_pid=me), "conflict", "live")
        renewed_l = legacy(me, parse_scope("paths=tools/**"))
        seen.append(renew(mig, renewed_l, holder_pid=me))
        if leaks((mreg.claims / f"{renewed_l}.json").read_text()) or seen[-1].get("status") != "renewed":
            fail("migration: renewing an earlier-revision claim did not drop its token")
        if leaks(*map(json.dumps, seen)):
            fail("migration: an output (status, check, gate, CLI, migrate, renew) printed a legacy token")
        end_agents()

        # ---- registry contents: malformed and unsafe fail closed; recognized metadata does not
        claims_dir = root / STATE / "claims"
        clear(root)
        bad_holder = {"kind": "claim", "version": 1, "id": "20260101T000000Z-0000aaae",
                      "holder": {"agent": "a", "session": "s", "host": "h", "pid": 123, "process_start": None},
                      "scope": checkout, "mode": "exclusive", "intent": "i", "created": "2026-01-01T00:00:00Z",
                      "expires": "2026-01-01T01:00:00Z"}
        for label, name, content in [("garbage", "20260101T000000Z-0000aaaa.json", "{not json"),
                                     ("duplicate keys", "20260101T000000Z-0000aaab.json",
                                      '{"kind": "claim", "kind": "claim"}'),
                                     ("wrong types", "20260101T000000Z-0000aaac.json",
                                      json.dumps({"kind": "claim", "version": 1, "id": "20260101T000000Z-0000aaac"})),
                                     ("malformed holder identity", "20260101T000000Z-0000aaae.json",
                                      json.dumps(bad_holder)),
                                     ("unexpected file", "notes.txt", "hello"),
                                     ("unexpected hidden file", ".notes", "hello")]:
            (claims_dir / name).write_text(content)
            expect(f"registry with {label}", acquire(root, checkout, intent="x", holder_pid=me), "unknown",
                   "cannot be inspected")
            expect(f"activity check with {label}", activity_check(root, holder_pid=me), "unknown", "cannot be inspected")
            (claims_dir / name).unlink()
        (claims_dir / ".DS_Store").write_bytes(b"\x00\x00\x00\x01Bud1")
        r = acquire(root, checkout, intent="x", holder_pid=me)
        expect("harmless filesystem metadata", r, "granted")
        if status(root).get("metadata") != [".DS_Store"] or not (claims_dir / ".DS_Store").exists():
            fail("metadata was not reported, or was removed")
        if "never removed" not in json.dumps(activity_check(root, holder_pid=me, claim=r["claim"]["id"])):
            fail("the check does not report registry metadata")
        release(root, r["claim"]["id"], holder_pid=me)
        (claims_dir / ".DS_Store").unlink()
        (claims_dir / ".DS_Store").symlink_to(base / "elsewhere")
        expect("a symlink named like metadata", acquire(root, checkout, intent="x", holder_pid=me), "unknown")
        (claims_dir / ".DS_Store").unlink()
        (claims_dir / "20260101T000000Z-0000aaad.json").symlink_to(base / "elsewhere.json")
        expect("symlinked claim", acquire(root, checkout, intent="x", holder_pid=me), "unknown", "not a regular file")
        (claims_dir / "20260101T000000Z-0000aaad.json").unlink()
        unsafe = repo("unsafe")
        (base / "outside-state").mkdir()
        (unsafe / STATE).symlink_to(base / "outside-state", target_is_directory=True)
        expect("symlinked registry directory", acquire(unsafe, checkout, intent="x", holder_pid=me), "unknown",
               "unsafe registry location")
        expect("check with a symlinked registry directory", activity_check(unsafe, holder_pid=me), "unknown")
        tracked = repo("tracked")
        (tracked / STATE / "claims").mkdir(parents=True)
        (tracked / STATE / ".gitignore").write_text("# ignores nothing\n")
        expect("registry git would track", acquire(tracked, checkout, intent="x", holder_pid=me), "unknown",
               "would track")
        expect("check with a registry git would track", activity_check(tracked, holder_pid=me), "unknown",
               "would track")

        # ---- overlap semantics: parents, children, aliases, case, canonical paths
        o = repo("overlap")
        (o / "lnk").symlink_to(o / "src", target_is_directory=True)
        (o / "out").symlink_to(base, target_is_directory=True)
        cases = [("paths=src/**", "paths=src/parser/**", True), ("paths=src/**", "paths=srcfoo/**", False),
                 ("paths=lnk/**", "paths=src/parser/a.py", True), ("paths=**", "paths=docs/x.md", True),
                 ("resource=build@src/build", "paths=src/**", True), ("resource=build", "resource=build", True),
                 ("resource=build", "resource=dev-server", False), ("paths=out/x/**", "paths=docs/**", True),
                 ("branch=main", "paths=src/**", False), ("branch=main", "branch=main", True),
                 ("branch=a", "branch=b", False), ("checkout", "resource=port:5173", True),
                 ("paths=SRC/**", "paths=src/parser/**", case_insensitive(o))]
        for x, y, want in cases:
            if overlap(parse_scope(x), parse_scope(y), o) != want:
                fail(f"overlap({x}, {y}) should be {want}")
        for held, wanted, want in [("checkout", "paths=src/**", True), ("checkout", "branch=main", True),
                                   ("paths=docs/**", "checkout", False), ("paths=docs/**", "paths=docs/x/**", True),
                                   ("paths=docs/x/**", "paths=docs/**", False), ("paths=src/**", "paths=lnk/p/**", True),
                                   ("paths=docs/**,src/**", "paths=src/a,docs/b", True),
                                   ("paths=docs/**", "paths=docs/a,src/b", False), ("branch=main", "branch=main", True),
                                   ("branch=main", "checkout", False), ("branch=main", "paths=src/**", False),
                                   ("resource=build", "resource=build@x", True), ("resource=build", "checkout", False),
                                   ("paths=src/**", "resource=build@src/build", True),
                                   ("paths=src/**", "resource=build", False), ("paths=out/**", "paths=out/x/**", False)]:
            if covers(parse_scope(held), parse_scope(wanted), o) != want:
                fail(f"covers({held}, {wanted}) should be {want}")
        for bad in ["paths=../x", "paths=/etc", "paths=a//b", "paths=a\\b", "paths=./a", "resource=x@../y", "branch=a..b",
                    "nothing"]:
            refused_usage(f"scope {bad!r}", lambda: parse_scope(bad))

        # ---- session boundaries on synthetic hierarchies: no process name is consulted
        ide = {100: (1, "??", "ide"), 101: (100, "pts/1", "shell"), 102: (101, "pts/1", "agent-a"),
               103: (102, "pts/1", "sh -c x"), 104: (103, "pts/1", "python tool"), 110: (100, "pts/2", "shell"),
               111: (110, "pts/2", "agent-b")}
        tmux = {200: (1, "??", "server"), 201: (200, "pts/3", "shell"), 202: (201, "pts/3", "agent-a"),
                203: (202, "pts/3", "zsh -c x"), 204: (203, "pts/3", "python tool"), 210: (200, "pts/4", "shell"),
                211: (210, "pts/4", "agent-b")}
        siblings = {300: (1, "pts/5", "shell"), 301: (300, "pts/5", "agent-a"), 302: (301, "pts/5", "bash -lc x"),
                    303: (302, "pts/5", "python tool"), 310: (300, "pts/5", "agent-b")}
        desktop = {400: (1, "??", "app"), 401: (400, "??", "launcher"), 402: (401, "??", "agent"),
                   403: (402, "??", "zsh -c x"), 404: (403, "??", "python tool"), 405: (402, "??", "helper"),
                   409: (400, "??", "terminal service"), 410: (409, "ttys004", "zsh -l")}
        hosting = {**ide, 105: (102, "pts/9", "pty child")}
        own_ptys = {500: (1, "??", "app"), 502: (500, "pts/1", "agent"), 503: (502, "pts/7", "bash -lc x"),
                    504: (503, "pts/7", "python tool"), 505: (502, "??", "helper"), 510: (500, "pts/2", "shell")}
        sibling_claim = [{"holder": {"pid": 310}}]
        for label, table, start, claims, auto, broad in [("IDE", ide, 104, (), 102, 100),
                                                         ("terminal multiplexer", tmux, 204, (), 202, 200),
                                                         ("sibling agents", siblings, 303, sibling_claim, 301, 300),
                                                         ("desktop app", desktop, 404, (), 402, 400),
                                                         ("agent hosting a terminal", hosting, 104, (), None, 102),
                                                         ("agent running commands in their own pty", own_ptys, 504, (),
                                                          502, 500)]:
            if resolve_holder(None, table, claims, start=start)[0] != auto:
                fail(f"{label}: automatic holder should be {auto}, got {resolve_holder(None, table, claims, start=start)[0]}")
            refused_usage(f"{label}: broad override {broad}",
                          lambda: resolve_holder(broad, table, claims, start=start))
        # Work on synthetic tables (before, after the open-file scan), in macOS and Linux `ps` formats (12/9, 12/17).
        session_mac = {10: (1, "??", "agent", "Ss"), 11: (10, "??", "server", "S"), 12: (10, "??", "server", "S")}
        session_linux = {10: (1, "?", "agent", "Sl"), 11: (10, "?", "server", "S"), 12: (10, "?", "server", "Ssl")}
        shell = {20: (1, "ttys001", "-zsh", "Ss+")}
        for label, before, after, pid, want in [
                ("a quiet session tree (macOS)", session_mac, session_mac, 10, None),
                ("a quiet session tree (Linux)", session_linux, session_linux, 10, None),
                ("an idle shell", shell, shell, 20, None),
                ("a running child", session_mac, {**session_mac, 11: (10, "??", "server", "R")}, 10, "running"),
                ("a child in uninterruptible wait", session_linux, {**session_linux, 12: (10, "?", "server", "D")}, 10,
                 "running"),
                ("a child started during the scan", shell, {**shell, 21: (20, "ttys001", "make", "S+")}, 20,
                 "started or ended others"),
                ("a child that ended during the scan", session_mac, {10: session_mac[10], 11: session_mac[11]}, 10,
                 "started or ended others"),
                ("another process at the same PID (reuse)", shell, {20: (1, "?", "w", "S")}, 20, "changed"),
                ("a process that ended during the check", shell, {}, 20, "ended")]:
            got = work(pid, before, after)
            if (got is None) != (want is None) or (want and want not in got):
                fail(f"12/9, 12/17: work for {label}: expected {want or 'quiet'}, got {got or 'quiet'}")
        for label, rows, modes, want in [
                ("a working directory", [("c", "cwd", "/r")], {}, None),
                ("program text and a mapped file", [("c", "txt", "/r/b"), ("c", "mem", "/r/l")], {}, None),
                ("a file open for reading", [("c", "3", "/r/f")], {(5, "3", "/r/f"): "r"}, None),
                ("a file open for writing", [("c", "3", "/r/f")], {(5, "3", "/r/f"): "w"}, "open for writing"),
                ("a file open for reading and writing", [("c", "4", "/r/f")], {(5, "4", "/r/f"): "u"},
                 "open for writing"),
                ("an access mode lsof did not give", [("c", "3", "/r/f")], {(5, "3", "/r/f"): ""}, "cannot be read"),
                ("an open file lsof could not read again", [("c", "3", "/r/f")], {}, "cannot be read")]:
            got = write_reason(5, rows, modes)
            if (got is None) != (want is None) or (want and want not in got):
                fail(f"12/16, 12/18: write_reason for {label}: expected {want or 'no write'}, got {got or 'no write'}")
        fake_modes = base / "fake-lsof-modes"
        fake_modes.write_text("#!/bin/sh\nprintf 'p7\\nfcwd\\na \\nn/r\\nf3\\naw\\nn/r/out.o\\nf4\\nar\\nn/r/in.c\\n'\n")
        fake_modes.chmod(0o755)
        if open_modes([7], str(fake_modes)) != {(7, "cwd", "/r"): "", (7, "3", "/r/out.o"): "w",
                                                (7, "4", "/r/in.c"): "r"}:
            fail(f"open_modes does not read lsof's access modes: {open_modes([7], str(fake_modes))}")
        if open_modes([7], "lsof-not-installed") != {}:
            fail("open_modes without lsof is not empty (every open file then counts as writing)")
        if resolve_holder(101, ide, start=104)[0] != 101:
            fail("IDE: the agent's own terminal shell, hosting only this session, should be a valid override")
        refused_usage("override with a process that is not an ancestor", lambda: resolve_holder(111, ide, start=104))
        refused_usage("real override with a process that is not an ancestor",
                      lambda: acquire(root, checkout, intent="x", holder_pid=holder))
        table = process_table()
        chosen = resolve_holder(None, table)[0]
        if chosen is not None and chosen not in ancestry(me, table):
            fail("the default holder is not an ancestor")
        for line, want in [("zsh -c source x", True), ("/bin/bash -lc make", True), ("sh -c true", True),
                           ("/usr/bin/env python3 x", True), ("zsh -l", False), ("claude --verbose", False),
                           ("bash", False)]:
            if bool(WRAPPER.match(line)) != want:
                fail(f"wrapper detection for {line!r} should be {want}")
        # A real shared ancestor: this process starts two agents that each hold a claim.
        sh = repo("shared-ancestor")
        first, second = (agent(sh, "acquire", child=True, scope=f"paths={p}/**") for p in ("src", "docs"))
        if reply(first)["status"] != "granted" or reply(second)["status"] != "granted":
            fail("shared ancestor: the two child agents did not get their claims")
        refused_usage("a real shared ancestor as an explicit holder",
                      lambda: acquire(sh, parse_scope("paths=x/**"), intent="x", holder_pid=me))
        refused_usage("a real shared ancestor as an explicit holder of a check",
                      lambda: activity_check(sh, holder_pid=me))
        sh_claims = Registry(sh).read()[0]
        if resolve_holder(None, process_table(), sh_claims, start=first[1])[0] is not None:
            fail("shared ancestor: automatic resolution from a child agent chose the shared parent")
        end_agents()

        # ---- activity checks
        idle = repo("idle")
        r = activity_check(idle, holder_pid=me)
        expect_idle("ordinary isolated checkout", r)
        if (idle / STATE).exists():
            fail("the read-only activity check created a registry")
        ro = repo("read-only")
        (ro / "draft.txt").write_text("work in progress")
        os.utime(ro / "src" / "parser" / "a.py", (time.time() - 3600, time.time() - 3600))   # stale index entry
        before = tree_digest(ro)
        activity_check(ro, holder_pid=me)
        activity_check(ro, holder_pid=me, disruptive=True)
        if tree_digest(ro) != before:
            fail("a read-only check changed the fixture tree (index or files)")
        if (ro / STATE).exists():
            fail("the read-only activity check created a registry")
        expect_idle("dirty tree, ordinary check", activity_check(ro, holder_pid=me), "uncommitted")
        expect("disruptive check without a claim", activity_check(idle, holder_pid=me, disruptive=True), "busy",
               "need this session's exclusive claim")
        shared = acquire(idle, checkout, mode="shared", intent="read", holder_pid=me)
        expect("disruptive check with only a shared claim", activity_check(idle, claim=shared["claim"]["id"],
                                                                           holder_pid=me, disruptive=True), "busy",
               "shared claims never authorize writes")
        release(idle, shared["claim"]["id"], holder_pid=me)
        narrow = acquire(idle, parse_scope("paths=docs/**"), intent="docs", holder_pid=me)
        expect("a narrow claim does not cover a checkout-wide disruptive check",
               activity_check(idle, claim=narrow["claim"]["id"], holder_pid=me, disruptive=True), "busy",
               "no live exclusive claim covering the scope")
        expect_idle("a narrow claim covers a disruptive check inside it",
                    activity_check(idle, parse_scope("paths=docs/x/**"), claim=narrow["claim"]["id"], holder_pid=me,
                                   disruptive=True))
        release(idle, narrow["claim"]["id"], holder_pid=me)
        mine = acquire(idle, checkout, intent="switch branches", holder_pid=me)
        session = mine["claim"]["id"]         # the claim ID: public, and enough to name it

        def unclaimed(**kwargs) -> dict:
            """The same check by a session that holds no claim: this session's claim is set aside meanwhile, since its
            process identity alone would make the claim its own."""
            held, aside = idle / STATE / "claims" / f"{session}.json", base / "claim-set-aside.json"
            held.rename(aside)
            try:
                return activity_check(idle, holder_pid=me, **kwargs)
            finally:
                aside.rename(held)
        expect_idle("disruptive check with this session's exclusive claim",
                    activity_check(idle, claim=session, holder_pid=me, disruptive=True))
        git_dir = idle / ".git"
        for name in GIT_IN_PROGRESS:
            marker = git_dir / name
            marker.mkdir() if name.startswith("rebase") else marker.write_text("x")
            expect(f"git {name}", activity_check(idle, claim=session, holder_pid=me), "busy", name)
            marker.rmdir() if name.startswith("rebase") else marker.unlink()
        (idle / "new.txt").write_text("work in progress")
        expect("dirty tree, disruptive check", activity_check(idle, claim=session, holder_pid=me, disruptive=True),
               "busy", "preserve or attribute")
        (idle / "new.txt").unlink()
        served = idle / "src" / "parser" / "a.py"
        own = subprocess.Popen(["tail", "-f", str(served)], cwd=base, stdout=subprocess.DEVNULL)
        children.append(own)
        time.sleep(0.5)
        expect_idle("own session's process holding a file", activity_check(idle, claim=session, holder_pid=me))
        own.kill()
        own.wait()
        server = orphan(f"tail -f '{served}'", base)
        time.sleep(0.4)
        # 12/15 (revised 2026-12-04, busy until then): another agent's dev server reading a file is no conflict.
        expect_idle("12/15: another agent's dev server reading a file, working directory elsewhere",
                    activity_check(idle, claim=session, holder_pid=me), f"present (no conflict): process {server} ")
        expect_idle("12/15: read-only work does not block a reversible operation",
                    activity_check(idle, claim=session, holder_pid=me, disruptive=True),
                    f"present (no conflict): process {server} ")
        kill(server)
        # A harmless detached process (12/11, revised 2026-12-04): present, no conflict, except for a destructive check.
        worker = orphan("sleep 300", idle)
        time.sleep(0.3)
        r = activity_check(idle, claim=session, holder_pid=me, disruptive=True)
        expect_idle("12/11: a harmless detached process does not block a reversible operation", r,
                    f"present (no conflict): process {worker} ")
        line = next((e for e in r["evidence"] if e.startswith(f"present (no conflict): process {worker} ")), "")
        if line and "no terminal, 0 child processes, all quiet" not in line:
            fail(f"12/11: a detached process is not described as such: {line}")
        # 12/17: brief work settles. A tree seen working at first is resampled, and a plain disruptive check passes
        # once it is quiet (simulated: the first look at each process reports work).
        looks: dict[int, int] = {}
        real_work = module.work

        def brief(pid, before, after):
            looks[pid] = looks.get(pid, 0) + 1
            return "process 1 was running during the check (simulated)" if looks[pid] == 1 else real_work(pid, before,
                                                                                                         after)
        module.work = brief
        try:
            expect_idle("12/17: brief work that settles does not block a plain disruptive check",
                        activity_check(idle, claim=session, holder_pid=me, disruptive=True),
                        f"present (no conflict): process {worker} ")
        finally:
            module.work = real_work
        # 12/16, 12/17: a write seen while re-sampling conflicts (simulated: the tree keeps working, and the re-sample
        # finds a file in the scope open for writing).
        real_modes = module.open_modes
        late = str(idle / "docs" / "late.o")
        module.work = lambda pid, before, after: ("process 1 was running during the check (simulated)" if pid == worker
                                                  else real_work(pid, before, after))
        module.open_modes = lambda pids, lsof="lsof": {**real_modes(pids, lsof),
                                                       **({(worker, "9", late): "w"} if worker in pids else {})}
        try:
            expect("12/16, 12/17: a write seen while re-sampling conflicts",
                   activity_check(idle, claim=session, holder_pid=me), "busy", "late.o open for writing")
        finally:
            module.work, module.open_modes = real_work, real_modes
        # A process gone between the scan and its classification has ended: no conflict, not unidentified (simulated).
        real_start, real_loader = module.process_start, module.load_path_in_use

        def gone_loader():
            pin = real_loader()
            real_alive = pin.alive
            pin.alive = lambda pid: False if pid == worker else real_alive(pid)
            return pin
        module.process_start = lambda pid: None if pid == worker else real_start(pid)
        module.load_path_in_use = gone_loader
        try:
            expect_idle("a process that ended during the check is no conflict",
                        activity_check(idle, claim=session, holder_pid=me), f"ended (no conflict): process {worker} ")
        finally:
            module.process_start, module.load_path_in_use = real_start, real_loader
        expect("12/13: a present process blocks a destructive operation",
               activity_check(idle, claim=session, holder_pid=me, destructive=True), "busy",
               "needs the scope free of every process")
        (git_dir / "index.lock").write_text("x")
        expect("a present process never hides a git operation in progress",
               activity_check(idle, claim=session, holder_pid=me, disruptive=True), "busy", "index.lock")
        (git_dir / "index.lock").unlink()
        (idle / "new.txt").write_text("x")
        expect("a present process never hides uncommitted work",
               activity_check(idle, claim=session, holder_pid=me, disruptive=True), "busy", "preserve or attribute")
        (idle / "new.txt").unlink()
        other = fixture_claim(idle, parse_scope("paths=docs/**"), pid=holder)
        expect("a present process never hides another agent's claim",
               activity_check(idle, claim=session, holder_pid=me, disruptive=True), "busy", f"claim {other}")
        (idle / STATE / "claims" / f"{other}.json").unlink()
        expect("a present process never hides partial visibility",
               activity_check(idle, claim=session, holder_pid=me, disruptive=True, lsof=str(fake_lsof())),
               "unknown", "partial")
        saved_loader = module.load_path_in_use

        def partial_with_matches():
            pin = saved_loader()
            real = pin.classify

            def classify(target, *a, **k):
                v, vis, m = real(target, *a, **k)
                return v, "partial (simulated, with the accepted process matched)", m
            pin.classify = classify
            return pin
        module.load_path_in_use = partial_with_matches
        try:
            expect("a present process never hides partial visibility, even when it is matched",
                   activity_check(idle, claim=session, holder_pid=me, disruptive=True),
                   "unknown", "partial (simulated, with the accepted process matched)")
        finally:
            module.load_path_in_use = saved_loader
        expect("a present process never stands in for this session's claim",
               unclaimed(disruptive=True), "busy", "exclusive claim")
        kill(worker)
        # 12/11: a detached worker that writes in the scope conflicts.
        scribe = orphan("(exec 3>docs/worker.log; exec sleep 300)", idle)
        time.sleep(0.3)
        expect("12/11, 12/16: a detached worker writing in the scope", activity_check(idle, holder_pid=me), "busy",
               f"writing: process {scribe} ")
        kill(scribe)
        (idle / "docs" / "worker.log").unlink()
        busy_shell = orphan("sh -c 'sleep 300; true'", idle)
        time.sleep(0.3)
        nested = descendants(busy_shell, process_table())
        for pid in nested:
            orphans[pid] = process_start(pid)
        expect_idle("a quiet process with a child is present", activity_check(idle, claim=session, holder_pid=me),
                    f"present (no conflict): process {busy_shell} ")
        for pid in [busy_shell, *nested]:
            kill(pid)
        # More than ten matching processes: the verdict uses all of them; the display says what it omits.
        tails = []
        for i in range(12):
            f = idle / "docs" / f"f{i}.txt"
            f.write_text("x")
            tails.append(orphan(f"tail -f '{f}'", base))
        time.sleep(0.5)
        r = activity_check(idle, claim=session, holder_pid=me)
        expect_idle("twelve matching processes", r, "12 matching processes (0 writing, 0 working, 12 present")
        expect_idle("the omitted count is reported", r, "2 more not shown")
        full = activity_check(idle, claim=session, holder_pid=me, show_all=True)
        if sum(1 for e in full["evidence"] if e.startswith("present (no conflict): process")) != 12:
            fail(f"--all did not list every matching process: {full['evidence']}")
        for pid in tails:
            kill(pid)
        for f in (idle / "docs").glob("f*.txt"):
            f.unlink()
        # Idle terminals (RFC 0001, document 12; "12/N" is its regression register). The negative control registered
        # before the change (an idle terminal reported passive and busy) is replaced by 12/1.
        tty_shell, typed = terminal(idle)
        expect_idle("12/1, 12/12: an idle terminal in the checkout does not block a reversible operation",
                    activity_check(idle, claim=session, holder_pid=me, disruptive=True),
                    f"present (no conflict): process {tty_shell} ")
        expect_idle("12/1: an idle terminal, ordinary check", activity_check(idle, claim=session, holder_pid=me),
                    "at the prompt of terminal")
        second, _ = terminal(idle / "src")
        expect_idle("12/2: two idle terminals in one checkout",
                    activity_check(idle, claim=session, holder_pid=me, disruptive=True), "2 present")
        # The owner's scenario (12/14, 2026-12-04): open agent sessions, trees outside any terminal whose children persist
        # and stay quiet, with no claim, beside the idle terminals. The negative control registered before the change
        # (such a session reported active and busy) is replaced by these cases.
        sessions = [orphan("sh -c 'sleep 300 & sleep 300 & exec sleep 300'", idle) for _ in range(2)]
        time.sleep(0.3)
        quiet_children = [d for pid in sessions for d in descendants(pid, process_table())]
        for pid in quiet_children:
            orphans[pid] = process_start(pid)
        r = activity_check(idle, claim=session, holder_pid=me, disruptive=True)
        expect_idle("12/14: open agent sessions and idle terminals do not block a reversible operation", r,
                    f"present (no conflict): process {sessions[0]} ")
        if not partial_env and "8 present" not in json.dumps(r):
            fail(f"12/14, 12/15: two session trees and two terminals are not eight present processes: {r['evidence']}")
        expect_idle("12/14: open agent sessions, ordinary check", activity_check(idle, claim=session, holder_pid=me),
                    "2 child processes, all quiet")
        expect("12/14: open agent sessions block a destructive operation",
               activity_check(idle, claim=session, holder_pid=me, destructive=True), "busy",
               "needs the scope free of every process")
        other = fixture_claim(idle, parse_scope("paths=docs/**"), pid=sessions[1])
        expect("12/19: an idle session's overlapping claim conflicts",
               activity_check(idle, claim=session, holder_pid=me, disruptive=True), "busy", f"claim {other}")
        (idle / STATE / "claims" / f"{other}.json").unlink()
        # 12/16: a session whose child holds a file in the scope open for writing.
        scribe = orphan("sh -c 'sleep 300 & (exec 3>docs/session.log; exec sleep 300) & exec sleep 300'", idle)
        time.sleep(0.3)
        scribe_children = descendants(scribe, process_table())
        for pid in scribe_children:
            orphans[pid] = process_start(pid)
        expect("12/16: a session writing in the scope conflicts, even with an ordinary check",
               activity_check(idle, claim=session, holder_pid=me), "busy", "open for writing")
        for pid in [*scribe_children, scribe]:
            kill(pid)
        (idle / "docs" / "session.log").unlink()
        # 12/17: a process that keeps working, writing nothing: busy only for a plain disruptive check. A busy loop is
        # running (state R) in every snapshot. A loop starting a 50 ms sleep was missed on Linux CI when the scan fell
        # between two starts; starting and ending processes are covered on the synthetic tables above.
        spinner = orphan("nice -n 19 sh -c 'while :; do :; done'", idle)
        time.sleep(0.3)
        expect("12/17: work with no write seen blocks a plain disruptive check, as a retry",
               activity_check(idle, claim=session, holder_pid=me, disruptive=True), "busy",
               "not a question for the owner")
        expect_idle("12/17: work with no write seen, ordinary check",
                    activity_check(idle, claim=session, holder_pid=me), f"working (no conflict for this operation): "
                    f"process {spinner} ")
        expect("12/17: work with no write seen blocks a destructive check",
               activity_check(idle, claim=session, holder_pid=me, destructive=True), "busy",
               "needs the scope free of every process")
        (idle / "docs" / "spin.md").write_text("mine\n")
        subprocess.run(["git", "-C", str(idle), "add", "docs/spin.md"], env=env, check=True)
        expect_idle("12/17, 12/20: work with no write seen does not block a commit of declared paths",
                    activity_check(idle, claim=session, holder_pid=me, commit=True, own=["docs/spin.md"]),
                    f"working (no conflict for this operation): process {spinner} ")
        expect("12/20: work with no write seen still blocks a branch switch carrying declared paths",
               activity_check(idle, claim=session, holder_pid=me, disruptive=True, own=["docs/spin.md"]), "busy",
               f"working: process {spinner} ")
        subprocess.run(["git", "-C", str(idle), "rm", "-q", "--cached", "docs/spin.md"], env=env, check=True)
        (idle / "docs" / "spin.md").unlink()
        kill(spinner)
        for pid in [*quiet_children, *sessions]:
            kill(pid)
        # A commit of this session's own work (12/12): uncommitted paths it declares do not block; others do.
        (idle / "src" / "parser" / "a.py").write_text("x = 2\n")
        (idle / "docs" / "notes").mkdir()
        (idle / "docs" / "notes" / "n.md").write_text("n\n")
        expect("uncommitted work blocks a commit that declares none of it",
               activity_check(idle, claim=session, holder_pid=me, disruptive=True), "busy", "declare this session's")
        expect_idle("12/12: a branch switch carrying this session's own declared paths, beside idle terminals",
                    activity_check(idle, claim=session, holder_pid=me, disruptive=True,
                                   own=["src/parser/a.py", "docs/notes/"]), "each declared as this session's own")
        subprocess.run(["git", "-C", str(idle), "add", "src/parser/a.py", "docs/notes"], env=env, check=True)
        expect_idle("12/12, 12/22: a commit of this session's own declared paths, staged, beside idle terminals",
                    activity_check(idle, claim=session, holder_pid=me, commit=True,
                                   own=["src/parser/a.py", "docs/notes/"]), "staged: 2 paths, all declared")
        expect("a path this session did not declare still blocks",
               activity_check(idle, claim=session, holder_pid=me, commit=True, own=["src/parser/a.py"]),
               "busy", "not declared as this session's own, such as docs/notes/n.md")
        expect("12/22: staged content outside the declared paths blocks a commit",
               activity_check(idle, claim=session, holder_pid=me, commit=True, own=["src/parser/a.py"]),
               "busy", "staged paths lie outside the declared paths, such as docs/notes/n.md")
        subprocess.run(["git", "-C", str(idle), "reset", "-q"], env=env, check=True)
        expect("12/22: a commit check with nothing staged",
               activity_check(idle, claim=session, holder_pid=me, commit=True,
                              own=["src/parser/a.py", "docs/notes/"]), "busy", "nothing is staged")
        expect("declared paths never stand in for this session's claim",
               unclaimed(disruptive=True, own=["src/parser/a.py", "docs/notes"]), "busy",
               "exclusive claim")
        subprocess.run(["git", "-C", str(idle), "mv", "src/parser/a.py", "src/parser/b.py"], env=env, check=True)
        expect("a rename declares both of its paths", activity_check(idle, claim=session, holder_pid=me,
                                                                     commit=True, own=["src/parser/b.py",
                                                                                       "docs/notes"]),
               "busy", "such as src/parser/a.py")
        subprocess.run(["git", "-C", str(idle), "mv", "src/parser/b.py", "src/parser/a.py"], env=env, check=True)
        subprocess.run(["git", "-C", str(idle), "reset", "-q"], env=env, check=True)
        for label, kwargs in [("12/13: declared paths with a destructive check", {"destructive": True}),
                              ("declared paths with a check both disruptive and destructive",
                               {"disruptive": True, "destructive": True}),
                              ("declared paths with an ordinary check", {}),
                              ("12/20: a commit check that is also disruptive", {"commit": True, "disruptive": True}),
                              ("12/20: a commit check that is also destructive", {"commit": True, "destructive": True}),
                              ("a declared path outside the checkout", {"disruptive": True}),
                              ("the whole checkout declared as one's own", {"disruptive": True})]:
            bad = {"a declared path outside the checkout": ["../x"],
                   "the whole checkout declared as one's own": ["."]}.get(label, ["src/parser/a.py"])
            refused_usage(label, lambda: activity_check(idle, claim=session, holder_pid=me, own=bad, **kwargs))
        refused_usage("12/20: a commit check declaring nothing",
                      lambda: activity_check(idle, claim=session, holder_pid=me, commit=True))
        refused_usage("12/21: --own-preexisting with an ordinary check",
                      lambda: activity_check(idle, claim=session, holder_pid=me, own_preexisting=["docs"]))
        subprocess.run(["git", "-C", str(idle), "checkout", "-q", "--", "src/parser/a.py"], env=env, check=True)
        shutil.rmtree(idle / "docs" / "notes")
        # 12/21: changes present when the claim is taken are recorded, kept through renewal, never silently declared as
        # this session's, and preserved by a commit of other paths.
        pre = repo("preexisting")
        (pre / "docs" / "earlier.md").write_text("someone else's work\n")
        (pre / "src" / "parser" / "a.py").write_text("x = 3\n")
        got = acquire(pre, checkout, intent="pre-existing changes", holder_pid=me)
        psession = pid_ = got.get("claim", {}).get("id")
        if got.get("claim", {}).get("preexisting") != ["docs/earlier.md", "src/parser/a.py"]:
            fail(f"12/21: acquire did not record the changes present: {json.dumps(got)[:300]}")
        renew(pre, pid_, holder_pid=me)
        claim_file = pre / STATE / "claims" / f"{pid_}.json"
        if json.loads(claim_file.read_text()).get("preexisting") != ["docs/earlier.md", "src/parser/a.py"]:
            fail("12/21: renewal lost the record of pre-existing changes")
        (pre / "docs" / "mine.md").write_text("this session's\n")
        subprocess.run(["git", "-C", str(pre), "add", "docs/mine.md"], env=env, check=True)
        expect_idle("12/21: a commit of this session's paths preserves the changes that predate its claim",
                    activity_check(pre, claim=psession, holder_pid=me, commit=True, own=["docs/mine.md"]),
                    "preserved: 2 paths changed before this session's claim was taken")
        expect("12/21: a declared path with changes that predate the claim is refused",
               activity_check(pre, claim=psession, holder_pid=me, commit=True,
                              own=["docs/mine.md", "src/parser/a.py"]), "busy", "predate this session")
        expect("12/21: a declared directory covering changes that predate the claim is refused",
               activity_check(pre, claim=psession, holder_pid=me, commit=True, own=["docs"]), "busy",
               "such as docs/earlier.md")
        expect("12/21: a branch switch never carries changes that predate the claim as this session's",
               activity_check(pre, claim=psession, holder_pid=me, disruptive=True,
                              own=["docs/mine.md", "src/parser/a.py"]), "busy", "predate this session")
        expect("12/20, 12/21: changes that predate the claim still block a branch switch",
               activity_check(pre, claim=psession, holder_pid=me, disruptive=True, own=["docs/mine.md"]), "busy",
               "not declared as this session's own")
        subprocess.run(["git", "-C", str(pre), "add", "src/parser/a.py"], env=env, check=True)
        expect_idle("12/21: --own-preexisting acknowledges earlier changes the assignment covers",
                    activity_check(pre, claim=psession, holder_pid=me, commit=True, own=["docs/mine.md"],
                                   own_preexisting=["src/parser/a.py"]), "declared with --own-preexisting")
        expect("12/22: staged earlier changes, undeclared, block a commit",
               activity_check(pre, claim=psession, holder_pid=me, commit=True, own=["docs/mine.md"]), "busy",
               "staged paths lie outside the declared paths, such as src/parser/a.py")
        subprocess.run(["git", "-C", str(pre), "reset", "-q", "src/parser/a.py"], env=env, check=True)
        (pre / "docs" / "late.md").write_text("appeared during the claim\n")
        expect("12/21: a change that appeared during the claim, undeclared, still blocks a commit",
               activity_check(pre, claim=psession, holder_pid=me, commit=True, own=["docs/mine.md"]), "busy",
               "such as docs/late.md")
        (pre / "docs" / "late.md").unlink()
        record = json.loads(claim_file.read_text())
        record.pop("preexisting")
        claim_file.write_text(json.dumps(record))
        expect("12/21: a claim with no record of earlier changes never takes declared paths",
               activity_check(pre, claim=psession, holder_pid=me, commit=True, own=["docs/mine.md"]), "busy",
               "holds no record of the changes present")
        record["preexisting"] = ["../escape"]
        claim_file.write_text(json.dumps(record))
        expect("an invalid record of pre-existing changes makes the registry uninspectable", status(pre), "unknown",
               "invalid record of pre-existing changes")
        claim_file.unlink()
        expect("12/13: an idle terminal blocks a destructive operation",
               activity_check(idle, claim=session, holder_pid=me, destructive=True), "busy",
               "needs the scope free of every process")
        expect("an idle terminal never stands in for this session's claim",
               unclaimed(disruptive=True), "busy", "exclusive claim")
        other = fixture_claim(idle, parse_scope("paths=docs/**"), pid=holder)
        expect("12/5: an idle terminal never hides another agent's claim",
               activity_check(idle, claim=session, holder_pid=me, disruptive=True), "busy", f"claim {other}")
        (idle / STATE / "claims" / f"{other}.json").unlink()
        (git_dir / "index.lock").write_text("x")
        expect("an idle terminal never hides a git operation in progress",
               activity_check(idle, claim=session, holder_pid=me, disruptive=True), "busy", "index.lock")
        (git_dir / "index.lock").unlink()
        (idle / "new.txt").write_text("x")
        expect("an idle terminal never hides uncommitted work",
               activity_check(idle, claim=session, holder_pid=me, disruptive=True), "busy", "preserve or attribute")
        (idle / "new.txt").unlink()
        expect("12/10: an idle terminal never hides partial visibility",
               activity_check(idle, claim=session, holder_pid=me, disruptive=True, lsof=str(fake_lsof())),
               "unknown", "partial")
        real_start = module.process_start
        module.process_start = lambda pid: None if pid == tty_shell else real_start(pid)
        try:
            expect("12/9: a terminal whose start time cannot be read is not classified idle",
                   activity_check(idle, claim=session, holder_pid=me, disruptive=True), "busy",
                   f"unidentified: process {tty_shell} ")
        finally:
            module.process_start = real_start
        typed.touch()                     # a person types `sleep 300 >typed.out` at the first terminal's prompt
        for _ in range(250):
            if descendants(tty_shell, process_table()):
                break
            time.sleep(0.02)
        typed_children = descendants(tty_shell, process_table())
        for pid in typed_children:
            orphans[pid] = process_start(pid)
        time.sleep(0.3)
        r = activity_check(idle, claim=session, holder_pid=me)
        expect("12/3, 12/8: a terminal running a command that writes in the scope conflicts", r, "busy",
               "typed.out open for writing")
        if not any(e.startswith(f"writing: process {pid} ") for pid in typed_children for e in r["evidence"]):
            fail(f"12/3: the typed command is not the writer: {r['evidence']}")
        for pid in [*typed_children, tty_shell, second]:
            kill(pid)
        (idle / "typed.out").unlink()
        # A build writing into a shared build directory, beside an idle terminal that works in it (12/4).
        b = repo("build")
        (b / ".git" / "info" / "exclude").write_text("build/\n")
        (b / "build").mkdir()
        rebuild = acquire(b, parse_scope("resource=build@build"), intent="rebuild", holder_pid=me)
        in_build, _ = terminal(b / "build")
        expect_idle("an idle terminal in a build directory does not block a rebuild",
                    activity_check(b, parse_scope("resource=build@build"), claim=rebuild["claim"]["id"], holder_pid=me,
                                   disruptive=True), "at the prompt of terminal")
        writer = orphan("(exec 3>build/out.o; exec sleep 300)", b)
        time.sleep(0.3)
        expect("12/4: a build writing into the build directory conflicts with a rebuild",
               activity_check(b, parse_scope("resource=build@build"), claim=rebuild["claim"]["id"], holder_pid=me,
                              disruptive=True), "busy", f"writing: process {writer} ")
        for pid in (writer, in_build):
            kill(pid)
        release(idle, mine["claim"]["id"], holder_pid=me)
        # Claims from another agent, partial visibility, missing capabilities.
        fixture_claim(idle, checkout, pid=holder)
        expect("another agent's live claim", activity_check(idle, holder_pid=me), "busy", "live")
        clear(idle)
        expect("partial process visibility", activity_check(idle, holder_pid=me, lsof=str(fake_lsof())), "unknown",
               "partial")
        expect("process inspection unavailable", activity_check(idle, holder_pid=me, lsof="lsof-not-installed"),
               "unknown", "failed")
        saved_pin = module.load_path_in_use

        def one_target_partial():
            pin = saved_pin()
            real = pin.classify

            def classify(target, *a, **k):
                v, vis, m = real(target, *a, **k)
                return (pin.UNKNOWN, "partial (simulated for one target)", m) if target.endswith("docs") else (v, vis, m)
            pin.classify = classify
            return pin
        module.load_path_in_use = one_target_partial
        try:
            r = activity_check(idle, parse_scope("paths=src/**,docs/**"), holder_pid=me)
            expect("two targets, one with partial visibility", r, "unknown",
                   "process visibility: partial (simulated for one target) (for docs)")
            if not r["visibility"].startswith("partial"):
                fail(f"the reported visibility is not the worst of the targets: {r['visibility']}")
        finally:
            module.load_path_in_use = saved_pin
        saved_resolve = module.resolve_holder
        module.resolve_holder = lambda *a, **k: (None, ("missing-process-evidence", "simulated"))
        try:
            expect("acquire without an established holder", acquire(idle, checkout, intent="x"), "unknown",
                   "cannot be established")
            expect("disruptive check without an established holder", activity_check(idle, disruptive=True), "busy",
                   "exclusive claim")
        finally:
            module.resolve_holder = saved_resolve
        # ---- recorded defects: oversized claims, fail-open chaining, missing mutation gates, short-lived holders

        def git_in(root: Path, *args) -> subprocess.CompletedProcess:
            return subprocess.run(["git", "-C", str(root), *args], env=env, capture_output=True, text=True, timeout=60)

        # 1. a large changed-file inventory stays a readable, renewable and releasable claim
        big = repo("oversized")
        for d in range(30):
            (big / "gen" / f"d{d:02d}").mkdir(parents=True)
            for f in range(40):
                (big / "gen" / f"d{d:02d}" / f"a-rather-long-generated-file-name-{f:03d}.dat").write_text("x")
        (big / "docs" / "earlier.md").write_text("earlier\n")
        got = acquire(big, checkout, intent="large inventory", holder_pid=me)
        expect("defect 1: acquire with 1201 uncommitted paths", got, "granted")
        bsession = bid = got.get("claim", {}).get("id", "")
        bfile = big / STATE / "claims" / f"{bid}.json"
        record = got.get("claim", {}).get("preexisting", [])
        if not bfile.exists() or bfile.stat().st_size > MAX_CLAIM_BYTES or len(record) > PREEXISTING_LIMIT:
            fail(f"defect 1: the claim is not bounded ({len(record)} recorded paths)")
        if "docs/earlier.md" not in record or not within("gen/d07/a-rather-long-generated-file-name-003.dat", record):
            fail(f"defect 1: the bounded record no longer covers what was present: {record[:5]}")
        expect("defect 1: the registry stays inspectable", status(big), "ok")
        expect("defect 1: the holder renews it", renew(big, bid, holder_pid=me), "renewed")
        r = activity_check(big, claim=bsession, holder_pid=me, disruptive=True, own=["gen/d07"])
        expect("defect 1: a path under a collapsed directory is still an earlier change", r, "busy", "predate this session")
        legacy = json.loads(bfile.read_text())            # what an earlier revision wrote: every path, far over the limit
        legacy["preexisting"] = sorted(f"gen/d{d:02d}/a-rather-long-generated-file-name-{f:03d}.dat"
                                       for d in range(30) for f in range(100))
        bfile.write_text(json.dumps(legacy, indent=2) + "\n")
        if bfile.stat().st_size <= MAX_CLAIM_BYTES:
            fail("defect 1: the fixture of an earlier revision's claim is not oversized")
        expect("defect 1: an earlier revision's oversized claim is readable", status(big), "ok")
        expect("defect 1: and renewable, which bounds it", renew(big, bid, holder_pid=me), "renewed")
        if bfile.stat().st_size > MAX_CLAIM_BYTES:
            fail("defect 1: renewal did not bound the earlier revision's claim")
        expect("defect 1: and releasable", release(big, bid, holder_pid=me), "released")
        if compact_paths(["a/b/c", "a/b/d", "e"], 2) != ["a/b", "e"] or compact_paths(["a", "b", "c"], 2) != ["."] \
                or compact_paths(["a/x", "a"], 5) != ["a"] or not within("anything/at/all", ["."]):
            fail("defect 1: compact_paths does not cover its input within the limit")
        saved_limit = module.MAX_CLAIM_BYTES
        module.MAX_CLAIM_BYTES = 64
        try:
            expect("defect 1: nothing larger than the limit is written", acquire(big, checkout, intent="x", holder_pid=me),
                   "unknown", "not written")
        finally:
            module.MAX_CLAIM_BYTES = saved_limit
        if list((big / STATE / "claims").glob("*.json")):
            fail("defect 1: a refused oversized claim was written")

        # 2. a busy, unknown or malformed check never lets the guarded command run, piped or not
        gd = repo("guard")
        sentinel = gd / "ran"
        touch = [sys.executable, "-c", "import sys; open(sys.argv[1], 'w').close(); print('ran'); sys.exit(7)", str(sentinel)]
        def blind(r) -> bool:
            """This real check could not see every process (a hosted runner, a process that ended meanwhile): then it
            must have answered unknown, and that is all that can be asserted about it."""
            return r.returncode == 2 and "visibility: partial" in r.stdout + r.stderr

        r = cli(gd, "guard", "--", *touch)
        if blind(r):
            if sentinel.exists():
                fail("defect 2: a guard that could not see every process ran its command")
            print("NOTE: the idle guard was not exercised: this machine's process list is only partly visible")
        elif r.returncode != 7 or not sentinel.exists() or r.stdout != "ran\n" or "verdict: idle" not in r.stderr:
            fail(f"defect 2: an idle guard should run the command and return its status: {r.returncode} {r.stderr[:200]}")
        sentinel.unlink(missing_ok=True)
        holder = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(300)"], cwd=base)
        children.append(holder)
        other = fixture_claim(gd, checkout, pid=holder.pid)
        r = cli(gd, "guard", "--", *touch)
        if r.returncode != 1 or sentinel.exists() or "guard: not run (busy)" not in r.stderr:
            fail(f"defect 2: a busy guard ran the command or hid the verdict: {r.returncode} {r.stderr[:200]}")
        piped = subprocess.run(f"{shlex.join([*tool, 'guard', '--', *touch])} 2>&1 | head -1", shell=True, cwd=gd, env=env,
                               capture_output=True, text=True, timeout=120)
        if sentinel.exists():
            fail("defect 2: piping the guard through head let the command run")
        if piped.returncode != 0 or "verdict: busy" not in piped.stdout:
            fail(f"defect 2: the piped fixture did not behave as the recorded failure did: {piped.stdout[:120]}")
        (gd / STATE / "claims" / f"{other}.json").write_text("{not json")
        r = cli(gd, "guard", "--", *touch)
        if r.returncode != 2 or sentinel.exists():
            fail(f"defect 2: a malformed registry let the guarded command run: {r.returncode}")
        expect("defect 2: a malformed registry is unknown to the gate", claims_gate(gd), "unknown", "cannot be inspected")
        r = cli(gd, "gate")
        if r.returncode != 2:
            fail(f"defect 2: gate should exit 2 on a malformed registry, got {r.returncode}")
        clear(gd)
        for command in (["status"], ["gate"], ["gate", "--branch", "x", "--kind", "destructive"], ["archive-stale", "--dead"], ["check"]):
            r = cli(gd, *command)
            if r.returncode != 0 and not (command == ["check"] and blind(r)):
                fail(f"the command line fails on an idle checkout: {' '.join(command)}")
        r = cli(gd, "guard")
        if r.returncode != 2 or sentinel.exists():
            fail("defect 2: a guard without a command should be a usage error")
        r = cli(gd, "guard", "--", "no-such-command-anywhere")
        if r.returncode != 127 and not blind(r):
            fail(f"defect 2: a command that cannot start should return 127, got {r.returncode}")

        # an ordinary commit needs no second claim: a claim on the current branch, or on the paths, covers it
        bc = repo("branch-commit")
        current = git_in(bc, "symbolic-ref", "--short", "HEAD").stdout.strip()
        mine_b = acquire(bc, parse_scope(f"branch={current}"), intent="branch work", holder_pid=me)
        (bc / "docs" / "new.md").write_text("mine\n")
        git_in(bc, "add", "docs/new.md")
        expect_idle("review: a commit under this session's claim on the current branch needs no other claim",
                    activity_check(bc, claim=mine_b["claim"]["id"], holder_pid=me, commit=True, own=["docs/new.md"]))
        expect("review: but a disruptive step still needs the checkout",
               activity_check(bc, claim=mine_b["claim"]["id"], holder_pid=me, disruptive=True, own=["docs/new.md"]), "busy")
        git_in(bc, "commit", "-q", "-m", "under the branch claim")
        release(bc, mine_b["claim"]["id"], holder_pid=me)

        def stage(name: str) -> None:
            (bc / "docs" / name).write_text("mine\n")
            git_in(bc, "add", f"docs/{name}")

        other_b = acquire(bc, parse_scope("branch=elsewhere"), intent="other branch", holder_pid=me)
        stage("b.md")
        expect("review: a claim on another branch does not cover a commit here",
               activity_check(bc, claim=other_b["claim"]["id"], holder_pid=me, commit=True, own=["docs/b.md"]), "busy",
               "no live exclusive claim")
        git_in(bc, "rm", "-q", "-f", "--cached", "docs/b.md")
        (bc / "docs" / "b.md").unlink()
        release(bc, other_b["claim"]["id"], holder_pid=me)
        mine_p = acquire(bc, parse_scope("paths=docs"), intent="docs work", holder_pid=me)
        stage("c.md")
        expect_idle("review: a claim on the paths covers a commit of them",
                    activity_check(bc, claim=mine_p["claim"]["id"], holder_pid=me, commit=True, own=["docs/c.md"]))
        (bc / "src").mkdir(exist_ok=True)
        (bc / "src" / "outside.py").write_text("x = 1\n")
        git_in(bc, "add", "src/outside.py")
        expect("review: and not a commit of other paths",
               activity_check(bc, claim=mine_p["claim"]["id"], holder_pid=me, commit=True, own=["docs/c.md", "src/outside.py"]),
               "busy", "no live exclusive claim")
        release(bc, mine_p["claim"]["id"], holder_pid=me)

        # 3. commits, ref updates and pushes are gated by git itself, for whoever runs them
        hk = repo("hooks")
        remote = base / "hooks-remote.git"
        subprocess.run(["git", "init", "-q", "--bare", str(remote)], env=env, check=True, capture_output=True)
        git_in(hk, "remote", "add", "origin", str(remote))
        (hk / ".git" / "hooks" / "pre-push").write_text("#!/bin/sh\n# the owner's own hook\nexit 0\n")
        r = install_hooks(hk)
        if r["status"] != "partial" or r["kept_existing"] != ["pre-push"] or "pre-commit" not in r["hooks"]:
            fail(f"defect 3: install-hooks should keep an existing hook and write the others: {r}")
        (hk / ".git" / "hooks" / "pre-push").unlink()
        expect("defect 3: install-hooks", install_hooks(hk), "installed")
        expect("defect 3: installing twice changes nothing", install_hooks(hk), "installed")
        (hk / ".git" / "hooks" / "post-checkout").write_text("#!/bin/sh\n# the owner's own hook\n")
        r = uninstall_hooks(hk)
        if sorted(r["hooks"]) != sorted(HOOKS) or not (hk / ".git" / "hooks" / "post-checkout").exists() or \
                any((hk / ".git" / "hooks" / n).exists() for n in HOOKS):
            fail(f"rollback: uninstall-hooks should remove this gate's hooks and nothing else: {r}")
        expect("rollback: and install again", install_hooks(hk), "installed")
        git_in(hk, "config", "core.hooksPath", "elsewhere")
        expect("defect 3: a configured hooks path is the owner's", install_hooks(hk), "refused", "core.hooksPath")
        git_in(hk, "config", "--unset", "core.hooksPath")

        def commit(root: Path, name: str, *flags) -> subprocess.CompletedProcess:
            (root / "docs" / name).write_text(name)
            git_in(root, "add", f"docs/{name}")
            return git_in(root, "commit", "-q", "-m", name, *flags)

        tip = lambda root: git_in(root, "rev-parse", "HEAD").stdout.strip()   # noqa: E731
        first = tip(hk)
        if commit(hk, "alone.md").returncode != 0 or tip(hk) == first:
            fail("defect 3: a session working alone was delayed by the hooks")
        if git_in(hk, "push", "-q", "origin", "HEAD:refs/heads/main").returncode != 0:
            fail("defect 3: a push with no claims present was refused")
        mine_claim = acquire(hk, checkout, intent="my own claim", holder_pid=me)
        if commit(hk, "own-claim.md").returncode != 0:
            fail("defect 3: the hooks refused a commit under the caller's own claim")
        release(hk, mine_claim["claim"]["id"], holder_pid=me)
        other = fixture_claim(hk, checkout, pid=holder.pid)
        before = tip(hk)
        r = commit(hk, "refused.md")
        if r.returncode == 0 or tip(hk) != before or "coordination gate (pre-commit): refused" not in r.stderr:
            fail(f"defect 3: a commit under another session's claim went through: {r.stderr[:200]}")
        r = git_in(hk, "commit", "-q", "-m", "bypass", "--no-verify")
        if r.returncode == 0 or tip(hk) != before or "reference-transaction" not in r.stderr:
            fail(f"defect 3: --no-verify got a commit past the gate: {r.stderr[:200]}")
        for label, args in [("a reset", ["reset", "-q", "--soft", "HEAD~1"]), ("update-ref", ["update-ref", "HEAD", first]),
                            ("a branch switch", ["switch", "-q", "-c", "elsewhere"]),
                            ("a push", ["push", "-q", "origin", "HEAD:refs/heads/other"])]:
            r = git_in(hk, *args)
            if r.returncode == 0 or tip(hk) != before or "coordination gate" not in r.stderr:
                fail(f"defect 3: {label} under another session's claim went through: {r.stderr[:200]}")
        if git_in(hk, "symbolic-ref", "--short", "HEAD").stdout.strip() == "elsewhere":
            fail("defect 3: the refused branch switch moved HEAD")
        if git_in(hk, "fetch", "-q", "origin").returncode != 0:
            fail("defect 3: a fetch, which moves no branch, was refused")
        # What a ref gate cannot do: git rewrites the working tree before it updates the ref, so a refused stash, hard
        # reset or branch switch has already changed files. The stash is reported as failed and keeps the work; the
        # command-line gates (guard, the agent adapter) are what stop such a command before it starts.
        staged = git_in(hk, "diff", "--cached", "--name-only").stdout
        if git_in(hk, "stash", "-q").returncode == 0 or not git_in(hk, "stash", "list").stdout.strip():
            fail("defect 3: a stash under another session's claim was not reported as refused, or lost the work")
        git_in(hk, "stash", "pop", "-q", "--index")
        if git_in(hk, "diff", "--cached", "--name-only").stdout != staged:
            fail("defect 3: the work a refused stash had taken was not restored")
        (hk / STATE / "claims" / f"{other}.json").write_text("{not json")
        r = git_in(hk, "commit", "-q", "-m", "malformed")
        if r.returncode == 0 or tip(hk) != before or "cannot be established" not in r.stderr:
            fail(f"defect 3: a malformed registry let a commit through: {r.stderr[:200]}")
        clear(hk)
        branch = git_in(hk, "symbolic-ref", "--short", "HEAD").stdout.strip()
        git_in(hk, "branch", "some-other-branch")
        fixture_claim(hk, parse_scope("branch=some-other-branch"), pid=holder.pid)
        fixture_claim(hk, parse_scope("paths=src/**"), pid=holder.pid)
        if git_in(hk, "commit", "-q", "-m", "other branch").returncode != 0:
            fail("defect 3: a claim on another branch, or on paths, delayed a commit on this one")
        # the gate judges what the operation changes, not where the caller stands
        claimed = git_in(hk, "rev-parse", "some-other-branch").stdout.strip()
        for label, args in [("moving another session's branch", ["branch", "-f", "some-other-branch", "HEAD~1"]),
                            ("update-ref on another session's branch", ["update-ref", "refs/heads/some-other-branch", first]),
                            ("deleting another session's branch", ["branch", "-D", "some-other-branch"]),
                            ("renaming another session's branch", ["branch", "-m", "some-other-branch", "renamed"]),
                            ("pushing to another session's branch", ["push", "-q", "origin", "HEAD:refs/heads/some-other-branch"])]:
            r = git_in(hk, *args)
            if r.returncode == 0 or git_in(hk, "rev-parse", "some-other-branch").stdout.strip() != claimed or "coordination gate" not in r.stderr:
                fail(f"review: {label} from a different branch went through: {r.stderr[:200]}")
        if git_in(hk, "ls-remote", "origin", "refs/heads/some-other-branch").stdout.strip():
            fail("review: a push to a branch another session claimed reached the remote")
        if git_in(hk, "push", "-q", "origin", f"HEAD:refs/heads/{branch}-mine").returncode != 0 or \
                git_in(hk, "branch", "unclaimed").returncode != 0 or git_in(hk, "tag", "v-test").returncode != 0:
            fail("review: a push, a new branch or a tag that touches no claimed branch was delayed")
        expect("review: a named target is judged, not the current branch", claims_gate(hk, branches=["some-other-branch"]), "refuse")
        expect("review: an unclaimed target passes", claims_gate(hk, branches=["unclaimed"]), "pass")
        expect("review: a tag answers only to a checkout claim", claims_gate(hk, branches=[]), "pass")
        expect("review: a target that cannot be named is stopped by every branch claim", claims_gate(hk, branches=ANY_BRANCH), "refuse")
        r = cli(hk, "gate", "--branch", "some-other-branch")
        if r.returncode != 1:
            fail(f"review: gate --branch did not refuse a claimed branch: {r.returncode}")
        # exempt and protected namespaces, as git reports them to the hook
        zero, one = "0" * 40, "1" * 40
        for ref, want in [("refs/remotes/origin/some-other-branch", 0), ("refs/stash", 0), ("refs/notes/commits", 0),
                          ("ORIG_HEAD", 0), ("refs/heads/some-other-branch", 1), ("refs/heads/unclaimed", 0), ("refs/tags/v2", 0)]:
            if hook("reference-transaction", ["prepared"], f"{zero} {one} {ref}\n", hk)[0] != want:
                fail(f"review: a transaction on {ref} should {'be refused' if want else 'pass'} under a claim on another branch")
        if hook("reference-transaction", ["committed"], f"{zero} {one} refs/heads/some-other-branch\n", hk)[0] != 0:
            fail("review: a transaction that can no longer be aborted was answered with a refusal")
        if hook("pre-push", ["origin", "url"], f"refs/heads/x {one} refs/heads/some-other-branch {zero}\n", hk)[0] != 1 or \
                hook("pre-push", ["origin", "url"], f"refs/heads/x {one} refs/heads/free {zero}\n", hk)[0] != 0 or \
                hook("pre-push", ["origin", "url"], "unreadable\n", hk)[0] != 1:
            fail("review: pre-push does not judge the remote branches it is given, or passed input it could not read")
        fixture_claim(hk, parse_scope(f"branch={branch}"), pid=holder.pid)
        if commit(hk, "branch-claimed.md").returncode == 0:
            fail("defect 3: a commit on a branch another session claimed went through")
        # a leftover operation marker is no way round a live claim, and a session's own rebase still completes
        (hk / ".git" / "MERGE_HEAD").write_text(first + "\n")
        before = tip(hk)
        r = git_in(hk, "update-ref", "HEAD", first)
        (hk / ".git" / "MERGE_HEAD").unlink()
        if r.returncode == 0 or tip(hk) != before:
            fail("review: a leftover MERGE_HEAD opened the gate under a live claim")
        expect("defect 3: a destructive step sees every claim of another session", claims_gate(hk, "destructive"), "refuse",
               "paths")
        clear(hk)

        # interrupted sessions: a dead holder delays no commit, and its claim is archived for review
        orphaned = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(300)"], cwd=base)
        dead = fixture_claim(hk, checkout, pid=orphaned.pid)
        orphaned.kill()
        orphaned.wait()
        expect("recovery: a dead holder's claim delays no commit", claims_gate(hk), "pass", "its holder died")
        expect("recovery: but still a destructive step", claims_gate(hk, "destructive"), "refuse")
        if commit(hk, "after-a-crash.md").returncode != 0:
            fail("recovery: a dead session's unexpired claim blocked a commit")
        expect("recovery: plain archive-stale leaves an unexpired claim", archive_stale(hk), "done", '"archived": []')
        expect("recovery: archive-stale --dead recovers it", archive_stale(hk, dead=True), "done", dead)
        git_in(hk, "reset", "-q", "--hard")
        git_in(hk, "switch", "-q", "-c", "topic", "HEAD~1")
        commit(hk, "topic.md")
        r = git_in(hk, "rebase", "-q", branch)
        if r.returncode != 0 or (hk / ".git" / "rebase-merge").exists():
            fail(f"review: a session's own rebase, with no claim of another session, did not complete: {r.stderr[:200]}")
        git_in(hk, "switch", "-q", "-c", "topic2", "HEAD~1")
        commit(hk, "topic2.md")
        fixture_claim(hk, parse_scope("branch=unrelated"), pid=holder.pid)
        if git_in(hk, "rebase", "-q", "topic").returncode != 0:
            fail("review: a rebase was refused because of a claim on an unrelated branch")
        git_in(hk, "switch", "-q", "-c", "topic3", "HEAD~1")
        commit(hk, "topic3.md")
        fixture_claim(hk, parse_scope("branch=topic3"), pid=holder.pid)
        r = git_in(hk, "rebase", "-q", "topic2")
        git_in(hk, "rebase", "--abort")
        if r.returncode == 0:
            fail("review: a rebase of a branch another session claimed went through")
        clear(hk)
        git_in(hk, "rebase", "--abort")
        git_in(hk, "switch", "-q", "topic")
        live = fixture_claim(hk, checkout, pid=holder.pid)
        expect("recovery: a live holder's claim is never archived", archive_stale(hk, dead=True), "done", '"archived": []')
        if not (hk / STATE / "claims" / f"{live}.json").exists():
            fail("recovery: archive-stale --dead moved a live claim")
        # maintenance and recovery commands are no way round a live claim either
        for label, attempt in [("adopt by claim ID", lambda: adopt(hk, live, holder_pid=me)),
                               ("release by claim ID", lambda: release(hk, live, holder_pid=me)),
                               ("renew by claim ID", lambda: renew(hk, live, holder_pid=me)),
                               ("transfer by claim ID", lambda: offer_transfer(hk, live, holder_pid=me)),
                               ("accept by claim ID, nothing offered", lambda: accept_transfer(hk, live, holder_pid=me))]:
            r = None
            try:
                r = attempt()
                took = r.get("status") in ("recovered", "released", "renewed", "offered", "transferred")
            except (Usage, Unknown):
                took = False
            if took or not (hk / STATE / "claims" / f"{live}.json").exists():
                fail(f"review: {label} got past a live session's claim: {r}")
        if claims_gate(hk)["status"] != "refuse":
            fail("review: after the recovery commands the live claim no longer stops a commit")
        clear(hk)
        # between the check and the command: the guard saw an idle checkout, another session claimed it before the
        # commit, and git's own hook, which runs at the mutation, is what stops it. Without hooks nothing would.
        late = base / "late-claim.py"
        late.write_text("import json, sys\nsys.dont_write_bytecode = True\nsys.path.insert(0, sys.argv[1])\nimport coordination as c\n"
                        "reg = c.Registry(c.checkout_root(sys.argv[2]))\nreg.ensure()\nreg.publish(json.loads(sys.argv[3]))\n")
        template = json.loads((hk / STATE / "claims" / f"{fixture_claim(hk, checkout, pid=holder.pid)}.json").read_text())
        clear(hk)
        own = acquire(hk, checkout, intent="the racing session's own claim", holder_pid=me)
        (hk / "docs" / "raced.md").write_text("raced")
        git_in(hk, "add", "docs/raced.md")
        before = tip(hk)
        r = cli(hk, "guard", "--claim", own["claim"]["id"], "--commit", "--own", "docs", "--", "sh", "-c",
                f"{shlex.join([sys.executable, str(late), str(HERE), str(hk), json.dumps(template)])} && git commit -q -m raced")
        if not blind(r) and (r.returncode == 0 or tip(hk) != before or "verdict: idle" not in r.stderr or "coordination gate" not in r.stderr):
            fail(f"review: a claim taken between the guard's check and the commit did not stop the commit: {r.returncode} {r.stderr[:900]}")
        clear(hk)

        # 4. a short-lived process between the session and the tool is not a holder; a takeover says who holds it now
        young = repo("young-holder")
        relay = ("import subprocess, sys; r = subprocess.run(sys.argv[1:], capture_output=True, text=True); "
                 "print(r.stdout); sys.exit(r.returncode)")
        r = subprocess.run([sys.executable, "-c", relay, *tool, "acquire", "--scope", "checkout", "--intent", "relayed"],
                           cwd=young, env=env, capture_output=True, text=True, timeout=120)
        if r.returncode != 2 or "less than 10 s ago" not in r.stdout or list((young / STATE / "claims").glob("*.json")):
            fail(f"defect 4: a seconds-old intermediate process became a claim holder: {r.returncode} {r.stdout[:200]}")
        if process_age(me) is None or process_age(holder.pid) is None or process_age(orphaned.pid) is not None:
            fail("defect 4: process ages are not read")
        table = {1: (0, "??", "launchd", "Ss"), 50: (1, "??", "agent", "S"), 60: (50, "??", "make test", "S"),
                 70: (60, "??", "python3 coordination.py", "R")}
        saved_age_fn = module.process_age
        module.MIN_HOLDER_AGE = real_age
        try:
            module.process_age = lambda pid: {60: 0.4}.get(pid, 3600.0)
            if resolve_holder(None, table, start=70)[0] is not None:
                fail("defect 4: a young `make` was resolved as the holder")
            if resolve_holder(60, table, start=70)[0] != 60:
                fail("defect 4: an explicitly named holder should be accepted at any age")
            module.process_age = lambda pid: 3600.0
            if resolve_holder(None, table, start=70)[0] != 60:
                fail("defect 4: an established process was refused as holder")
            module.process_age = lambda pid: None
            if resolve_holder(None, table, start=70)[0] is not None:
                fail("defect 4: a holder whose age cannot be read was accepted")
        finally:
            module.process_age, module.MIN_HOLDER_AGE = saved_age_fn, 0
        gone = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(300)"], cwd=base)
        adoptable = fixture_claim(young, checkout, pid=gone.pid)
        gone.kill()
        gone.wait()
        r = adopt(young, adoptable, holder_pid=me)
        expect("defect 4: adoption says that this session holds the claim now", r, "recovered", "now the holder")
        if set(r) != {"status", "claim", "note"} or set(r["claim"]["holder"]) - {"agent", "host", "boot", "pid",
                                                                                "process_start", "thread_bound"} \
                or "runtime" in json.dumps(r) or "digest" in json.dumps(r):
            fail(f"defect 4: adoption returned more than the public claim: {sorted(r)}")
        expect("defect 4: the new holder renews it by its ID", renew(young, adoptable, holder_pid=me), "renewed")
        holder.kill()

        caps = repo("capabilities")
        for label, attr, value, fragment in [("no fcntl", "fcntl", None, "unavailable"),
                                             ("network filesystem", "filesystem_type", lambda p: "nfs", "network"),
                                             ("unidentified filesystem", "filesystem_type", lambda p: None,
                                              "could not be identified"),
                                             ("isolated PID namespace", "pid_namespace_isolated", lambda: True,
                                              "PID namespace")]:
            saved = getattr(module, attr)
            setattr(module, attr, value)
            try:
                r = activity_check(caps, holder_pid=me)
                expect(f"read-only check: {label}", r, "unknown", fragment)
                if not r["coordination"].startswith("unavailable"):
                    fail(f"read-only check: {label}: coordination availability not reported: {r['coordination']}")
                expect(f"acquire: {label}", acquire(caps, checkout, intent="x", holder_pid=me), "unknown", fragment)
                some = "20261127T184000Z-7f3a1c2b"
                expect(f"transfer --to: {label}", offer_transfer(caps, some, to="r-0000aaaa", holder_pid=me),
                       "unknown", fragment)
                expect(f"accept (request or take over): {label}", accept_transfer(caps, some, holder_pid=me),
                       "unknown", fragment)
            finally:
                setattr(module, attr, saved)
        if (caps / STATE).exists():
            fail("a refused acquisition created a registry")
    except TimeoutError as e:
        fail(str(e))
    except Exception as e:  # noqa: BLE001 - an unexpected state is a failure, reported rather than raised
        fail(f"unexpected {type(e).__name__}: {e}")
    finally:
        module.pid_namespace_isolated = real_namespace_test
        module.MIN_HOLDER_AGE = real_age
        signal.alarm(0)
        signal.signal(signal.SIGALRM, previous)
        stop.touch()
        terminal_stop.touch()
        for c in children:
            if c.poll() is None:
                c.kill()
            c.wait()
        for pid in list(orphans):
            kill(pid)
        shutil.rmtree(base)
    failures += shared_host_self_test()
    os.environ.update(markers)
    if not pycache_before and (HERE / "__pycache__").exists():
        failures.append("running the tool wrote bytecode into the skill's scripts directory")
    return failures


# ------------------------------------------------------------------------- issue 83: runtime hosts (RFC 0001, doc 13)

# A runtime host: one long-lived process that runs the commands of one session (as Claude Code's session process
# does) or of several (as Codex's app-server does: every thread's commands are its direct children). It answers
# requests N.json in INBOX, in order, with N.out. A worker is one coordination call in a fresh process, optionally in
# its own pseudo-terminal, under a `sh -c` wrapper, or behind a relay (a process between the host and the worker that
# is no wrapper: a script, a make, a timeout), with the session's environment. "terminal" keeps an interactive shell in
# a pseudo-terminal open beneath the host (another session's terminal, or a persistent one of the same session);
# "nested" starts another host beneath this one (an agent started inside the session). On its stop file, or the
# common one, it ends what it started and exits. It is the self-test's child, so that processes above the self-test
# (a CI runner's, which may not be inspectable) are the workers' ancestors too, as they are for an agent's commands.
RUNTIME_HOST = r"""
import json, os, pty, signal, subprocess, sys, time
worker, impl, inbox, stop, everything = sys.argv[1:6]
print(json.dumps({"pid": os.getpid()}), flush=True)
terms, kids, n = {}, [], 0

def done():
    return os.path.exists(stop) or os.path.exists(everything)

def drain(fd):
    out = b""
    while True:
        try:
            chunk = os.read(fd, 65536)
        except OSError:
            break
        if not chunk:
            break
        out += chunk
    return out.decode(errors="replace")

def last_json(text):
    for line in reversed(text.replace("\r", "").splitlines()):
        if line.startswith("{"):
            return json.loads(line)
    return {"status": "crashed: " + ((text.strip().splitlines() or ["?"])[-1])[:300]}

while not done():
    req = os.path.join(inbox, f"{n}.json")
    if not os.path.exists(req):
        time.sleep(0.01)
        continue
    r = json.load(open(req))
    res = {}
    if r["do"] == "terminal":
        pid, fd = pty.fork()
        if pid == 0:
            os.chdir(r.get("cwd", "."))
            os.execve("/bin/sh", ["sh"], {"PATH": "/usr/bin:/bin", "PS1": "$ ", "TERM": "dumb"})
        terms[r["name"]] = (pid, fd)
        time.sleep(0.2)
        res = {"pid": pid}
    elif r["do"] == "close":
        pid, fd = terms.pop(r["name"])
        os.close(fd)
        try:
            os.kill(pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        os.waitpid(pid, 0)
    elif r["do"] == "nested":
        os.makedirs(r["inbox"], exist_ok=True)
        p = subprocess.Popen([sys.executable, "-B", sys.argv[0], worker, impl, r["inbox"], r["stop"], everything],
                             stdout=subprocess.PIPE, text=True, env=dict(os.environ, **r.get("env", {})))
        kids.append(p)
        res = json.loads(p.stdout.readline())
    else:
        env = dict(os.environ, **r.get("env", {}))
        for name in r.get("unset", []):
            env.pop(name, None)
        argv = [sys.executable, "-B", worker, impl, json.dumps(r)]
        if r.get("relay"):
            argv = [sys.executable, "-B", "-c", "import subprocess, sys; sys.exit(subprocess.call(sys.argv[1:]))"] + argv
        if r.get("wrap"):
            argv = ["/bin/sh", "-c", '"$@"; exit $?', "sh"] + argv
        if r.get("background"):
            p = subprocess.Popen(argv, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            kids.append(p)
            res = {"pid": p.pid}
        elif r.get("pty"):
            pid, fd = pty.fork()
            if pid == 0:
                os.execve(argv[0], argv, env)
            res = last_json(drain(fd))
            os.close(fd)
            os.waitpid(pid, 0)
        else:
            p = subprocess.run(argv, env=env, capture_output=True, text=True, timeout=180)
            res = last_json(p.stdout if "{" in p.stdout else p.stdout + p.stderr)
    tmp = os.path.join(inbox, f".{n}.tmp")
    with open(tmp, "w") as fh:
        json.dump(res, fh)
    os.rename(tmp, os.path.join(inbox, f"{n}.out"))
    n += 1
for pid, fd in terms.values():
    os.close(fd)
    try:
        os.kill(pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
for p in kids:
    p.kill()
    p.wait()
"""

# One command of a session: a fresh process that imports the coordination.py under test from IMPL and makes one call
# with automatic holder resolution (no --holder-pid), as an agent's command does.
RUNTIME_WORKER = r"""
import json, os, subprocess, sys, time
from pathlib import Path
sys.dont_write_bytecode = True
impl, r = sys.argv[1], json.loads(sys.argv[2])
sys.path.insert(0, impl)
import coordination as c
c.pid_namespace_isolated = lambda: False              # the self-test's processes share one namespace wherever it runs
c.MIN_HOLDER_AGE = 0                                  # fixture hosts are seconds old; the age rule has its own case
do, repo = r["do"], r.get("repo")

def git(*args):
    p = subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True, timeout=120)
    return p.returncode, (p.stdout + p.stderr)[-900:]

try:
    if do == "acquire":
        out = c.acquire(repo, c.parse_scope(r.get("scope", "checkout")), intent="x", ttl_minutes=30)
    elif do in ("renew", "release", "accept", "adopt"):
        out = {"renew": c.renew, "release": c.release, "accept": c.accept_transfer, "adopt": c.adopt}[do](repo, r["id"])
    elif do == "transfer":
        out = c.offer_transfer(repo, r["id"], to=r.get("to"))
    elif do == "gate":
        out = c.claims_gate(repo, branches=r.get("branches"))
    elif do == "status":
        out = c.status(repo)
    elif do == "archive":
        out = c.archive_stale(repo)
    elif do == "hooks":
        out = c.install_hooks(repo)
    elif do == "check":
        out = c.activity_check(repo, claim=r.get("claim"))
    elif do == "git":
        code, text = git(*r["args"])
        out = {"status": code, "output": text}
    elif do == "commit":                              # a routine commit of one path this session changed
        Path(repo, r["path"]).write_text(r.get("text", "x\n"))
        git("add", "--", r["path"])
        chk = c.activity_check(repo, commit=True, own=[r["path"]]) if r.get("check", True) else {"verdict": "idle"}
        if chk["verdict"] != "idle":
            out = {"status": "check " + chk["verdict"], "evidence": chk.get("evidence", [])[:8]}
        else:
            code, text = git("commit", "-q", "-m", r["path"])
            out = {"status": "committed" if code == 0 else "commit refused", "output": text}
    elif do == "write":                               # holds a file in the checkout open for writing
        fh = open(os.path.join(repo, r["path"]), "w")
        open(r["ready"], "w").close()
        while not (os.path.exists(r["until"]) or os.path.exists(r["stop"])):
            time.sleep(0.05)
        fh.close()
        out = {"status": "done"}
    else:
        out = {"status": "unknown request " + do}
except c.Usage as e:
    out = {"status": "usage", "reason": str(e)}
print(json.dumps(out, default=str), flush=True)
"""


def shared_host_self_test(impl: Path = HERE) -> list[str]:
    """Issue 83 (RFC 0001, document 13): holder identity under runtime hosts, with real processes and real git
    worktrees. One long-lived host process runs each command of a session as a fresh worker that resolves its holder
    automatically; a Codex-like host serves several sessions, each marked by its own CODEX_THREAD_ID. impl is the
    folder of the coordination.py under test, so the same cases run against an earlier revision: that is how the
    negative controls of the registration commit were taken."""
    failures: list[str] = []
    if os.name != "posix" or fcntl is None:
        return ["this self-test needs a POSIX system with fcntl (macOS or Linux)"]
    base = Path(tempfile.mkdtemp(prefix="coordination-hosts-")).resolve()
    everything = base / "stop-everything"
    (base / "host.py").write_text(RUNTIME_HOST)
    (base / "worker.py").write_text(RUNTIME_WORKER)
    env = {k: v for k, v in os.environ.items() if k != "CODEX_THREAD_ID"}
    env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", GIT_AUTHOR_NAME="t", PYTHONDONTWRITEBYTECODE="1",
               GIT_AUTHOR_EMAIL="t@example.invalid", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.invalid")
    started: dict[int, str | None] = {}               # pid -> start time: never signal a reused PID
    hosts: list[subprocess.Popen] = []
    thread_a, thread_b = {"CODEX_THREAD_ID": "thread-a"}, {"CODEX_THREAD_ID": "thread-b"}

    def fail(msg: str) -> None:
        failures.append(msg)

    def run_git(root: Path, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run(["git", "-C", str(root), *args], env=env, capture_output=True, text=True, timeout=60)

    def repo(name: str) -> Path:
        root = base / name
        (root / "src").mkdir(parents=True)
        (root / "src" / "a.py").write_text("x = 1\n")
        (root / "docs").mkdir()
        (root / "docs" / "a.md").write_text("a\n")
        for args in (["init", "-q", "-b", "main"], ["add", "."], ["commit", "-q", "-m", "init"]):
            run_git(root, *args).check_returncode()
        return root

    def host(name: str, extra: dict | None = None) -> dict:
        """A runtime host; extra: variables in its own environment (an inherited marker, for one)."""
        inbox = base / f"inbox-{name}"
        inbox.mkdir()
        stop = base / f"stop-{name}"
        p = subprocess.Popen([sys.executable, "-B", str(base / "host.py"), str(base / "worker.py"), str(impl),
                              str(inbox), str(stop), str(everything)], cwd=base, stdin=subprocess.DEVNULL,
                             stdout=subprocess.PIPE, text=True, env={**env, **(extra or {})})
        pid = json.loads(p.stdout.readline())["pid"]
        p.stdout.close()
        started[pid] = process_start(pid)
        hosts.append(p)
        return {"name": name, "pid": pid, "inbox": inbox, "stop": stop, "n": 0, "proc": p}

    def send(h: dict, **req) -> int:
        n, h["n"] = h["n"], h["n"] + 1
        tmp = h["inbox"] / f".req-{n}"
        tmp.write_text(json.dumps(req))
        tmp.rename(h["inbox"] / f"{n}.json")
        return n

    def answer(h: dict, n: int) -> dict:
        out, deadline = h["inbox"] / f"{n}.out", time.monotonic() + 180
        while not out.exists():
            if time.monotonic() > deadline:
                raise TimeoutError(f"host {h['name']} did not answer request {n}")
            time.sleep(0.01)
        return json.loads(out.read_text())

    def ask(h: dict, **req) -> dict:
        return answer(h, send(h, **req))

    def nested(h: dict, name: str, env: dict | None = None) -> dict:
        inbox, stop = base / f"inbox-{name}", base / f"stop-{name}"
        pid = ask(h, do="nested", inbox=str(inbox), stop=str(stop), env=env or {})["pid"]
        started[pid] = process_start(pid)
        return {"name": name, "pid": pid, "inbox": inbox, "stop": stop, "n": 0}

    def end(h: dict) -> None:
        h["stop"].touch()
        try:
            h["proc"].wait(timeout=10)                # reaped: an unreaped child would still look alive
        except subprocess.TimeoutExpired:
            fail(f"host {h['name']} did not stop")

    def claim_files(root: Path) -> list[Path]:
        return sorted((root / STATE / "claims").glob("*.json")) if (root / STATE / "claims").exists() else []

    def host_claim(root: Path, pid: int, scope: dict, *, expired: bool) -> str:
        """A claim an earlier revision granted to a runtime host itself: what the shared host could get when no
        other terminal was open beneath it (observed in issue 83)."""
        state = root / STATE
        for d in (state, state / "claims", state / "claims" / "stale", state / "credentials"):
            d.mkdir(mode=0o700, exist_ok=True)
        (state / ".gitignore").write_text("*\n")
        now = utcnow()
        cid = now.strftime("%Y%m%dT%H%M%SZ") + "-" + secrets.token_hex(4)
        created, expires = (now - datetime.timedelta(hours=2), now - datetime.timedelta(hours=1)) if expired else \
            (now, now + datetime.timedelta(minutes=30))
        local = here()
        claim = {"kind": "claim", "version": 2, "id": cid, "scope": scope, "mode": "exclusive",
                 "holder": {"agent": "codex", "host": local["host"], "pid": pid, "process_start": process_start(pid),
                            "boot": local["boot"]},
                 "intent": "an earlier revision's grant to a shared runtime host", "created": stamp(created),
                 "expires": stamp(expires), "preexisting": []}
        (state / "claims" / f"{cid}.json").write_text(json.dumps(claim))
        return cid

    def want(label: str, got: dict, status, *, cause: str | None = None, text: str | None = None) -> None:
        said = got.get("status", got.get("verdict"))
        ok = said in (status if isinstance(status, tuple) else (status,))
        if cause is not None and got.get("cause") != cause:
            ok = False
        if text is not None and text not in json.dumps(got):
            ok = False
        if not ok:
            fail(f"83/{label}: expected {status}" + (f", cause {cause}" if cause else "") +
                 (f", mentioning {text!r}" if text else "") + f"; got {json.dumps(got, default=str)[:500]}")

    checkout = {"type": "checkout", "value": "."}
    partial = False                                   # a machine where not every process can be seen (CI runners)

    def want_idle(label: str, got: dict) -> None:
        """Idle, or on a partial-visibility machine unknown with only that as evidence, as in self_test."""
        if partial and got.get("verdict") == "unknown" and all(e.startswith("process visibility: partial")
                                                                or "uncommitted" in e for e in got.get("evidence", [])):
            return
        want(label, got, "idle")

    try:
        probe = host("visibility")
        seen = ask(probe, do="check", repo=str(repo("visibility")))
        partial = seen.get("verdict") == "unknown" and all(e.startswith("process visibility: partial")
                                                            for e in seen.get("evidence", []))
        if partial:
            print("NOTE: process visibility is partial here: the issue-83 cases assert idle checks as unknown and "
                  "commit without the activity check, gated by the hooks alone", flush=True)
        end(probe)
        # 1. Regression B: a Codex-like host serving several threads. Acquisition is refused whether or not another
        #    thread's terminal is open beneath it, and the refusal names the cause; no claim is ever written for it.
        r1, shared = repo("r1"), host("codex")
        # SUPERSEDED by owner decision 2 (2026-12-31): the thread is granted a claim bound to it (version 3), never one
        # held by the shared host alone; whether another thread's terminal is open makes no difference.
        ask(shared, do="terminal", name="thread-b")
        for label in ("1a acquire beside another thread's terminal", "1b acquire with no other terminal"):
            got = ask(shared, do="acquire", repo=str(r1), env=thread_a, wrap=True)
            want(label + " (SUPERSEDED: a thread-bound claim)", got, "granted")
            if [json.loads(f.read_text())["version"] for f in claim_files(r1)] != ([3] if got.get("claim") else []):
                fail("83/1: a claim beneath a shared runtime was written without its thread (not version 3)")
            if got.get("claim"):
                ask(shared, do="release", repo=str(r1), id=got["claim"]["id"], env=thread_a)
            ask(shared, do="close", name="thread-b") if label.startswith("1a") else None

        # 2. Regression A: a claim an earlier revision granted to the shared host. No thread can establish that it
        #    took it, so none renews, releases or commits under it, with or without a sibling terminal; others still
        #    see it held. Once the host ends, the ordinary recovery applies.
        r2 = repo("r2")
        legacy = host_claim(r2, shared["pid"], checkout, expired=True)
        ask(shared, do="terminal", name="thread-b")
        want("2a the taker's release beside a sibling thread's terminal",
             ask(shared, do="release", repo=str(r2), id=legacy, env=thread_a), ("refused", "unknown"),
             cause="not-holder")
        want("2b a sibling thread's renewal beside its terminal",
             ask(shared, do="renew", repo=str(r2), id=legacy, env=thread_b, pty=True), ("refused", "unknown"),
             cause="not-holder")
        want("2c a sibling thread's git hook gate", ask(shared, do="gate", repo=str(r2), env=thread_b), "refuse",
             text="shared")
        ask(shared, do="close", name="thread-b")
        want("2d a sibling thread's release once no other terminal is open",
             ask(shared, do="release", repo=str(r2), id=legacy, env=thread_b), ("refused", "unknown"),
             cause="not-holder")
        if not (r2 / STATE / "claims" / f"{legacy}.json").exists():
            fail("83/2: the shared host's claim was released or removed by one of its threads")
        outsider = host("outsider")
        rows = ask(outsider, do="status", repo=str(r2)).get("claims", [])
        if [x.get("state") for x in rows] != ["expired-held"]:
            fail(f"83/2e: another session should see the claim expired-held: {rows}")

        # 3. Two threads of one host: the check never takes the host's other threads for this session's own, so a
        #    sibling thread's writer is seen (an earlier revision excluded the whole host's tree).
        r3 = repo("r3")
        ready, until = base / "ready-3", base / "until-3"
        ask(shared, do="write", repo=str(r3), path="draft.txt", ready=str(ready), until=str(until),
            stop=str(everything), env=thread_b, background=True)
        for _ in range(500):
            if ready.exists():
                break
            time.sleep(0.01)
        got = ask(shared, do="check", repo=str(r3), env=thread_a)
        want("3 a sibling thread's writer is not this session's own", got, "busy", text="writing: process")
        until.touch()

        end(shared)
        want("2f after the shared host ends, the ordinary recovery archives its expired claim",
             ask(outsider, do="archive", repo=str(r2)), "done", text=legacy)

        # 4. Worktrees share git's metadata but each has its own registry. Independent work proceeds concurrently;
        #    git itself protects a branch checked out in another worktree. Limitation, pinned: a branch claim in one
        #    worktree is not seen from another (RFC 0001, document 13: phase 2 proposes a common registry for refs).
        r4 = repo("r4")
        run_git(r4, "switch", "-q", "-c", "p").check_returncode()
        w2 = base / "w2"
        run_git(r4, "worktree", "add", "-q", "-b", "c", str(w2), "p").check_returncode()
        remote = base / "remote.git"
        subprocess.run(["git", "init", "-q", "--bare", str(remote)], env=env, check=True, capture_output=True)
        run_git(r4, "remote", "add", "origin", str(remote)).check_returncode()
        hx, hy, hz = host("x"), host("y"), host("z")
        want("4a hooks installed for both worktrees", ask(hx, do="hooks", repo=str(r4)), "installed")
        if run_git(w2, "switch", "p").returncode == 0:
            fail("83/4b: git let a second worktree check out a branch checked out in another")
        px = ask(hx, do="acquire", repo=str(r4), scope="branch=p")
        want("4c a branch claim in the first worktree", px, "granted")
        want("4d LIMITATION (pinned): the other worktree's gate does not see the first worktree's branch claim",
             ask(hz, do="gate", repo=str(w2), branches=["p"]), "pass")
        want("4e LIMITATION (pinned): the same branch claimed from the other worktree's registry",
             ask(hy, do="acquire", repo=str(w2), scope="branch=p"), "granted")
        for h, root in ((hx, r4), (hy, w2)):
            for f in claim_files(root):
                want("4f release", ask(h, do="release", repo=str(root), id=f.stem), "released")
        cx = ask(hx, do="acquire", repo=str(r4))
        cy = ask(hy, do="acquire", repo=str(w2))
        want("4g a checkout claim in each worktree", cx, "granted")
        want("4g a checkout claim in each worktree", cy, "granted")
        nx = send(hx, do="commit", repo=str(r4), path="src/x.py", check=not partial)
        ny = send(hy, do="commit", repo=str(w2), path="docs/y.md", check=not partial)
        want("4h concurrent routine commits, first worktree", answer(hx, nx), "committed")
        want("4h concurrent routine commits, second worktree", answer(hy, ny), "committed")
        nx = send(hx, do="git", repo=str(r4), args=["push", "-q", "origin", "p"])
        ny = send(hy, do="git", repo=str(w2), args=["push", "-q", "origin", "c"])
        want("4i concurrent pushes of different refs, first", answer(hx, nx), 0)
        want("4i concurrent pushes of different refs, second", answer(hy, ny), 0)
        want("4j the parent branch moves on", ask(hx, do="commit", repo=str(r4), path="src/x2.py", check=not partial),
             "committed")
        want("4k the stacked branch is rebased onto it in its own worktree",
             ask(hy, do="git", repo=str(w2), args=["rebase", "-q", "p"]), 0)
        if run_git(w2, "merge-base", "--is-ancestor", "p", "c").returncode != 0:
            fail("83/4k: the stacked branch does not contain its parent after the rebase")
        want("4l another session's commit in a claimed worktree is refused by the gate",
             ask(hz, do="commit", repo=str(w2), path="docs/z.md", check=False), "commit refused")
        run_git(w2, "reset", "-q", "--", "docs/z.md")
        (w2 / "docs" / "z.md").unlink()
        for h, root, c in ((hx, r4, cx), (hy, w2, cy)):
            if c.get("status") == "granted":
                want("4m release", ask(h, do="release", repo=str(root), id=c["claim"]["id"]), "released")

        # 5. One session (the host stands for it alone), successive commands through different workers: plain, in
        #    its own pseudo-terminal, behind a relay process. Its identity stays the same, and the gate agrees with
        #    renew/release. With a persistent terminal of its own open beneath the host, the evidence is the same as
        #    for another session's terminal: both paths refuse, consistently (fail closed).
        r5, one = repo("r5"), host("one-session")
        got = ask(one, do="acquire", repo=str(r5), wrap=True)
        want("5a acquire", got, "granted")
        cid = got.get("claim", {}).get("id", "20000101T000000Z-00000000")
        want("5b renew from a worker in its own pseudo-terminal", ask(one, do="renew", repo=str(r5), id=cid, pty=True),
             "renewed")
        want("5c REVISED (owner decision 1, 2026-12-31): renew through a relay process is refused, since a relay "
             "cannot be told from a nested agent", ask(one, do="renew", repo=str(r5), id=cid, relay=True),
             ("refused", "unknown"), cause="not-holder")
        want_idle("5d check --claim from another worker", ask(one, do="check", repo=str(r5), claim=cid))
        want("5e the gate counts the claim as this session's", ask(one, do="gate", repo=str(r5)), "pass")
        ask(one, do="terminal", name="own")
        want("5f renew beside a persistent terminal", ask(one, do="renew", repo=str(r5), id=cid), ("refused", "unknown"),
             cause="ambiguous-session-identity")
        want("5g the gate agrees with renew", ask(one, do="gate", repo=str(r5)), "refuse")
        ask(one, do="close", name="own")
        want("5h REVISED (owner decision 1): release through a relay is refused",
             ask(one, do="release", repo=str(r5), id=cid, relay=True), ("refused", "unknown"), cause="not-holder")
        want("5i release by the session itself", ask(one, do="release", repo=str(r5), id=cid), "released")

        # 6. An agent started inside a session that holds a claim of its own belongs to its own session: it neither
        #    releases nor commits under the outer session's claim, and the gate agrees with release.
        r6, outer = repo("r6"), host("outer")
        po = ask(outer, do="acquire", repo=str(r6), scope="branch=main")
        want("6a the outer session's branch claim", po, "granted")
        inner = nested(outer, "inner")
        pi = ask(inner, do="acquire", repo=str(r6), scope="paths=docs/**")
        want("6b the inner agent's own claim", pi, "granted")
        oid = po.get("claim", {}).get("id", "20000101T000000Z-00000000")
        want("6b2 while it does, the outer session's renew refuses (its process contains another session's holder)",
             ask(outer, do="renew", repo=str(r6), id=oid), ("refused", "unknown"), cause="ambiguous-session-identity")
        want("6b2 and so does its gate, consistently", ask(outer, do="gate", repo=str(r6)), "refuse")
        want("6c the inner agent cannot release the outer claim", ask(inner, do="release", repo=str(r6), id=oid),
             ("refused", "unknown"))
        want("6d the inner agent's gate agrees", ask(inner, do="gate", repo=str(r6)), "refuse")
        if pi.get("status") == "granted":
            want("6e the inner agent releases its own", ask(inner, do="release", repo=str(r6), id=pi["claim"]["id"]),
                 "released")
        want("6h REVISED (owner decision 1): an agent beneath the holder with no claim of its own cannot renew it",
             ask(inner, do="renew", repo=str(r6), id=oid), ("refused", "unknown"), cause="not-holder")
        want("6f the outer session renews again", ask(outer, do="renew", repo=str(r6), id=oid), "renewed")
        want("6g and releases", ask(outer, do="release", repo=str(r6), id=oid), "released")

        # 7. A Codex thread still does routine work where nobody holds a claim (the hooks pass), and is stopped by
        #    another session's claim.
        r7, codex = repo("r7"), host("codex-2")
        ask(hx, do="hooks", repo=str(r7))
        want("7a a thread commits in an unclaimed checkout",
             ask(codex, do="commit", repo=str(r7), path="src/c.py", check=False, env=thread_a), "committed")
        c7 = ask(hx, do="acquire", repo=str(r7))
        want("7b another session claims the checkout", c7, "granted")
        want("7c the thread's commit is refused",
             ask(codex, do="commit", repo=str(r7), path="src/d.py", check=False, env=thread_a), "commit refused")
        if c7.get("status") == "granted":
            ask(hx, do="release", repo=str(r7), id=c7["claim"]["id"])

        # 8. (Added after registration, as coverage.) A claim handed from one session to another, each resolving its
        #    holder automatically; a Codex thread can neither request nor take the offer.
        r8, giver, taker, codex3 = repo("r8"), host("giver"), host("taker"), host("codex-3")
        g8 = ask(giver, do="acquire", repo=str(r8))
        want("8a acquire", g8, "granted")
        gid = g8.get("claim", {}).get("id", "20000101T000000Z-00000000")
        want("8b offer", ask(giver, do="transfer", repo=str(r8), id=gid), "offered")
        req = ask(taker, do="accept", repo=str(r8), id=gid)
        want("8c the successor's request", req, "requested")
        want("8d SUPERSEDED (owner decision 2): a Codex thread's request is recorded under its thread-bound identity",
             ask(codex3, do="accept", repo=str(r8), id=gid, env=thread_a), "requested")
        want("8e addressed to the request", ask(giver, do="transfer", repo=str(r8), id=gid, to=req.get("request")),
             "offered")
        want("8f accepted", ask(taker, do="accept", repo=str(r8), id=gid, wrap=True), "transferred")
        want("8g the former holder can no longer renew", ask(giver, do="renew", repo=str(r8), id=gid), "refused")
        want("8h REVISED (owner decision 1): not through a relay",
             ask(taker, do="release", repo=str(r8), id=gid, relay=True), ("refused", "unknown"), cause="not-holder")
        want("8i the new holder releases it itself", ask(taker, do="release", repo=str(r8), id=gid), "released")

        # 9. P2a, registered before its implementation (owner decisions of 2026-12-31): sessions bound to a runtime's
        #    thread. A Codex-like runtime host serves threads a, b and c; the claim records a digest of the thread ID
        #    bound to the runtime process (version 3), never the ID itself.
        noid = "20000101T000000Z-00000000"

        def versions(root: Path) -> list[tuple[int, str]]:
            return [(json.loads(f.read_text())["version"], f.read_text()) for f in claim_files(root)]

        def v3_claim(root: Path, pid: int, start, scope: dict) -> str:
            cid = host_claim(root, pid, scope, expired=False)
            f = root / STATE / "claims" / f"{cid}.json"
            data = json.loads(f.read_text())
            data["version"] = 3
            data["holder"]["process_start"] = start
            data["holder"]["runtime"] = {"marker": "CODEX_THREAD_ID", "digest": "0" * 64}
            f.write_text(json.dumps(data))
            return cid

        r9, rt = repo("r9"), host("codex-rt")
        a9 = ask(rt, do="acquire", repo=str(r9), scope="paths=src/**", env=thread_a, wrap=True)
        want("9a a thread's claim beneath a shared runtime", a9, "granted")
        aid = a9.get("claim", {}).get("id", noid)
        found = versions(r9)
        if [v for v, _ in found] != [3] or any("thread-a" in raw for _, raw in found) or "thread-a" in json.dumps(a9):
            fail(f"83/9a: the claim should be version 3 and hold no raw thread ID: {[v for v, _ in found]}")
        b9 = ask(rt, do="acquire", repo=str(r9), scope="paths=docs/**", env=thread_b)
        want("9b another thread's independent claim beneath the same runtime", b9, "granted")
        want("9c a conflicting claim from the other thread",
             ask(rt, do="acquire", repo=str(r9), scope="paths=src/x/**", env=thread_b), "conflict")
        want("9d renew, plain worker", ask(rt, do="renew", repo=str(r9), id=aid, env=thread_a), "renewed")
        want("9d renew, a worker in its own pty", ask(rt, do="renew", repo=str(r9), id=aid, env=thread_a, pty=True),
             "renewed")
        ask(rt, do="terminal", name="b-term")
        want("9d renew beside another thread's terminal", ask(rt, do="renew", repo=str(r9), id=aid, env=thread_a,
                                                              wrap=True), "renewed")
        ask(rt, do="close", name="b-term")
        for op in ("renew", "release", "transfer"):
            want(f"9e the other thread's {op} is refused", ask(rt, do=op, repo=str(r9), id=aid, env=thread_b),
                 ("refused", "unknown"), cause="not-holder")
        want("9f a relay process inside the thread is no proof of the thread",
             ask(rt, do="renew", repo=str(r9), id=aid, env=thread_a, relay=True), ("refused", "unknown"),
             cause="inherited-runtime-marker")
        r10 = repo("r10")
        ask(rt, do="hooks", repo=str(r10))
        g9 = ask(rt, do="acquire", repo=str(r10), scope="branch=main", env=thread_a)
        want("9g a thread's branch claim", g9, "granted")
        want("9g its own gate passes", ask(rt, do="gate", repo=str(r10), env=thread_a), "pass")
        want("9g the other thread's gate refuses", ask(rt, do="gate", repo=str(r10), env=thread_b), "refuse")
        want("9g the owning thread commits through the hooks",
             ask(rt, do="commit", repo=str(r10), path="src/t.py", check=False, env=thread_a), "committed")
        want("9g the other thread's commit is refused by the hooks",
             ask(rt, do="commit", repo=str(r10), path="src/u.py", check=False, env=thread_b), "commit refused")
        run_git(r10, "reset", "-q", "--", "src/u.py")
        (r10 / "src" / "u.py").unlink()
        inner9 = nested(rt, "nest-a", env=thread_a)
        want("9h an agent started inside the thread, inheriting its marker, cannot claim",
             ask(inner9, do="acquire", repo=str(r9), scope="paths=lib/**"), "unknown", cause="inherited-runtime-marker")
        want("9h nor renew the thread's claim", ask(inner9, do="renew", repo=str(r9), id=aid), ("refused", "unknown"))
        want("9h LIMITATION (pinned): its git operations pass the gate on the thread's behalf",
             ask(inner9, do="gate", repo=str(r10)), "pass")
        want("9i the runtime's session marker without a thread ID",
             ask(rt, do="acquire", repo=str(r9), scope="paths=x/**", env={"CODEX_SESSION_ID": "s-1"}), "unknown",
             cause="missing-runtime-identity")
        ready9, until9 = base / "ready-9", base / "until-9"
        ask(rt, do="write", repo=str(r9), path="docs/w.md", ready=str(ready9), until=str(until9), stop=str(everything),
            env=thread_b, background=True)
        for _ in range(500):
            if ready9.exists():
                break
            time.sleep(0.01)
        want("9j an unmarked command beneath a runtime whose thread commands run",
             ask(rt, do="acquire", repo=str(r9), scope="paths=y/**"), "unknown", cause="missing-runtime-identity")
        until9.touch()
        r11 = repo("r11")
        ready11, until11 = base / "ready-11", base / "until-11"
        ask(rt, do="write", repo=str(r11), path="own.txt", ready=str(ready11), until=str(until11), stop=str(everything),
            env=thread_a, background=True)
        for _ in range(500):
            if ready11.exists():
                break
            time.sleep(0.01)
        want_idle("9k this thread's own writer is its own", ask(rt, do="check", repo=str(r11), env=thread_a))
        want("9k the same writer conflicts for the other thread", ask(rt, do="check", repo=str(r11), env=thread_b),
             "busy", text="writing: process")
        until11.touch()
        stale = host("codex-stale", extra=thread_a)
        want("9l a marker the runtime itself inherited is stale",
             ask(stale, do="acquire", repo=str(r9), scope="paths=z/**", env=thread_a), "unknown",
             cause="inherited-runtime-marker")
        c9 = ask(stale, do="acquire", repo=str(r9), scope="paths=z/**", env={"CODEX_THREAD_ID": "thread-c"})
        want("9l a thread ID that runtime supplies itself", c9, "granted")
        if c9.get("status") == "granted":
            ask(stale, do="release", repo=str(r9), id=c9["claim"]["id"], env={"CODEX_THREAD_ID": "thread-c"})
        end(stale)
        r12 = repo("r12")
        leg9 = host_claim(r12, rt["pid"], checkout, expired=False)
        want("9m a legacy claim of the runtime process belongs to no thread",
             ask(rt, do="release", repo=str(r12), id=leg9, env=thread_a), ("refused", "unknown"))
        want("9m and its gate refuses for every thread", ask(rt, do="gate", repo=str(r12), env=thread_a), "refuse")
        r13, ghostty = repo("r13"), host("ghostty")
        ask(ghostty, do="terminal", name="tab", cwd=str(r13))
        c13 = ask(rt, do="acquire", repo=str(r13), env=thread_a)
        want("9n a thread claims a checkout where an idle terminal sits", c13, "granted")
        want("9n and commits there", ask(rt, do="commit", repo=str(r13), path="src/g.py", check=not partial,
                                         env=thread_a), "committed")
        if c13.get("status") == "granted":
            want("9n release", ask(rt, do="release", repo=str(r13), id=c13["claim"]["id"], env=thread_a), "released")
        ask(ghostty, do="close", name="tab")
        r14 = repo("r14")
        reused = v3_claim(r14, rt["pid"], "lstart:Thu Jan  1 00:00:00 1970", checkout)
        rows = ask(rt, do="status", repo=str(r14)).get("claims", [])
        if [x.get("state") for x in rows] != ["holder-dead-unexpired"]:
            fail(f"83/9o: a version 3 claim whose recorded start time differs is a dead holder's: {rows}")
        want("9o and no thread renews it", ask(rt, do="renew", repo=str(r14), id=reused, env=thread_a),
             ("refused", "unknown"))
        # 9s-9u, added after review and before their implementation (2026-12-31).
        outer9, r16 = host("outer-9"), repo("r16")
        o16 = ask(outer9, do="acquire", repo=str(r16), scope="paths=src/**")
        want("9s a process-based session's claim", o16, "granted")
        runtime16 = nested(outer9, "runtime-16")
        ready16, until16 = base / "ready-16", base / "until-16"
        ask(runtime16, do="write", repo=str(base), path="scratch-16.txt", ready=str(ready16), until=str(until16),
            stop=str(everything), env=thread_a, background=True)
        for _ in range(500):
            if ready16.exists():
                break
            time.sleep(0.01)
        want("9s it still renews while a runtime nested beneath it runs a thread command",
             ask(outer9, do="renew", repo=str(r16), id=o16.get("claim", {}).get("id", noid)), "renewed")
        until16.touch()
        if o16.get("status") == "granted":
            ask(outer9, do="release", repo=str(r16), id=o16["claim"]["id"])
        want("9t an unmarked command beneath a runtime whose thread holds a claim",
             ask(rt, do="acquire", repo=str(r16), scope="paths=t/**"), "unknown", cause="missing-runtime-identity")
        idle_rt = host("codex-idle")
        t16 = ask(idle_rt, do="acquire", repo=str(r16), scope="paths=u/**")
        want("9t LIMITATION (pinned): an unmarked command beneath a runtime with no thread command or claim", t16,
             "granted")
        if t16.get("status") == "granted":
            ask(idle_rt, do="release", repo=str(r16), id=t16["claim"]["id"])
        end(idle_rt)
        giver16 = host("giver-16")
        g16 = ask(giver16, do="acquire", repo=str(r16), scope="paths=v/**")
        gid16 = g16.get("claim", {}).get("id", noid)
        want("9u offer", ask(giver16, do="transfer", repo=str(r16), id=gid16), "offered")
        req16 = ask(rt, do="accept", repo=str(r16), id=gid16, env=thread_a)
        want("9u thread a requests it", req16, "requested")
        want("9u addressed to thread a", ask(giver16, do="transfer", repo=str(r16), id=gid16, to=req16.get("request")),
             "offered")
        want("9u thread b, the same runtime process, cannot accept it",
             ask(rt, do="accept", repo=str(r16), id=gid16, env=thread_b), "refused")
        want("9u thread a accepts", ask(rt, do="accept", repo=str(r16), id=gid16, env=thread_a), "transferred")
        if [json.loads(f.read_text())["version"] for f in claim_files(r16)] != [3]:
            fail("83/9u: the accepted claim should now be version 3")
        want("9u and releases it", ask(rt, do="release", repo=str(r16), id=gid16, env=thread_a), "released")
        if b9.get("status") == "granted":
            want("9p the other thread releases its own", ask(rt, do="release", repo=str(r9), id=b9["claim"]["id"],
                                                             env=thread_b), "released")
        end(rt)
        rt2 = host("codex-rt2")
        want("9q after a runtime restart the same thread is not the holder",
             ask(rt2, do="renew", repo=str(r9), id=aid, env=thread_a), ("refused", "unknown"), cause="not-holder")
        want("9q the claim's runtime ended: the ordinary recovery", ask(rt2, do="adopt", repo=str(r9), id=aid,
                                                                       env=thread_a), "recovered")
        want("9q the recovering thread releases it", ask(rt2, do="release", repo=str(r9), id=aid, env=thread_a),
             "released")
        for label, mutate in [("a version 2 claim carrying a runtime identity", {"version": 2}),
                              ("a version 3 claim without one", {"drop": True}),
                              ("a version 4 claim", {"version": 4})]:
            r15 = repo(f"r15-{label.split()[1]}-{len(label)}")
            cid = v3_claim(r15, rt2["pid"], process_start(rt2["pid"]), checkout)
            f = r15 / STATE / "claims" / f"{cid}.json"
            data = json.loads(f.read_text())
            if mutate.get("drop"):
                del data["holder"]["runtime"]
            else:
                data["version"] = mutate["version"]
            f.write_text(json.dumps(data))
            want(f"9r {label} makes the registry uninspectable", ask(rt2, do="status", repo=str(r15)), "unknown")
            want(f"9r {label}: the gate fails closed", ask(rt2, do="gate", repo=str(r15), env=thread_a), "unknown")
    except (TimeoutError, subprocess.CalledProcessError, OSError, ValueError, KeyError) as e:
        fail(f"83: unexpected {type(e).__name__}: {e}")
    finally:
        everything.touch()
        for p in hosts:
            try:
                p.wait(timeout=10)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait()
        for pid, start in started.items():
            for _ in range(300):
                if process_start(pid) != start:
                    break
                time.sleep(0.01)
            else:
                try:
                    os.kill(pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
        shutil.rmtree(base, ignore_errors=True)
    return failures


if __name__ == "__main__":
    if sys.platform not in ("darwin", "linux"):
        print(f"NOTE: unsupported and untested on {sys.platform}", file=sys.stderr)
    sys.exit(main(sys.argv[1:]))
