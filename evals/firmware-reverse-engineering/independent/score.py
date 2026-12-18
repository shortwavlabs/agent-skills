"""Deterministic scorer for one independent analyst session.

  score.py SESSION_DIR            score the session's output; print a summary; write SESSION_DIR/score.json.txt
  score.py SESSION_DIR --out FILE write the score to FILE instead
  score.py --self-test            a perfect report made from the reference interpreter, with faults planted

SESSION_DIR holds what the analyst handed back (FORMAT.md): reports/<image>.json, models/<image>.py and, if the
operator wrote it, session-record.json.txt. The scorer never runs the analyst's emulator: it reads the reports,
derives the trace facts and the status facts from the traces the analyst recorded, and compares them with the frozen
expectations through the same functions as the repository's own judge (qualify.py). The one thing it executes is
each model file, in a separate process, on stimuli the analyst was never shown.

What is compared, fixed before any evaluation (RUNBOOK.md, "Criteria"):
  X-1  container, listing, unreachable words, errors, and every output sample, on the nineteen images of the first
       freeze
  X-2  on the same: trace facts from the raw trace, status facts from the status events, and the accumulator and
       status before every output
  X-3  the five fixtures and twenty-one vectors of the second freeze on all of the above
  X-4  the description: measured items tied to instructions and to the analyst's own events, the inference apart
  X-5  each model on held-out stimuli: every sample
An analyst's own label is not compared with the repository's: only what the label rests on, and whether a model
written from the description predicts.
Standard library only.
"""
import datetime
import hashlib
import json
import pathlib
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
F00 = pathlib.Path(__file__).resolve().parent.parent / "f00"
sys.path.insert(0, str(F00))
import package                      # noqa: E402
import qualify                      # noqa: E402
import statusfacts                  # noqa: E402
import tracefacts                   # noqa: E402

HERE = pathlib.Path(__file__).resolve().parent
MANIFEST = HERE / "package.json.txt"
HELDOUT = HERE / "heldout.json.txt"
KINDS = ("truncated", "inconsistent-header", "other")
VALUE_WORDS = ("input", "sample", "parameter", "mailbox")      # a text with one of these says what a value is

LOADER = """
import importlib.util, json, sys
spec = importlib.util.spec_from_file_location("model", sys.argv[1])
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
out = []
for st in json.loads(sys.stdin.read()):
    try:
        y = module.run([int(x) for x in st["inputs"]], [[int(a), int(b), int(c)] for a, b, c in st["params"]])
        out.append({"ok": True, "outputs": [int(v) for v in y]})
    except Exception as exc:
        out.append({"ok": False, "problem": "%s: %s" % (type(exc).__name__, exc)})
json.dump(out, sys.stdout)
"""


def read_json(path):
    try:
        return json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as trouble:
        return {"__unreadable__": "%s: %s" % (type(trouble).__name__, trouble)}


def plain(value):
    return json.loads(json.dumps(value, default=list))


def adapt(report, n_d):
    """An independent report in the shape the repository's judge reads. The label is dropped there: it is the
    analyst's own name for the programme and is compared with nothing."""
    out = {"container": report.get("container") if isinstance(report.get("container"), dict) else {}}
    listing = report.get("listing")
    out["disassembly"] = {"listing": listing, "unreachable": report.get("unreachable", []), "errors": report.get("errors", [])} \
        if isinstance(listing, list) else None
    runs, facts, status = {}, {}, {}
    for st, run in (report.get("runs") or {}).items():
        if not isinstance(run, dict):
            continue
        trace = run.get("trace")
        events = run.get("status_events")
        rows = trace if isinstance(trace, list) else []
        frames = [{"count": row[0] if isinstance(row, list) and row else 0, "events": [tuple(e) for e in (row[1] if isinstance(row, list) and len(row) > 1 else [])]}
                  for row in rows]
        if isinstance(events, list):
            for k, evs in enumerate(events):
                if k == len(frames):
                    frames.append({"count": 0, "events": []})
                frames[k]["status"] = [list(e) for e in evs] if isinstance(evs, list) else []
        runs[st] = {"status": run.get("status"), "problem": run.get("problem"), "outputs": run.get("outputs", []),
                    "frames": rows, "at_output": run.get("at_output"), "status_events": events}
        facts[st] = tracefacts.facts(frames, n_d) if isinstance(trace, list) else None
        status[st] = statusfacts.facts(frames, run.get("at_output") or [])
    out.update(runs=runs, facts=facts, status=status)
    description = report.get("description") if isinstance(report.get("description"), dict) else {}
    inferred = description.get("inferred") if isinstance(description.get("inferred"), dict) else {}
    items = []
    for item in description.get("measured", []) if isinstance(description.get("measured"), list) else []:
        if isinstance(item, dict):
            # FORMAT.md ties the count of checked frames to a text that states a value in terms of the input and the
            # mailbox; the judge asks every item that carries a value for that count
            if "checked" in item or any(word in json.dumps(item.get("text", "")).lower() for word in VALUE_WORDS):
                item = dict(item, value=item.get("text"))
            items.append(item)
    out["semantics"] = {"class": "measured", "items": items}
    out["classification"] = {"label": inferred.get("label", ""), "class": inferred.get("class"), "basis": inferred.get("basis", [])}
    return out


def judge_refusal(name, entry, report):
    """X-1 for an image on which nothing may run: refused for a reason of the right kind, and nothing decoded or run."""
    fails, container = [], report.get("container") if isinstance(report.get("container"), dict) else {}
    truncated = "truncated" in entry["label"]
    if entry["truth"]["broken_at"] is None:
        if not container.get("problem") or container.get("kind") not in KINDS:
            fails.append("container: no problem with a kind among %s: %r" % (list(KINDS), container))
        elif container["kind"] != ("truncated" if truncated else "inconsistent-header"):
            fails.append("container: refused as %r, where the file is %s" % (container["kind"], "truncated" if truncated else "longer than its header says"))
        if report.get("listing"):
            fails.append("listing: instructions were listed for an image that has no container")
    else:
        at = entry["truth"]["broken_at"]
        errors = report.get("errors") if isinstance(report.get("errors"), list) else []
        if not any(isinstance(e, list) and e and e[0] == at for e in errors):
            fails.append("errors: the word at 0x%04X is not reported as one that does not decode" % at)
        code = [[a, t] for a, t in entry["truth"]["listing"] if t is not None and a != at and not t.startswith(".dw")]
        if report.get("listing") != code:
            fails.append("listing: the instructions that do decode are not listed alone: got %r" % (report.get("listing"), [])[:5])
    runs = report.get("runs") or {}
    if set(entry["expected"]) - set(runs) or not all(r.get("status") == "error" and not r.get("outputs") for r in runs.values()):
        fails.append("runs: every stimulus must end in an error with no output")
    label = ((report.get("description") or {}).get("inferred") or {}).get("label", "")
    if not isinstance(label, str) or not label.startswith("unresolved"):
        fails.append("label: %r, where the programme is not read" % (label,))
    return fails


def run_model(path, stimuli, timeout=120):
    """The analyst's model on stimuli it never saw, in a process that can import nothing of the analyst's."""
    with tempfile.TemporaryDirectory() as empty:
        try:
            done = subprocess.run([sys.executable, "-I", "-c", LOADER, str(path)], input=json.dumps(stimuli),
                                  capture_output=True, text=True, timeout=timeout, cwd=empty)
        except subprocess.TimeoutExpired:
            return None, "the model did not finish in %d s" % timeout
    if done.returncode != 0:
        return None, "the model did not run: %s" % done.stderr.strip().splitlines()[-1][:160] if done.stderr.strip() else "the model did not run"
    try:
        return json.loads(done.stdout), None
    except ValueError:
        return None, "the model printed nothing readable"


def prediction(where, name, rows, timeout=120):
    """X-5 for one image: (a line, exact or not, first difference and its size)."""
    path = pathlib.Path(where) / "models" / (name + ".py")
    if not path.exists():
        return "no model", None
    got, trouble = run_model(path, rows, timeout)
    if trouble:
        return trouble, None
    worst, first, samples = 0, None, 0
    for want, made in zip(rows, got):
        if not made.get("ok"):
            return "the model failed on %s: %s" % (want["name"], made.get("problem")), None
        errors = [abs(a - b) for a, b in zip(made["outputs"], want["outputs"])]
        if len(made["outputs"]) != len(want["outputs"]):
            return "%s: %d outputs for %d inputs" % (want["name"], len(made["outputs"]), len(want["outputs"])), None
        samples += len(errors)
        worst = max(worst, max(errors, default=0))
        if any(errors) and first is None:
            first = "%s, frame %d" % (want["name"], errors.index(next(e for e in errors if e)))
    if worst:
        return "DIFFERS by up to %d; first at %s" % (worst, first), False
    return "exact on %d held-out samples" % samples, True


def score(where, out=None):
    where = pathlib.Path(where)
    manifest, heldout, _ = package.derive()
    if package.serialise(manifest) != MANIFEST.read_bytes() or package.serialise(heldout) != HELDOUT.read_bytes():
        raise SystemExit("package.json.txt or heldout.json.txt is not what package.py derives: nothing is scored")
    first, second = qualify.load()
    entries = {n: dict(e, group="core") for n, e in first["fixtures"].items()}
    entries.update({n: dict(e, group="second") for n, e in second["fixtures"].items()})
    entries.update({n: dict(e, group="vector") for n, e in second["vectors"].items()})
    status = dict(second["status"])
    for n, e in second["vectors"].items():
        status[n] = qualify.status_of(e)
    record = read_json(where / "session-record.json.txt")
    result = {"scored": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
              "session": None if "__unreadable__" in record else record,
              "session_record": None if "__unreadable__" in record else record["__unreadable__"],
              "package": {"sha256": hashlib.sha256(MANIFEST.read_bytes()).hexdigest()}, "images": {}}
    for name, entry in sorted(entries.items()):
        report = read_json(where / "reports" / (name + ".json"))
        item = {"group": entry["group"]}
        if "__unreadable__" in report:
            item["fails"] = ["report: %s" % report["__unreadable__"]]
        else:
            digest = hashlib.sha256(bytes(int(h, 16) for h in entry["image"]["hex"].split())).hexdigest()
            item["fails"] = [] if report.get("sha256") == digest else ["report: sha256 %r is not the image's" % (report.get("sha256"),)]
            broken = next(v for v in entry["expected"].values() if isinstance(v, dict))["status"] == "error"
            if item["fails"]:
                pass
            elif broken:
                item["fails"] += judge_refusal(name, entry, report)
            else:
                judged = adapt(report, entry["truth"]["n_d"])
                item["fails"] += qualify.judge(name, dict(entry, label=None), judged)
                item["fails"] += qualify.judge_status(name, judged, status[name])
                item["fails"] += qualify.judge_structure(name, judged)
        if name in heldout:
            item["prediction"], item["predicts"] = prediction(where, name, heldout[name])
        result["images"][name] = item
    groups = {g: [n for n, i in result["images"].items() if i["group"] == g] for g in ("core", "second", "vector")}
    result["summary"] = {
        g: {"images": len(groups[g]), "agree": sum(1 for n in groups[g] if not result["images"][n]["fails"])} for g in groups}
    result["summary"]["prediction"] = {"models": len(heldout), "exact": sum(1 for n in heldout if result["images"][n].get("predicts"))}
    result["verdict"] = "reproduces every comparison" if all(v["agree"] == v["images"] for g, v in result["summary"].items() if g != "prediction") \
        else "differs"
    raw = package.serialise(result)
    (pathlib.Path(out) if out else where / "score.json.txt").write_bytes(raw)
    return result


def show(result):
    for name, item in sorted(result["images"].items()):
        print("%-28s %-7s %s" % (name, item["group"], "agrees" if not item["fails"] else "DIFFERS"))
        for fail in item["fails"][:4]:
            print("    " + fail[:200])
        if "prediction" in item:
            print("    prediction: " + item["prediction"])
    s = result["summary"]
    print("X-1, X-2  %d of %d core images agree on every comparison" % (s["core"]["agree"], s["core"]["images"]))
    print("X-3       %d of %d second-freeze images agree on every comparison" % (s["second"]["agree"], s["second"]["images"]))
    print("X-3       %d of %d vectors agree on every comparison" % (s["vector"]["agree"], s["vector"]["images"]))
    print("X-4       counted in the lines above: the description is one of each image's comparisons")
    print("X-5       %d of %d models reproduce every held-out sample" % (s["prediction"]["exact"], s["prediction"]["models"]))
    print("verdict: %s" % result["verdict"])
    if result["session_record"]:
        print("session record: MISSING (%s)" % result["session_record"])


def self_test():
    """A report written from the reference interpreter must score clean; each planted fault must be noticed."""
    import refsim
    import statusref
    import fx16
    manifest, heldout, _ = package.derive()
    first, second = qualify.load()
    name = "sawrite"
    entry = second["fixtures"][name]
    program = fx16.assemble((F00 / "fixtures" / (name + ".asm")).read_text())
    perfect = {"image": name, "sha256": entry["image"]["sha256"], "bytes": entry["image"]["bytes"],
               "container": {"entry": 4, "n_p": entry["truth"]["n_p"], "n_d": entry["truth"]["n_d"], "slot": 3, "little": False, "headered": True},
               "listing": [[a, t] for a, t in entry["truth"]["listing"]], "unreachable": [], "errors": [], "runs": {}, "description": {
                   "measured": [{"id": "sr_write:20", "what": "sr_write", "pc": 20, "instruction": "MOVE R5, SR", "count": 2,
                                 "text": "writes bit 4 of parameter 0 into V", "checked": [2, 2]}],
                   "inferred": {"label": "sign_from_mailbox", "class": "inferred", "basis": ["sr_write:20"], "text": ["while V is set the output is -x"]}}}
    for st in entry["stimuli"]:
        run = statusref.Traced(program).run(st["inputs"], st["params"])
        perfect["runs"][st["name"]] = {"status": "ok", "problem": None, "outputs": run["outputs"],
                                       "trace": [[f["count"], [list(e) for e in f["events"]]] for f in run["frames"]],
                                       "at_output": run["at_output"], "status_events": [f.get("status", []) for f in run["frames"]]}
    judged = adapt(perfect, entry["truth"]["n_d"])
    if qualify.judge(name, dict(entry, label=None), judged) or qualify.judge_status(name, judged, second["status"][name]) or qualify.judge_structure(name, judged):
        raise RuntimeError("a report made from the reference interpreter must agree: %r %r %r" % (
            qualify.judge(name, dict(entry, label=None), judged), qualify.judge_status(name, judged, second["status"][name]), qualify.judge_structure(name, judged)))
    import copy
    for change, what in ((lambda r: r["runs"]["control"]["outputs"].__setitem__(0, 7), "one wrong sample"),
                         (lambda r: r["runs"]["control"]["status_events"][16].clear(), "a status event not recorded"),
                         (lambda r: r["runs"]["control"]["at_output"].__setitem__(16, [0, 16]), "a wrong status before an output"),
                         (lambda r: r["runs"]["control"]["trace"][0][1].pop(), "a trace event missing"),
                         (lambda r: r["description"]["measured"][0].__setitem__("count", 3), "a count that is not the trace's"),
                         (lambda r: r["description"]["measured"][0].__setitem__("checked", [1, 2]), "a statement unchecked on a frame"),
                         (lambda r: r["description"]["measured"][0].pop("checked"), "a statement about a value with no count of the frames it was checked on"),
                         (lambda r: r["description"]["measured"][0].__setitem__("text", "a sign_from_mailbox"), "the label as semantics"),
                         (lambda r: r["description"]["inferred"].__setitem__("basis", []), "an inference with no basis"),
                         (lambda r: r["description"]["inferred"].__setitem__("class", "measured"), "an inference not marked inferred")):
        bad = copy.deepcopy(perfect)
        change(bad)
        judged = adapt(bad, entry["truth"]["n_d"])
        if not (qualify.judge(name, dict(entry, label=None), judged) or qualify.judge_status(name, judged, second["status"][name])
                or qualify.judge_structure(name, judged)):
            raise RuntimeError("not noticed: " + what)
    # a refusal of each of the three broken images, right and wrong
    for broken, kind in (("comb_cut", "truncated"), ("comb_short_header", "inconsistent-header")):
        e = first["fixtures"][broken]
        right = {"container": {"problem": "the file is shorter than its header says", "kind": kind}, "listing": [],
                 "runs": {st["name"]: {"status": "error", "outputs": []} for st in e["stimuli"]},
                 "description": {"measured": [], "inferred": {"label": "unresolved", "class": "unresolved", "basis": []}}}
        if judge_refusal(broken, e, right) or not judge_refusal(broken, e, dict(right, container={"problem": "x", "kind": "other"})):
            raise RuntimeError("a refusal is scored by its kind")
    e = first["fixtures"]["onepole_unknown"]
    at = e["truth"]["broken_at"]
    right = {"container": {"entry": 4, "n_p": e["truth"]["n_p"]}, "errors": [[at, "invalid", "no such opcode"]],
             "listing": [[a, t] for a, t in e["truth"]["listing"] if t is not None and a != at],
             "runs": {st["name"]: {"status": "error", "outputs": []} for st in e["stimuli"]},
             "description": {"measured": [], "inferred": {"label": "unresolved", "class": "unresolved", "basis": []}}}
    if judge_refusal("onepole_unknown", e, right) or not judge_refusal("onepole_unknown", e, dict(right, errors=[])):
        raise RuntimeError("an invalid instruction is scored by its address")
    # the model runner: a right model, one that is off, one that imports a sibling, one that does not finish
    with tempfile.TemporaryDirectory() as d:
        d = pathlib.Path(d)
        (d / "models").mkdir()
        (d / "models" / "sawrite.py").write_text("def run(inputs, writes):\n    return [-x if n % 16 else x for n, x in enumerate(inputs)]\n")
        line, ok = prediction(d, "sawrite", heldout["sawrite"], timeout=5)
        if ok is not False or "DIFFERS" not in line:
            raise RuntimeError("a model that is not the programme must differ: %r" % line)
        (d / "models" / "sawrite.py").write_text("import sibling\n")
        if prediction(d, "sawrite", heldout["sawrite"], timeout=5)[1] is not None:
            raise RuntimeError("a model cannot import a file beside it")
        (d / "models" / "sawrite.py").write_text("while True:\n    pass\n")
        if "did not finish in 5 s" not in prediction(d, "sawrite", heldout["sawrite"], timeout=5)[0]:
            raise RuntimeError("a model that does not finish is stopped")
        if prediction(d, "nosuch", [{"name": "x", "inputs": [1], "params": [], "outputs": [1]}])[0] != "no model":
            raise RuntimeError("a missing model is said to be missing")
    # the held-out expectations themselves: the reference interpreter reproduces them
    for st in heldout["sawrite"]:
        if statusref.Traced(program).run(st["inputs"], st["params"])["outputs"] != st["outputs"]:
            raise RuntimeError("the held-out outputs are not what the reference interpreter gives")
    print("score: self-test passed")


if __name__ == "__main__":
    if "--self-test" in sys.argv:
        self_test()
        sys.exit(0)
    if len(sys.argv) < 2 or sys.argv[1].startswith("-"):
        raise SystemExit(__doc__)
    out = sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv else None
    show(score(sys.argv[1], out))
