#!/usr/bin/env python3
"""Read-only probe for issue 83 (RFC 0001, document 13): how a coordination.py resolves this command's session.

    python3 evals/development-coordination/runtime_probe.py [PATH/TO/coordination.py]

Run it as an ordinary command from each agent session to compare (for Codex, from two threads of one runtime). It
prints sanitized JSON: for each ancestor of this command, whether it has a terminal, leads a session or is a `sh -c`
wrapper; whether a runtime thread marker is set (never its value); and the holder the given tool resolves, as a digest
of its PID and start time, so two sessions can be compared without revealing either. It writes nothing: no registry,
no claim, no bytecode. Default tool: this repository's development-coordination.
"""
import hashlib
import importlib.util
import json
import os
import sys
from pathlib import Path

sys.dont_write_bytecode = True
tool = Path(sys.argv[1] if len(sys.argv) > 1 else
            Path(__file__).resolve().parents[2] / "skills/development-coordination/scripts/coordination.py").resolve()
spec = importlib.util.spec_from_file_location("coordination_probe", tool)
c = importlib.util.module_from_spec(spec)
spec.loader.exec_module(c)

table = c.process_table()
chain = c.ancestry(os.getpid(), table)
me = c.caller_identity(None, (), table)
digest = (hashlib.sha256(f"{me['pid']}:{me['start']}".encode()).hexdigest()[:12] if me["pid"] else None)
print(json.dumps({
    "tool": str(tool),
    "thread_marker_set": "CODEX_THREAD_ID" in os.environ,
    "ancestors": [{"depth": i, "terminal": table[p][1] not in c.NO_TTY, "session_leader": "s" in table[p][3][1:],
                   "wrapper": bool(c.WRAPPER.match(table[p][2])), "is_holder": p == me["pid"]}
                  for i, p in enumerate(chain[:8])],
    "holder_digest": digest,
    "holder_depth": chain.index(me["pid"]) if me["pid"] in chain else None,
    "refusal": {k: me[k] for k in ("cause", "why") if me.get(k)} or None,
}, indent=2))
