#!/usr/bin/env python3
"""One command gate for coding agents: the `PreToolUse` hook of Claude Code and of Codex, which share its contract.

    agent_gate.py                      reads the hook's JSON on standard input, and answers on standard output
    agent_gate.py --explain COMMAND    what the gate would ask about a shell command, as JSON; nothing is checked
    agent_gate.py --self-test

It is called before a shell command runs, sees the command line, and asks the tools the skills already have:

| The command | Asked | Refused when |
|---|---|---|
| commits, merges, rebases, pushes, ref updates | `coordination.py`'s claims gate | another session's claim covers the checkout or branch, or the claims cannot be read |
| rewrites the working tree or deletes (`reset --hard`, `switch`, `checkout`, `stash`, `clean`, `rm -r`, a forced push) | the same, for a destructive step | another session holds any claim in the checkout |
| builds, installs, simulates, renders, clones | `storage_guard.py`'s preflight | a storage budget is or would be exceeded, or cannot be established |
| bypasses a safeguard (`--no-verify`, another hooks path, `git add -f`) | nothing | always: these are the owner's to run |

A session working alone, inside its budgets, is never delayed and never asked anything: the gate then prints nothing.
A refusal is the documented `permissionDecision: "deny"` with its reason, which both runtimes show to the agent. If
the gate itself fails on a command it would have checked, it exits 2, which both treat as a block: never a pass.

What it cannot see: a command inside a script, a Makefile, an alias or an `eval`; a tool that is not the shell; a
terminal the agent does not run. It reads the command line, so it is a seat belt for cooperating agents and not a
sandbox. The storage check needs the `resource-budgeting` skill installed beside this one; without it that check is
skipped and said so. Standard library only.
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


def classify(command: str, depth: int = 0) -> list[dict]:
    """What a shell command line asks for: a list of {"kind": "bypass"|"ref"|"destructive"|"storage", "what", "cwd"}.
    cwd is a `cd` seen earlier on the line or git's -C, relative to where the command starts, or None."""
    found, cwd = [], None
    for words in segments(command):
        while words and (words[0] in PREFIXES or re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*=.*", words[0])
                         or (words[0] == "timeout" and len(words) > 1)):
            words = words[2:] if words[0] == "timeout" else words[1:]
            while words and words[0].startswith("-"):
                words = words[1:]
        if not words:
            continue
        name, args = os.path.basename(words[0]), words[1:]
        shown = " ".join(words)[:120]
        if name == "cd" and args:
            cwd = args[0] if cwd is None or os.path.isabs(args[0]) else os.path.join(cwd, args[0])
        elif name in SHELLS and "-c" in " ".join(a for a in args if a.startswith("-") and not a.startswith("--")) and depth < 2:
            inner = next((a for a in args if not a.startswith("-")), "")
            found += [{**f, "cwd": f["cwd"] or cwd} for f in classify(inner, depth + 1)]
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
            elif sub in GIT_REF and not (sub in ("branch", "tag") and not (short & set("dDmMfc") or
                                         [a for a in rest if not a.startswith("-")])):
                found.append({"kind": "ref", "what": shown, "cwd": where})
            if sub == "clone" or (sub == "worktree" and rest[:1] == ["add"]):
                found.append({"kind": "storage", "what": shown, "cwd": where})
        elif name == "rm" and any(not a.startswith("--") and a.startswith("-") and set(a[1:]) & set("rR") or a == "--recursive"
                                  for a in args):
            found.append({"kind": "destructive", "what": shown, "cwd": cwd})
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
                found.append({"kind": "storage", "what": shown, "cwd": cwd})
    return found


def checkout(path: str) -> str | None:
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
    coordination = storage = None
    for item in asked:
        where = os.path.normpath(os.path.join(cwd, item["cwd"])) if item["cwd"] else cwd
        if item["kind"] == "bypass":
            deny.append(f"{item['what']} bypasses a safeguard. A refusal is a finding: investigate it. If the owner wants "
                        "this exact command, the owner runs it")
            continue
        root = checkout(where) if os.path.isdir(where) else None
        kind = "storage" if item["kind"] == "storage" else item["kind"]
        if (kind, root or where) in done:
            continue
        done.add((kind, root or where))
        if kind in ("ref", "destructive"):
            if root is None:
                continue                              # no checkout, so no claims and nobody to collide with
            coordination = coordination or load(HERE / "coordination.py", "agent_gate_coordination")
            r = coordination.claims_gate(root, kind)
            if r["status"] != "pass":
                what = "another session holds a claim here" if r["status"] == "refuse" else "the claims cannot be established"
                deny.append(f"`{item['what']}` was not run: {what} ({'; '.join(r['reasons'])}). Wait, hand over with "
                            "transfer and accept, or do work that does not collide; a dead session's claim is recovered "
                            "with `coordination.py archive-stale --dead`")
            else:
                notes += r["reasons"]
        elif not STORAGE.exists():
            notes.append("storage budgets were not checked: the resource-budgeting skill is not installed beside this one")
        else:
            storage = storage or load(STORAGE, "agent_gate_storage")
            if root is None:                          # not a project: only the machine's free space can be judged
                try:
                    limit = float(storage.machine_config().get("min_free_gb", storage.DEFAULTS["min_free_gb"]))
                    free = storage.free_bytes(where if os.path.isdir(where) else cwd) / storage.GB
                    if free < limit:
                        deny.append(f"`{item['what']}` was not run: {free:.1f} GB free is below the minimum of {limit:g} GB")
                except storage.Unknown as e:
                    deny.append(f"`{item['what']}` was not run: free space could not be established ({e})")
                continue
            r = storage.preflight(root, cached=True)
            if r["verdict"] in ("refuse", "unknown"):
                deny.append(f"`{item['what']}` was not run: storage {r['verdict']} for {r['project']} "
                            f"({'; '.join(r['reasons'])}). Free space with `storage_guard.py clean` and `scan`; exceeding "
                            "a budget needs the owner's justified override in ops/storage.json, committed")
            elif r["verdict"] == "warn":
                notes += [f"storage warning for {r['project']}: {line}" for line in r["reasons"]]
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

    kinds = lambda command: sorted({f["kind"] for f in classify(command)})   # noqa: E731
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
            ("echo 'unterminated && git commit -m x", ["ref"]), ("git status\ngit commit -m x", ["ref"])]:
        if kinds(command) != want:
            fail(f"classify({command!r}) = {kinds(command)}, expected {want}")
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
        for command in ("git commit -m x", "git reset --hard", "rm -rf build", "cargo build", "ls"):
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
        (claimed / ".agent-state" / "claims" / f"{cid}.json").write_text("{not json")
        both("a failed coordination check blocks the mutation", "git commit -m x", claimed, True, "cannot be established")

        full = repo("full", {"overrides": {**room, "project_gb": 0.000001}})
        both("a build over the project's budget", "cmake --build build", full, True, "over its audio-plugin budget")
        both("but a commit there is not a storage question", "git commit -m x", full, False)
        broken = repo("broken", {"overrides": {"project_gb": 99}})
        both("an override without a justification is unknown, so refused", "cargo build", broken, True, "justification")
        tight = repo("tight", {"overrides": {"min_free_gb": 10 ** 9, "justification": "fixture: more than any disk has"}})
        both("too little free space", "npm install", tight, True, "below the minimum")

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
