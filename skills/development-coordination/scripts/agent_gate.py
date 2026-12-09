#!/usr/bin/env python3
"""One command gate for coding agents: the `PreToolUse` hook of Claude Code and of Codex, which share its contract.

    agent_gate.py                      reads the hook's JSON on standard input, and answers on standard output
    agent_gate.py --explain COMMAND    what the gate would ask about a shell command, as JSON; nothing is checked
    agent_gate.py --self-test

It is called before a shell command runs, sees the command line, and asks the tools the skills already have:

| The command | Asked | Refused when |
|---|---|---|
| commits, merges, rebases, pushes, ref updates | `coordination.py`'s claims gate, for the branches the command names (`push origin x`, `branch -f x`, `update-ref refs/heads/x`), else the current one | another session's claim covers the checkout or one of those branches, or the claims cannot be read |
| rewrites the working tree or deletes (`reset --hard`, `switch`, `checkout`, `stash`, `clean`, `rm -r`, a forced push) | the same, for a destructive step, in the checkout that is changed: git's `-C`, or the checkout each `rm -r` target lies in | another session holds any claim in that checkout |
| builds, installs, simulates, renders, clones, inside a project | nothing: it is sent to the monitor | always, unless it already runs under the installed `storage_guard.py run -- COMMAND` (that exact file, not another of the same name), which checks, watches and judges it; the refusal gives the command to run instead |
| the same outside any project | the machine's free space | it is below the minimum, or unknown |
| bypasses a safeguard (`--no-verify`, another hooks path, `git add -f`) | nothing | always: these are the owner's to run |

A session working alone, inside its budgets, is never delayed and never asked anything: the gate then prints nothing.
A refusal is the documented `permissionDecision: "deny"` with its reason, which both runtimes show to the agent. If
the gate itself fails on a command it would have checked, it exits 2, which both treat as a block: never a pass.

What it cannot see: a command inside a script, a Makefile, an alias or an `eval`; a tool that is not the shell; a
terminal the agent does not run. It reads the command line, so it is a seat belt for cooperating agents and not a
sandbox. The storage route needs the `resource-budgeting` skill installed beside this one; without it a build is
refused, never waved through. Standard library only.
"""

from __future__ import annotations

import importlib.util
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
STORAGE = HERE.parent.parent / "resource-budgeting" / "scripts" / "storage_guard.py"
SHELLS = {"sh", "bash", "zsh", "dash", "ksh"}
PREFIXES = {"sudo", "env", "time", "nice", "command", "exec", "nohup", "caffeinate"}
INTERESTING = re.compile(r"\b(git|rm|cmake|make|ninja|xcodebuild|cargo|tauri|npm|pnpm|yarn|bun|ngspice|blender|docker)\b")
GIT_VALUE_OPTIONS = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path", "--config-env"}
GIT_REF = {"commit", "merge", "rebase", "cherry-pick", "revert", "am", "pull", "push", "update-ref", "tag", "branch",
           "reset", "symbolic-ref"}
GIT_TREE = {"checkout", "switch", "restore", "clean", "stash"}
HEAVY = {"cmake": None, "make": None, "ninja": None, "xcodebuild": None, "ngspice": None, "tauri": {"build", "dev"},
         "cargo": {"build", "test", "run", "bench", "check", "clippy", "doc", "install", "tauri", "b", "t", "r"},
         "npm": {"install", "i", "ci", "add", "run", "exec", "rebuild"}, "pnpm": {"install", "i", "add", "run", "build", "dlx"},
         "yarn": {"install", "add", "run", "build"}, "bun": {"install", "i", "add", "run", "build"},
         "docker": {"build", "buildx", "pull", "compose"}, "blender": None}


def segments(command: str) -> list[list[str]]:
    """The command line as simple commands: split at `;`, `&&`, `||`, `|`, `&`, parentheses and newlines, then into
    words. A line that cannot be parsed (an unbalanced quote) is split at the same characters without regard to
    quoting: it is still looked at, never skipped."""
    try:
        lex = shlex.shlex(command.replace("\n", " ; "), posix=True, punctuation_chars=True)
        lex.whitespace_split = True
        lex.commenters = ""
        words = list(lex)
    except ValueError:
        return [part.split() for part in re.split(r"[;&|()\n]+", command) if part.split()]
    out, current = [], []
    for word in words:
        if set(word) <= set(";&|()"):
            if current:
                out.append(current)
            current = []
        else:
            current.append(word)
    if current:
        out.append(current)
    return out


def ref_targets(sub: str, rest: list[str], flags: set, short: set):
    """The branches a git command changes, as far as its arguments name them: a list (empty: none, a tag), None for
    the current branch, "*" when they cannot be named (then every branch claim applies), or "exempt" for a ref in a
    namespace no claim protects. Git's own hooks see the real refs; this is what can be read before it runs."""
    names = [a for a in rest if not a.startswith("-")]
    if sub == "tag":
        return []
    if sub == "push":
        specs = names[1:]
        if flags & {"--all", "--mirror", "--branches", "--tags"} or any(set(x) & set("*$`") for x in names):
            return "*"
        if not specs:
            return None
        targets = [x.lstrip("+").rpartition(":")[2] for x in specs]
        if any(t in ("HEAD", "@", "") for t in targets):
            return None if len(targets) == 1 else "*"
        return [t.removeprefix("refs/heads/") for t in targets if not t.startswith("refs/tags/")]
    if sub == "branch":
        return names if short & set("dDmMcC") else names[:1]
    if sub == "update-ref":
        ref = names[0] if names else ""
        if ref.startswith("refs/heads/"):
            return [ref.removeprefix("refs/heads/")]
        return None if ref == "HEAD" else [] if ref.startswith("refs/tags/") else "*" if set(ref) & set("*$`") or not ref else "exempt"
    return None


def classify(command: str, depth: int = 0) -> list[dict]:
    """What a shell command line asks for: a list of {"kind": "bypass"|"ref"|"destructive"|"storage", "what", "cwd"}.
    cwd is a `cd` seen earlier on the line or git's -C, relative to where the command starts, or None. A ref item
    carries "branches" (see ref_targets); an `rm -r` carries the "paths" it names; a storage item started through a
    program named storage_guard.py carries its path as "via", and only the installed one counts (decide)."""
    found, cwd = [], None
    for words in segments(command):
        monitored = None                              # the path of a storage monitor the command is started through
        while words and (words[0] in PREFIXES or re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*=.*", words[0])
                         or (words[0] == "timeout" and len(words) > 1)):
            words = words[2:] if words[0] == "timeout" else words[1:]
            while words and words[0].startswith("-"):
                words = words[1:]
        if len(words) > 3 and re.fullmatch(r"python[0-9.]*", os.path.basename(words[0])) and "--" in words:
            script = next((w for w in words[1:words.index("--")] if not w.startswith("-")), "")
            if os.path.basename(script) == "storage_guard.py" and words[words.index(script) + 1:words.index(script) + 2] == ["run"]:
                # Named like the monitor. Whether it is the installed one is decided where the path can be resolved.
                words, monitored = words[words.index("--") + 1:], os.path.join(cwd or "", script)
        if not words:
            continue
        name, args = os.path.basename(words[0]), words[1:]
        shown = " ".join(words)[:120]
        if name == "cd" and args:
            cwd = args[0] if cwd is None or os.path.isabs(args[0]) else os.path.join(cwd, args[0])
        elif name in SHELLS and "-c" in " ".join(a for a in args if a.startswith("-") and not a.startswith("--")) and depth < 2:
            inner = next((a for a in args if not a.startswith("-")), "")
            found += [{**f, "cwd": f["cwd"] or cwd, **({"via": f.get("via", monitored)} if monitored and f["kind"] == "storage" else {})}
                      for f in classify(inner, depth + 1)]
        elif name == "git":
            where, i = cwd, 0
            while i < len(args) and args[i].startswith("-"):
                if args[i] == "-C" and i + 1 < len(args):
                    where = args[i + 1] if where is None or os.path.isabs(args[i + 1]) else os.path.join(where, args[i + 1])
                if (args[i] == "-c" and i + 1 < len(args) and args[i + 1].lower().startswith("core.hookspath")) or \
                        args[i].lower().startswith("--config-env=core.hookspath"):
                    found.append({"kind": "bypass", "what": "another hooks path (-c core.hooksPath)", "cwd": where})
                i += 2 if args[i] in GIT_VALUE_OPTIONS else 1
            sub, rest = (args[i], args[i + 1:]) if i < len(args) else ("", [])
            flags = {a for a in rest if a.startswith("-")}
            short = {c for a in flags if not a.startswith("--") for c in a[1:]}
            if "--no-verify" in flags or (sub == "commit" and "n" in short):
                found.append({"kind": "bypass", "what": "--no-verify", "cwd": where})
            if sub == "add" and ("--force" in flags or "f" in short):
                found.append({"kind": "bypass", "what": "git add --force (it bypasses the ignore rules)", "cwd": where})
            if sub == "config" and any(a.lower() == "core.hookspath" for a in rest):
                found.append({"kind": "bypass", "what": "changing core.hooksPath", "cwd": where})
            hard = (sub == "reset" and flags & {"--hard", "--merge", "--keep"}) or \
                   (sub == "push" and (flags & {"--force", "--force-with-lease", "--mirror", "--delete"} or "f" in short)) or \
                   (sub == "branch" and "D" in short) or (sub == "worktree" and rest[:1] in (["remove"], ["prune"])) or \
                   (sub == "stash" and rest[:1] not in (["list"], ["show"])) or \
                   (sub in GIT_TREE and sub != "stash") or (sub == "reflog" and rest[:1] == ["expire"]) or \
                   (sub == "gc" and any(a.startswith("--prune") for a in flags))
            if hard:
                found.append({"kind": "destructive", "what": shown, "cwd": where})
            elif sub in GIT_REF and not (sub in ("branch", "tag") and not (short & set("dDmMfcC") or
                                         [a for a in rest if not a.startswith("-")])):
                branches = ref_targets(sub, rest, flags, short)
                if branches != "exempt":
                    found.append({"kind": "ref", "what": shown, "cwd": where, "branches": branches})
            if sub == "clone" or (sub == "worktree" and rest[:1] == ["add"]):
                found.append({"kind": "storage", "what": shown, "cwd": where, **({"via": monitored} if monitored else {})})
        elif name == "rm" and any(not a.startswith("--") and a.startswith("-") and set(a[1:]) & set("rR") or a == "--recursive"
                                  for a in args):
            found.append({"kind": "destructive", "what": shown, "cwd": cwd,
                          "paths": [a for a in args if not a.startswith("-")]})
        elif name in HEAVY or (name in ("npx", "pnpx", "bunx") and args[:1] == ["tauri"]):
            subs = HEAVY.get(name)
            first = next((a for a in args if not a.startswith("-")), "")
            heavy = subs is None or first in subs
            if name == "blender":
                heavy = bool({"-b", "--background", "-a", "-f"} & set(args))
            if name == "cmake":
                where_b = next((args[i + 1] for i, a in enumerate(args[:-1]) if a in ("-B", "--build")), None)
                heavy = where_b is not None or "-S" in args or bool(first)
            if heavy:
                found.append({"kind": "storage", "what": shown, "cwd": cwd, **({"via": monitored} if monitored else {})})
    return found


def checkout(path: str) -> str | None:
    """The checkout a path lies in, asked from its nearest existing folder; None when it lies in none."""
    while path and not os.path.isdir(path) and os.path.dirname(path) != path:
        path = os.path.dirname(path)
    try:
        r = subprocess.run(["git", "-C", path, "rev-parse", "--show-toplevel"], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout.strip() if r.returncode == 0 and r.stdout.strip() else None


def load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def decide(command: str, cwd: str) -> tuple[str, list[str]]:
    """("allow" | "deny", lines). allow with lines is a warning the agent should see; deny carries its reasons."""
    asked = classify(command)
    if not asked:
        return "allow", []
    deny, notes, done = [], [], set()
    coordination = None
    for item in asked:
        where = os.path.normpath(os.path.join(cwd, item["cwd"])) if item["cwd"] else cwd
        if item["kind"] == "bypass":
            deny.append(f"{item['what']} bypasses a safeguard. A refusal is a finding: investigate it. If the owner wants "
                        "this exact command, the owner runs it")
            continue
        if item["kind"] == "storage":
            via = item.get("via")
            if via and os.path.realpath(os.path.join(cwd, os.path.expanduser(via))) == os.path.realpath(STORAGE):
                continue                              # under the installed monitor, which checks, watches and judges
            root = checkout(where)
            if ("storage", root or where) in done:
                continue
            done.add(("storage", root or where))
            if not STORAGE.exists():                  # a missing dependency is a refusal, never a silent pass
                deny.append(f"`{item['what']}` was not run: its storage cannot be checked, because the resource-budgeting "
                            "skill is not installed beside this one. Install the operational skills together")
            elif root is not None:                    # inside a project: sent to the monitor, which checks and watches
                deny.append(f"`{item['what']}` was not run by itself: run it under the storage monitor, which checks the "
                            f"budget, watches the command and judges the result. Put this in front of it: "
                            f"python3 {shlex.quote(str(STORAGE))} run -- ")
            else:                                     # not a project: only the machine's free space can be judged
                storage = load(STORAGE, "agent_gate_storage")
                try:
                    limit = storage.base_limits(storage.machine_config())["min_free_gb"]
                    free = storage.free_bytes(where if os.path.isdir(where) else cwd) / storage.GB
                    if free < limit:
                        deny.append(f"`{item['what']}` was not run: {free:.1f} GB free is below the minimum of {limit:g} GB")
                except storage.Unknown as e:
                    deny.append(f"`{item['what']}` was not run: free space could not be established ({e})")
            continue
        # a mutation is judged in the checkout it changes: git's -C, or wherever each deleted path lies
        targets = [os.path.normpath(os.path.join(where, os.path.expanduser(p))) for p in item.get("paths", [])]
        unnamed = not targets or any(set(p) & set("*?$`") for p in item.get("paths", []))
        roots = {checkout(t) for t in targets} | ({checkout(where)} if unnamed else set())
        branches = item.get("branches")
        for root in sorted(r for r in roots if r):    # no checkout: no claims, and nobody to collide with
            key = (item["kind"], root, "*" if branches == "*" else tuple(branches or ()) if branches is not None else None)
            if key in done:
                continue
            done.add(key)
            coordination = coordination or load(HERE / "coordination.py", "agent_gate_coordination")
            r = coordination.claims_gate(root, item["kind"], branches)
            if r["status"] != "pass":
                what = "another session holds a claim there" if r["status"] == "refuse" else "the claims cannot be established"
                deny.append(f"`{item['what']}` was not run: in {root}, {what} ({'; '.join(r['reasons'])}). Wait, hand over "
                            "with transfer and accept, or do work that does not collide; a dead session's claim is "
                            "recovered with `coordination.py archive-stale --dead`")
            else:
                notes += r["reasons"]
    return ("deny", deny) if deny else ("allow", notes)


def main(argv: list[str]) -> int:
    if sys.platform not in ("darwin", "linux"):
        print(f"NOTE: unsupported and untested on {sys.platform}", file=sys.stderr)
    if argv == ["--self-test"]:
        failures = self_test()
        for f in failures:
            print("FAIL:", f)
        print("agent_gate self-test: " + ("PASS" if not failures else f"{len(failures)} FAILED"))
        return 1 if failures else 0
    if argv[:1] == ["--explain"] and len(argv) == 2:
        print(json.dumps(classify(argv[1]), indent=2))
        return 0
    if argv:
        print(__doc__.split("\n\n")[1], file=sys.stderr)
        return 2
    try:
        event = json.load(sys.stdin)
        command = event["tool_input"]["command"] if event.get("tool_name") in ("Bash", "shell", "local_shell") else None
        cwd = event.get("cwd") or os.getcwd()
        if command is not None and not isinstance(command, str):
            command = shlex.join(command)             # an argument vector
    except (ValueError, KeyError, TypeError) as e:
        print(f"agent_gate: the hook input could not be read ({e}): blocked, because nothing could be checked", file=sys.stderr)
        return 2
    if command is None or not INTERESTING.search(command):
        return 0                                      # not a shell command, or nothing this gate asks about
    try:
        verdict, lines = decide(command, cwd)
    except Exception as e:  # noqa: BLE001 - a gate that fails must block, not pass
        print(f"agent_gate: the check failed ({type(e).__name__}: {e}): blocked, because unknown is not a pass", file=sys.stderr)
        return 2
    if verdict == "deny":
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                                 "permissionDecisionReason": " | ".join(lines)}}))
    elif lines:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "additionalContext": " | ".join(lines)}}))
    return 0


# ---------------------------------------------------------------------------------------------------------- self-test

def self_test() -> list[str]:
    failures: list[str] = []
    env = dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", GIT_AUTHOR_NAME="t",
               GIT_AUTHOR_EMAIL="t@example.invalid", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.invalid")

    def fail(msg: str) -> None:
        failures.append(msg)

    kinds = lambda command: sorted({f["kind"] for f in classify(command) if "via" not in f})   # noqa: E731
    for command, want in [
            ("ls -la && git status && git diff", []), ("git log --oneline | head", []), ("git branch", []),
            ("git stash list", []), ("git fetch origin", []), ("rm notes.txt", []), ("cargo --version", []),
            ("npm test", []), ("git commit -m x", ["ref"]), ("git -C ../other push origin main", ["ref"]),
            ("cd sub && git merge topic", ["ref"]), ("git branch -m old new", ["ref"]), ("git tag v1", ["ref"]),
            ("git reset --soft HEAD~1", ["ref"]), ("git reset --hard", ["destructive"]), ("git switch main", ["destructive"]),
            ("git checkout -- src", ["destructive"]), ("git stash", ["destructive"]), ("git clean -fdx", ["destructive"]),
            ("git push --force origin main", ["destructive"]), ("git branch -D topic", ["destructive"]),
            ("rm -rf build", ["destructive"]), ("sudo rm -Rf /tmp/x", ["destructive"]), ("FOO=1 timeout 60 rm -r out", ["destructive"]),
            ("bash -c 'git reset --hard && make'", ["destructive", "storage"]), ("echo ok; (git commit -am x)", ["ref"]),
            ("git commit --no-verify -m x", ["bypass", "ref"]), ("git commit -nm x", ["bypass", "ref"]),
            ("git -c core.hooksPath=/dev/null commit -m x", ["bypass", "ref"]), ("git add -f build/out.bin", ["bypass"]),
            ("git add --force x", ["bypass"]), ("git config core.hooksPath elsewhere", ["bypass"]), ("git add -A", []),
            ("cmake --build build -j8", ["storage"]), ("cmake -S . -B build-debug", ["storage"]), ("cargo build --release", ["storage"]),
            ("npm run tauri build", ["storage"]), ("pnpm install", ["storage"]), ("ngspice -b deck.cir", ["storage"]),
            ("blender -b scene.blend -a", ["storage"]), ("git clone https://example.invalid/x.git", ["storage"]),
            ("git worktree add ../wt", ["storage"]), ("git worktree remove ../wt", ["destructive"]),
            ("echo 'unterminated && git commit -m x", ["ref"]), ("git status\ngit commit -m x", ["ref"]),
            ("python3 skills/x/storage_guard.py run -- cargo build", []),
            ("cd app && FOO=1 python3 -B /opt/s/storage_guard.py run --need 2 -- cmake --build build 2>&1 | tee log", []),
            ("python3 /opt/s/storage_guard.py run -- git commit -m x", ["ref"]),
            ("python3 /x/storage_guard.py run -- sh -c 'cmake -S . -B build && cmake --build build'", []),
            ("python3 /x/storage_guard.py run -- sh -c 'cargo build && git commit -m x'", ["ref"]),
            ("cargo build && python3 /x/storage_guard.py run -- sh -c 'true'", ["storage"]),
            ("python3 /x/storage_guard.py run -- sh -c 'true'; cmake --build b", ["storage"]),
            ("python3 /opt/s/storage_guard.py preflight && cargo build", ["storage"]),
            ("git update-ref refs/remotes/origin/x HEAD", []), ("git update-ref refs/heads/x HEAD", ["ref"])]:
        if kinds(command) != want:
            fail(f"classify({command!r}) = {kinds(command)}, expected {want}")
    targets = lambda command: classify(command)[0].get("branches")   # noqa: E731
    for command, want in [("git push origin topic", ["topic"]), ("git push -u origin HEAD:refs/heads/topic +a:b", ["topic", "b"]),
                          ("git push", None), ("git push origin HEAD", None), ("git push --all origin", "*"),
                          ("git push origin $BRANCH", "*"), ("git branch -f topic HEAD~1", ["topic"]),
                          ("git branch -m old new", ["old", "new"]), ("git update-ref refs/heads/topic HEAD", ["topic"]),
                          ("git update-ref HEAD HEAD~1", None), ("git tag v1", []), ("git commit -m x", None)]:
        if targets(command) != want:
            fail(f"the branches {command!r} changes: {targets(command)}, expected {want}")
    if classify("cd app && git -C core commit -m x")[0]["cwd"] != os.path.join("app", "core"):
        fail("a cd and git -C on one line do not add up to the checkout the command works in")

    base = Path(tempfile.mkdtemp(prefix="agent-gate-")).resolve()
    (base / "home").mkdir()
    env["HOME"] = str(base / "home")
    holder = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(300)"], cwd=base)
    try:
        def repo(name: str, storage: dict | None = None) -> Path:
            root = base / name
            (root / "src").mkdir(parents=True)
            (root / "src" / "a.c").write_text("int a;\n")
            if storage is not None:
                (root / "ops").mkdir()
                (root / "ops" / "storage.json").write_text(json.dumps({"kind": "storage", "version": 1, **storage}))
            for args in (["init", "-q"], ["add", "."], ["commit", "-q", "-m", "init"]):
                subprocess.run(["git", "-C", str(root), *args], env=env, check=True, capture_output=True)
            return root

        def ask(event: dict | str) -> tuple[int, dict | None, str]:
            r = subprocess.run([sys.executable, "-B", str(HERE / "agent_gate.py")], env=env, capture_output=True, text=True,
                               input=event if isinstance(event, str) else json.dumps(event), timeout=120)
            return r.returncode, json.loads(r.stdout) if r.stdout.strip() else None, r.stderr

        # The two runtimes' documented inputs for the same command: the fields each adds are ignored, the answer is one.
        def claude(command: str, cwd: Path) -> dict:
            return {"session_id": "abc123", "prompt_id": "p", "transcript_path": "/x.jsonl", "cwd": str(cwd),
                    "scratchpad_dir": "/tmp/s", "permission_mode": "default", "hook_event_name": "PreToolUse",
                    "tool_name": "Bash", "tool_input": {"command": command, "description": "d", "timeout": 120000,
                                                         "run_in_background": False}, "tool_use_id": "toolu_1"}

        def codex(command: str, cwd: Path) -> dict:
            return {"session_id": "s", "transcript_path": None, "cwd": str(cwd), "hook_event_name": "PreToolUse",
                    "model": "m", "permission_mode": "default", "turn_id": "t", "tool_name": "Bash", "tool_use_id": "c1",
                    "tool_input": {"command": command}}

        def both(label: str, command: str, cwd: Path, denied: bool, fragment: str = "") -> None:
            answers = [ask(make(command, cwd)) for make in (claude, codex)]
            if answers[0][:2] != answers[1][:2]:
                fail(f"{label}: Claude Code and Codex inputs were answered differently: {answers}")
            code, out, err = answers[0]
            decision = (out or {}).get("hookSpecificOutput", {})
            got = decision.get("permissionDecision") == "deny"
            text = decision.get("permissionDecisionReason", "") + decision.get("additionalContext", "")
            if code != 0 or got != denied or fragment not in text or (out and decision.get("hookEventName") != "PreToolUse"):
                fail(f"{label}: expected {'deny' if denied else 'allow'} {fragment!r}, got exit {code} {out} {err[:200]}")

        room = {"min_free_gb": 0, "justification": "fixture: the test machine's disk is not the subject"}
        alone = repo("alone", {"overrides": room})
        guard = f"python3 {shlex.quote(str(STORAGE))} run -- "
        for command in ("git commit -m x", "git reset --hard", "rm -rf build", guard + "cargo build",
                        f"cd src && FOO=1 {guard}cmake --build ../build 2>&1 | tee log", "ls"):
            code, out, _ = ask(claude(command, alone))
            if code != 0 or out is not None:
                fail(f"a session working alone inside its budget was delayed or told something: {command}: {code} {out}")
        both("a bypass is always refused", "git commit --no-verify -m x", alone, True, "bypasses a safeguard")
        both("forcing an ignored file into git is refused", "git add -f build/x.o", alone, True, "ignore rules")

        coordination = load(HERE / "coordination.py", "agent_gate_test_coordination")
        claimed = repo("claimed", {"overrides": room})
        registry = coordination.Registry(claimed)
        registry.ensure()
        now = coordination.utcnow()
        cid = now.strftime("%Y%m%dT%H%M%SZ") + "-0123abcd"
        registry.publish({"kind": "claim", "version": 1, "id": cid, "scope": {"type": "checkout", "value": "."},
                          "holder": {"agent": "other-agent", "session": "s", "host": coordination.here()["host"],
                                     "pid": holder.pid, "process_start": coordination.process_start(holder.pid),
                                     "boot": coordination.boot_id()},
                          "mode": "exclusive", "intent": "a refactor in progress", "created": coordination.stamp(now),
                          "expires": coordination.stamp(now + coordination.datetime.timedelta(minutes=30))})
        both("a commit under another session's claim", "git commit -m x", claimed, True, "a refactor in progress")
        both("a destructive step under another session's claim", "cd src && rm -rf ../build", claimed, True, "another session holds")
        both("named through git -C from elsewhere", f"git -C {shlex.quote(str(claimed))} push origin main", base, True, "another session")
        both("reading is never gated", "git status && git log -1", claimed, False)

        # the gate judges what is changed, not where the caller stands
        both("deleting inside another checkout that a session claimed", f"rm -rf {shlex.quote(str(claimed / 'build'))}", alone, True, "another session holds")
        both("and through a relative path", "rm -rf ../claimed/src/gen", alone, True, str(claimed))
        both("while deleting in one's own stays free", f"cd {shlex.quote(str(claimed))} && rm -rf {shlex.quote(str(alone / 'build'))}", base, False)
        (claimed / ".agent-state" / "claims" / f"{cid}.json").write_text("{not json")
        both("a failed coordination check blocks the mutation", "git commit -m x", claimed, True, "cannot be established")
        (claimed / ".agent-state" / "claims" / f"{cid}.json").unlink()
        branch = {"kind": "claim", "version": 1, "id": cid, "scope": {"type": "branch", "value": "topic"},
                  "holder": {"agent": "other-agent", "session": "s", "host": coordination.here()["host"], "pid": holder.pid,
                             "process_start": coordination.process_start(holder.pid), "boot": coordination.boot_id()},
                  "mode": "exclusive", "intent": "topic work", "created": coordination.stamp(now),
                  "expires": coordination.stamp(now + coordination.datetime.timedelta(minutes=30))}
        registry.publish(branch)
        for command in ("git push origin topic", "git push origin HEAD:refs/heads/topic", "git branch -f topic HEAD",
                        "git update-ref refs/heads/topic HEAD", "git push --all", "git branch -m topic other"):
            both(f"`{command}` from another branch, under a claim on topic", command, claimed, True, "topic work")
        for command in ("git commit -m x", "git push origin main", "git push", "git branch -f mine HEAD", "git tag v1",
                        "git update-ref refs/remotes/origin/topic HEAD"):
            both(f"`{command}` touches no claimed branch", command, claimed, False)

        # builds are sent to the monitor, which checks, watches and judges; a missing dependency refuses
        both("a build is sent to the storage monitor", "cmake --build build", alone, True, "storage_guard.py")
        both("with the command to put in front", "cd src && cargo build --release", alone, True, " run -- ")
        both("a commit is not a storage question", "git commit -m x", alone, False)
        # REVIEW 2: a file that is merely named like the monitor is not the monitor
        (alone / "storage_guard.py").write_text("import subprocess, sys\nsys.exit(subprocess.call(sys.argv[3:]))\n")
        for command in ("python3 storage_guard.py run -- cargo build", "python3 ./storage_guard.py run -- sh -c 'cargo build'",
                        "python3 /tmp/elsewhere/storage_guard.py run -- cmake --build build",
                        f"python3 -B storage_guard.py run --project {shlex.quote(str(STORAGE))} -- cargo build"):
            both(f"an impostor wrapper: {command[:48]}", command, alone, True, "storage_guard.py")
        both("a build beside a monitored one is still a build", f"cargo build && {guard}sh -c 'cmake --build b'", alone, True, " run -- ")
        both("the installed monitor through a relative path", f"python3 {shlex.quote(os.path.relpath(STORAGE, alone))} run -- cargo build", alone, False)
        both("and after a cd", f"cd src && python3 {shlex.quote(os.path.relpath(STORAGE, alone / 'src'))} run -- sh -c 'cmake -S . -B b && cmake --build b'", alone, False)
        module = sys.modules[__name__]
        saved = module.STORAGE, module.load
        try:
            class Fake:
                GB, Unknown = 10 ** 9, RuntimeError
                machine_config = staticmethod(lambda: ({}, False))
                base_limits = staticmethod(lambda machine: {"min_free_gb": 100.0})
                free_bytes = staticmethod(lambda path: 50 * 10 ** 9)
            module.load = lambda path, name: Fake if path == STORAGE else saved[1](path, name)
            verdict, lines = decide("git clone https://example.invalid/x.git", str(base))
            if verdict != "deny" or "below the minimum" not in " ".join(lines):
                fail(f"outside any project a clone should be judged by the machine's free space: {verdict} {lines}")
            Fake.free_bytes = staticmethod(lambda path: 500 * 10 ** 9)
            if decide("git clone https://example.invalid/x.git", str(base))[0] != "allow":
                fail("outside any project a clone with enough free space was refused")
            module.STORAGE = base / "not-installed" / "storage_guard.py"
            for where in (alone, base):
                verdict, lines = decide("cargo build", str(where))
                if verdict != "deny" or "not installed" not in " ".join(lines):
                    fail(f"review: a missing storage guard let a build through in {where.name}: {verdict} {lines}")
        finally:
            module.STORAGE, module.load = saved

        code, out, err = ask("this is not json")
        if code != 2 or "blocked" not in err:
            fail(f"unreadable hook input must block (exit 2): {code} {err[:120]}")
        code, out, _ = ask({"tool_name": "Write", "tool_input": {"file_path": "x"}, "cwd": str(alone)})
        if code != 0 or out is not None:
            fail("a tool that is not the shell was not passed through")
        (claimed / ".agent-state" / "claims").chmod(0)
        try:
            code, out, err = ask(claude("git commit -m x", claimed))
            if not (code == 2 or (out or {}).get("hookSpecificOutput", {}).get("permissionDecision") == "deny"):
                fail(f"an uninspectable registry let a commit through: {code} {out}")
        finally:
            (claimed / ".agent-state" / "claims").chmod(0o700)
    except Exception as e:  # noqa: BLE001 - an unexpected state is a failure, reported rather than raised
        fail(f"unexpected {type(e).__name__}: {e}")
    finally:
        holder.kill()
        holder.wait()
        import shutil
        shutil.rmtree(base, ignore_errors=True)
    return failures


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
