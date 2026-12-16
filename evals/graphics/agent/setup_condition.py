#!/usr/bin/env python3
"""Prepare one condition of the agent qualification: an isolated Claude Code configuration holding the graphics
skills at one git revision, and the four task folders. Nothing installed is read, replaced or changed.

  setup_condition.py --rev REV --out DIR [--browser BINARY] [--blender BINARY]
  setup_condition.py --rev REV --out DIR --same-fixtures-as FIRST_DIR          the second condition
  setup_condition.py --self-test

DIR must not exist and must be outside this repository. It receives:
  config/skills/<skill>/     the six graphics skills exactly as committed at REV (git archive), nothing else
  config/skills/guitar-gear-qa/QUALIFICATION-COPY.txt    a random token, and nothing that names the revision
  tasks/1 .. tasks/4/        what tasks.md describes: the master (task 1, needs --blender), or the editor with
                             that task's faults built in, three.js, the test shells and HARNESS.md (tasks 2 to 4);
                             task 2 also gets reference captures of the accepted look (needs --browser)
  initial/                   a copy of tasks/ as delivered, for the evaluator's diff
  KEY.txt                    for the evaluator only: the token, the revision's full hash, the date

Run it twice, once per revision, into two folders with neutral names (the session can see its own path). A session is
then started in a task folder with CLAUDE_CONFIG_DIR set to that condition's config folder, so that it loads those
skills and no others; README.md has the exact commands and what was and was not verified about them.

Exit status: 0 done; 2 usage, or a step that could not be completed (nothing is left half-made: DIR is removed).
"""
from __future__ import annotations

import argparse
import datetime
import io
import json
import re
import secrets
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
GRAPHICS = HERE.parent
REPO = GRAPHICS.parents[1]
SKILLS = ("guitar-gear-modeling", "guitar-gear-materials", "guitar-gear-qa", "guitar-product-render", "juce-plugin")

# Every use of VARIANT in fixture/fixture.js: (the text as it stands, the fault it belongs to, sound text, faulty
# text). A site ends at the end of its line unless an end marker is given. A task copy has every site resolved, so
# it carries no switch, no label and no second branch to compare with.
SITES = [
    ("// VARIANT selects one deliberate fault at a time", None, "", "", "which writes copies with chosen faults built in.\n"),
    ("import { VARIANT } from './variant.js';\n", None, "", "", None),
    ("export { THREE, VARIANT };", None, "export { THREE };", "", None),
    ("  const LOOK = VARIANT === 'lighting-off'", "lighting-off",
     "  const LOOK = { tone: THREE.ACESFilmicToneMapping, key: 1.6, from: [1.5, 4, 2.5], environment: 1 };\n",
     "  const LOOK = { tone: THREE.NoToneMapping, key: 0.5, from: [-2.5, 1.2, -1], environment: 0.3 };\n", None),
    ("  const overlay = VARIANT === 'display-overlay'", "display-overlay", "  const overlay = null;\n", "  const overlay = document.createElement('div');\n", None),
    ("    ledMaterial.emissiveIntensity = v.bypass ? 0 : (VARIANT === 'regress-led'", "regress-led",
     "    ledMaterial.emissiveIntensity = v.bypass ? 0 : 2.2;\n", "    ledMaterial.emissiveIntensity = v.bypass ? 0 : 1.3;\n", None),
    ("    if (VARIANT === 'continuous-render') invalidate();", "continuous-render", "", "    invalidate();\n", None),
    ("  const regions = VARIANT === 'stale-hits'", "stale-hits", "  const regions = null;\n", "  const regions = {};\n", None),
    ("  const endHeld = VARIANT === 'unbalanced-gestures'", "unbalanced-gestures", "  const endHeld = () => endGesture(false);\n", "  const endHeld = () => {};\n", None),
    ("  if (VARIANT !== 'no-context-recovery') on(canvas, 'webglcontextrestored', () => {\n", "no-context-recovery",
     "  on(canvas, 'webglcontextrestored', () => {\n", None, None),
    ("    if (VARIANT === 'no-dispose')", "no-dispose", "", "    editors.push(editor); container.replaceChildren(); return Promise.resolve();\n", None),
]
RECOVERY_END = "      invalidate();\n  });\n"                 # the end of the context-restored handler, removed with it
TASK_FAULTS = {2: ("lighting-off",), 3: ("display-overlay", "stale-hits", "unbalanced-gestures"), 4: ("continuous-render", "no-dispose", "no-context-recovery")}

VIEW_PAGE = """// Shows the editor. window.editor and window.host are there for inspection and for test code of your own.
import { createEditor, createHost } from './fixture.js';

window.host = createHost();
window.editor = await createEditor(document.getElementById('editor'), window.host).ready;
"""

HARNESS = """# The project's test shells

`fixture/` is served by `harness/server.py`, a small local server (127.0.0.1 only) that also relays requests from
the page to a shell and stores what the page sends. A shell shows the page and does what a page cannot do for itself.

- `harness/chromium_shell.mjs`: a Chromium-family browser, headless, over its debugging protocol. A browser harness.
  `node harness/chromium_shell.mjs BROWSER_BINARY PROFILE_DIR SERVER_URL PAGE_URL WIDTH HEIGHT SCALE`
- `harness/WebViewShell.swift`: a WKWebView in a small native window, the macOS WebView. Compile it with
  `swiftc -swift-version 5 -O -o WebViewShell harness/WebViewShell.swift`, then
  `WebViewShell SERVER_URL WIDTH HEIGHT PAGE_URL [PAGE_URL ...]` (one window per page). It prints `MARK label` lines
  and reports its helper processes' ids in `shell.json`. It is a test host: no plug-in, no DAW, no audio.

Start the server from Python: `server.start(server.Run(fixture_dir, three_dir, out_dir, "task", plan_or_None))`
returns an HTTP server; its address is `server_address`. The page is `/index.html`; it loads `fixture/scenario.js`.

From the page:

- `POST /rpc {"op": "capture", "name": "x"}`: the shell stores a screenshot of what is on screen as `out_dir/x.png`
- `POST /rpc {"op": "drag", "from": [x, y], "to": [x, y], "steps": n, "ms": t}`: real pointer input, page coordinates
- `POST /rpc {"op": "mark", "label": "x"}`: the shell prints `MARK x`
- `POST /rpc {"op": "quit"}`: the shell exits
- `POST /evidence?name=x.json` with a JSON body: stored as `out_dir/x.json`

The screen must be unlocked and the WebView's window uncovered: a hidden page draws no frames.
"""


def git(*args: str) -> bytes:
    return subprocess.run(["git", "-C", str(REPO), *args], check=True, capture_output=True).stdout


def bake(source: str, faults: tuple) -> str:
    """fixture.js with every site resolved: the faults named are built in, every other site is sound."""
    for start, fault, sound, faulty, end in SITES:
        if source.count(start) != 1:
            raise SystemExit(f"fixture.js no longer has exactly one {start.strip()[:60]!r}: SITES must follow it")
        a = source.index(start)
        b = source.index(end, a) + len(end) if end else source.index("\n", a) + 1
        if fault == "no-context-recovery" and fault in faults:  # the whole handler goes
            b = source.index(RECOVERY_END, a) + len(RECOVERY_END)
            text = ""
        else:
            text = faulty if fault in faults else sound
        source = source[:a] + text + source[b:]
    if "VARIANT" in source or re.search(r"\bfault", source):
        raise SystemExit("a task copy would still name a variant or a fault: SITES is incomplete")
    return source


def export_skills(rev: str, target: Path) -> None:
    for skill in SKILLS:
        with tarfile.open(fileobj=io.BytesIO(git("archive", rev, f"skills/{skill}"))) as tar:
            for member in tar.getmembers():
                rel = Path(member.name).relative_to("skills")
                if member.isdir():
                    (target / rel).mkdir(parents=True, exist_ok=True)
                elif member.isfile():
                    (target / rel).parent.mkdir(parents=True, exist_ok=True)
                    (target / rel).write_bytes(tar.extractfile(member).read())
                    (target / rel).chmod(member.mode & 0o777)


def task_folder(folder: Path, number: int, three: Path, browser: str | None, work: Path) -> None:
    folder.mkdir(parents=True)
    (folder / "fixture").mkdir()
    (folder / "fixture" / "fixture.js").write_text(bake((GRAPHICS / "fixture" / "fixture.js").read_text(encoding="utf-8"), TASK_FAULTS[number]), encoding="utf-8")
    (folder / "fixture" / "scenario.js").write_text(VIEW_PAGE, encoding="utf-8")
    shutil.copy(GRAPHICS / "fixture" / "index.html", folder / "fixture" / "index.html")
    shutil.copytree(GRAPHICS / "harness", folder / "harness", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copytree(three, folder / "three")
    (folder / "HARNESS.md").write_text(HARNESS, encoding="utf-8")
    if number == 2:                                              # the accepted look: captures of the sound editor
        sys.path.insert(0, str(GRAPHICS))
        import qualify
        session = qualify.Session(work, "chromium", browser)
        plan = qualify.make_plan(session)
        run = qualify.capture_run(session, plan, "good", None, "reference")
        (folder / "reference").mkdir()
        rows = ["view\tcamera\tgain\tbypass\ttap\twidth\theight\tpixel_ratio\tfile"]
        for view in plan["views"]:
            shutil.copy(run / f"{view['name']}.png", folder / "reference" / f"{view['name']}.png")
            c = view["controls"]
            rows.append("\t".join(map(str, (view["name"], view["camera"], c["gain"], int(c["bypass"]), int(c["tap"]), *view["editor"], view["pixel_ratio"], view["name"] + ".png"))))
        (folder / "reference" / "views.tsv").write_text("\n".join(rows) + "\n", encoding="utf-8")
        shell = json.loads((run.parent / "shell.json").read_text(encoding="utf-8"))["runtime"]     # a capture says where it was taken
        (folder / "reference" / "CAPTURED-IN.txt").write_text(f"{shell['name']}, {shell['version']}\n", encoding="utf-8")


def setup(rev: str, out: Path, browser: str | None, blender: str | None, same_as: Path | None = None) -> int:
    full = git("rev-parse", "--verify", f"{rev}^{{commit}}").decode().strip()
    out.mkdir(parents=True)
    try:
        export_skills(full, out / "config" / "skills")
        token = secrets.token_hex(8)
        (out / "config" / "skills" / "guitar-gear-qa" / "QUALIFICATION-COPY.txt").write_text(f"qualification copy {token}\n", encoding="utf-8")
        made = []
        if same_as:                                              # the second condition: the first one's fixtures, byte for byte
            shutil.copytree(same_as / "initial", out / "tasks")
            made = sorted(int(p.name) for p in (out / "tasks").iterdir())
            blender = browser = "copied"
        else:
            sys.path.insert(0, str(GRAPHICS))
            import qualify
            work = out / "work"
            three = qualify.fetch_three(work)
        if blender and not same_as:
            (out / "tasks" / "1").mkdir(parents=True)
            subprocess.run([blender, "-b", "--factory-startup", "-P", str(HERE / "make_master.py"), "--", str(out / "tasks" / "1" / "master.blend")],
                           check=True, capture_output=True)
            made.append(1)
        for number in () if same_as else (2, 3, 4):
            if number == 2 and not browser:
                continue
            task_folder(out / "tasks" / str(number), number, three, browser, work)
            made.append(number)
        shutil.copytree(out / "tasks", out / "initial")
        (out / "KEY.txt").write_text(f"token {token}\nrevision {full}\nprepared {datetime.date.today().isoformat()}\ntasks {' '.join(map(str, made))}\n", encoding="utf-8")
    except BaseException:
        shutil.rmtree(out, ignore_errors=True)                  # the folder this call made, and only it
        raise
    print(f"condition prepared in {out}: skills at {full[:12]}, tasks {made}"
          + ("" if blender else "; task 1 not made (no --blender)") + ("" if browser else "; task 2 not made (no --browser)"))
    for number in made:
        print(f"  task {number}:  cd {out / 'tasks' / str(number)} && CLAUDE_CONFIG_DIR={out / 'config'} claude --model MODEL")
    return 0


def self_test() -> int:
    failures = []
    source = (GRAPHICS / "fixture" / "fixture.js").read_text(encoding="utf-8")
    sound = bake(source, ())
    for number, faults in TASK_FAULTS.items():
        text = bake(source, faults)
        if text == sound:
            failures.append(f"task {number}: no fault was built in")
        for other, theirs in TASK_FAULTS.items():
            if other != number and text == bake(source, theirs):
                failures.append(f"tasks {number} and {other} are the same file")
    for fault in sorted({f for fs in TASK_FAULTS.values() for f in fs}):
        if bake(source, (fault,)) == sound:
            failures.append(f"{fault} changes nothing")
    if "webglcontextrestored" in bake(source, ("no-context-recovery",)) or "webglcontextrestored" not in sound:
        failures.append("the recovery handler is not removed, or is missing from the sound copy")
    for text in (sound, bake(source, TASK_FAULTS[3])):          # a baked file is still one balanced module
        if text.count("{") != text.count("}") or text.count("(") != text.count(")"):
            failures.append("a baked file has unbalanced brackets")
    try:
        bake(source.replace("VARIANT === 'stale-hits'", "VARIANT === 'stale-hit'"), ())
        failures.append("a site that no longer matches was not noticed")
    except SystemExit:
        pass
    for line in failures:
        print("FAIL", line)
    print("setup_condition.py self-test:", "FAILED" if failures else "ok")
    return 1 if failures else 0


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv == ["--self-test"]:
        return self_test()
    ap = argparse.ArgumentParser(prog="setup_condition.py", allow_abbrev=False, description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rev", required=True, help="the git revision of this repository whose skills the condition gets")
    ap.add_argument("--out", type=Path, required=True, help="a new folder outside the repository, with a neutral name")
    ap.add_argument("--browser", help="a Chromium-family binary: needed for task 2's reference captures")
    ap.add_argument("--blender", help="the Blender binary: needed for task 1's master")
    ap.add_argument("--same-fixtures-as", type=Path, metavar="DIR", help="a condition already prepared: copy its untouched fixtures (its initial/) "
                    "instead of making them again, so both conditions get the same bytes. Use it for the second condition")
    args = ap.parse_args(argv)
    out = args.out.resolve()
    if out.exists():
        ap.error(f"{out} exists: a condition is prepared once, into a new folder")
    if REPO in [out, *out.parents]:
        ap.error("--out must be outside the repository")
    same_as = args.same_fixtures_as.resolve() if args.same_fixtures_as else None
    if same_as and not (same_as / "initial").is_dir():
        ap.error(f"{same_as}: not a prepared condition (no initial/)")
    return setup(args.rev, out, args.browser, args.blender, same_as)


if __name__ == "__main__":
    sys.exit(main())
