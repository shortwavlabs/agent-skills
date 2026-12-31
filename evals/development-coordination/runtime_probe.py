#!/usr/bin/env python3
"""Read-only, privacy-preserving probe for issue 83 (RFC 0001, document 13): how this command's session resolves.

    python3 evals/development-coordination/runtime_probe.py [--tool installed|PATH]

Run it as an ordinary command from each agent session or thread to compare. It prints JSON with no process ID, path,
argument, environment value or free text: booleans, depths, cause codes from a fixed list, and tags. A tag is an
HMAC-SHA256 under a random salt kept only on this machine (~/.local/state/agent-skills-probe/salt, mode 0600, created on
the first run), truncated to 12 hex digits: equal tags mean the same thing (the same runtime process, the same thread,
the same holder) on this machine, and nothing can be recovered from them without the salt. Keep the salt private; delete
it after the qualification to make earlier tags uncomparable. Nothing else is written: no registry, no claim, no
bytecode. --tool installed judges with the installed development-coordination; the default, this repository's.
"""
import hashlib
import hmac
import importlib.util
import json
import os
import secrets
import sys
from pathlib import Path

sys.dont_write_bytecode = True
CAUSES = {"missing-runtime-identity", "inherited-runtime-marker", "missing-process-evidence", "short-lived-process",
          "ambiguous-session-identity", "unsupported-runtime-topology", "not-holder"}


def load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def salt() -> bytes:
    folder = Path.home() / ".local" / "state" / "agent-skills-probe"
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    f = folder / "salt"
    try:
        fd = os.open(f, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o600)
        with os.fdopen(fd, "w") as fh:
            fh.write(secrets.token_hex(32))
    except FileExistsError:
        pass
    return bytes.fromhex(f.read_text().strip())


def main(argv: list[str]) -> int:
    repo_tool = Path(__file__).resolve().parents[2] / "skills/development-coordination/scripts/coordination.py"
    choice = argv[argv.index("--tool") + 1] if "--tool" in argv else None
    given = (Path.home() / ".agents/skills/development-coordination/scripts/coordination.py" if choice == "installed"
             else Path(choice) if choice else repo_tool)
    key = salt()

    def tag(kind: str, *parts) -> str:
        msg = json.dumps([kind, *[p.decode("latin-1") if isinstance(p, bytes) else p for p in parts]]).encode()
        return hmac.new(key, msg, hashlib.sha256).hexdigest()[:12]

    r = load(repo_tool, "coordination_probe_helpers")             # exact environment reads, wrapper detection
    t = r if given.resolve() == repo_tool else load(given, "coordination_probe_tool")
    table = r.process_table()
    chain = r.ancestry(os.getpid(), table)
    value = os.fsencode(os.environ["CODEX_THREAD_ID"]) if "CODEX_THREAD_ID" in os.environ else None
    rows = []
    for depth, pid in enumerate(chain[:10]):
        env = r.process_environment(pid)
        rows.append({"depth": depth, "terminal": table[pid][1] not in r.NO_TTY, "session_leader": "s" in table[pid][3][1:],
                     "wrapper": bool(r.WRAPPER.match(table[pid][2])), "environment_readable": env is not None,
                     "carries_this_thread_id": bool(env and value is not None and env.get("CODEX_THREAD_ID") == value)})
    anchor = r.session_process(chain, table)
    try:
        me = t.caller_identity(None, (), table)
        decision = {"resolved": bool(me.get("pid")), "thread_bound": bool(me.get("runtime")),
                    "cause": me.get("cause") if me.get("cause") in CAUSES else ("other" if me.get("cause") else None),
                    "holder_tag": tag("holder", me["pid"], me["start"], me.get("runtime")) if me.get("pid") else None,
                    "holder_depth": chain.index(me["pid"]) if me.get("pid") in chain else None}
    except Exception as e:                                         # noqa: BLE001 - reported by kind only, no text
        decision = {"resolved": False, "error": type(e).__name__}
    start = r.process_start(anchor) if anchor else None
    print(json.dumps({
        "probe": 2,
        "tool": "repository" if given.resolve() == repo_tool else ("installed" if choice == "installed" else "other"),
        "platform": sys.platform,
        "markers": {m: m in os.environ for m in ("CODEX_THREAD_ID", "CODEX_SESSION_ID", "CODEX_TOOL_CALL_ID",
                                                  "CLAUDECODE")},
        "ancestors": rows,
        "anchor_depth": chain.index(anchor) if anchor in chain else None,
        "anchor_tag": tag("anchor", anchor, start) if anchor and start else None,
        "thread_tag": tag("thread", value) if value is not None else None,
        "decision": decision,
    }, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
