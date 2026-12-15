#!/usr/bin/env python3
"""Builds one temporary qualification fixture: a folder outside the repository for one session of the desktop app.

  fixture.py COMMIT FOLDER [TASK]

FOLDER must not exist. It gets:
  .claude/skills/dsp-under-test/   skills/dsp as at COMMIT, read-only, its name changed in SKILL.md and nothing else
  .claude/settings.json            the sandbox, reads blocked outside the folder, no web tools, the installed `dsp`
                                   skill denied, memory off
  TASK.md                          qualification/tasks/TASK.md, when TASK is given
and beside it FOLDER.fixture.txt (JSON): the commit, the tree of skills/dsp there, a digest of every skill file.

The skill has another name than the installed one so that one rule can deny the installed one in both arms: a
session then has exactly one version of the skill, the arm's. Remove the folder after scoring; keep the manifest.
Standard library and git only.
"""
import hashlib
import io
import json
import os
import pathlib
import subprocess
import sys
import tarfile

HERE = pathlib.Path(__file__).resolve().parent
NAME = "dsp-under-test"
# Tools that reach the web or the screen, and the application's own tools that read or start other sessions,
# whose transcripts hold this work. A machine's connectors with names of their own (the application lists them as
# mcp__<id>) are added from DSP_FIXTURE_DENY, a comma-separated list, and counted, not named, in the manifest.
WEB = ["WebFetch", "WebSearch", "mcp__Claude_Browser", "mcp__claude-in-chrome", "mcp__computer-use", "mcp__tinyfish",
       "mcp__plugin_tinyfish_tinyfish", "mcp__plugin_context7_context7", "mcp__Context7", "mcp__Firecrawl",
       "mcp__ccd_session", "mcp__ccd_session_mgmt", "mcp__claude-code-remote"]
LOCAL = [x for x in os.environ.get("DSP_FIXTURE_DENY", "").split(",") if x]
SETTINGS = {
    "autoMemoryEnabled": False,
    "sandbox": {"enabled": True, "allowUnsandboxedCommands": False},
    "permissions": {"blockReadsOutsideWorkingDirectories": True, "deny": ["Skill(dsp)", *WEB, *LOCAL],
                    # No approval prompts: every shell command runs inside the sandbox above, which cannot be left.
                    "allow": ["Bash", "Read", "Edit", "Write", "Skill(dsp-under-test)"]},
}


def git(*args):
    return subprocess.run(["git", "-C", str(HERE.parents[1]), *args], check=True, capture_output=True).stdout


def main():
    if len(sys.argv) not in (3, 4):
        print(__doc__, file=sys.stderr)
        return 2
    commit, folder = git("rev-parse", sys.argv[1] + "^{commit}").decode().strip(), pathlib.Path(sys.argv[2]).resolve()
    if HERE.parents[1] in folder.parents or folder.exists():
        print("the folder must be new and outside the repository", file=sys.stderr)
        return 2
    skill = folder / ".claude" / "skills" / NAME
    skill.mkdir(parents=True)
    digests = {}
    with tarfile.open(fileobj=io.BytesIO(git("archive", commit, "skills/dsp"))) as tar:
        for m in tar.getmembers():
            if not m.isfile():
                continue
            data, rel = tar.extractfile(m).read(), pathlib.PurePosixPath(m.name).relative_to("skills/dsp")
            if str(rel) == "SKILL.md":
                assert data.count(b"\nname: dsp\n") == 1
                data = data.replace(b"\nname: dsp\n", b"\nname: " + NAME.encode() + b"\n")
            (skill / rel).parent.mkdir(parents=True, exist_ok=True)
            (skill / rel).write_bytes(data)
            (skill / rel).chmod(0o444)
            digests[str(rel)] = hashlib.sha256(data).hexdigest()
    (folder / ".claude" / "settings.json").write_text(json.dumps(SETTINGS, indent=2) + "\n")
    if len(sys.argv) == 4:
        (folder / "TASK.md").write_bytes((HERE / "qualification" / "tasks" / (sys.argv[3] + ".md")).read_bytes())
    manifest = {"commit": commit, "tree_of_skills_dsp": git("rev-parse", commit + ":skills/dsp").decode().strip(),
                "skill_name_in_fixture": NAME, "task": sys.argv[3] if len(sys.argv) == 4 else None,
                "settings": {**SETTINGS, "permissions": {**SETTINGS["permissions"], "deny": ["Skill(dsp)", *WEB]}},
                "connectors_of_this_machine_also_denied": len(LOCAL), "sha256_of_skill_files_as_written": digests}
    folder.with_name(folder.name + ".fixture.txt").write_text(json.dumps(manifest, indent=2) + "\n")
    print(folder)
    return 0


if __name__ == "__main__":
    sys.exit(main())
