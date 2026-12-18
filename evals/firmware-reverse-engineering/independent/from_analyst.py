"""Write this repository's own analyst's output in the independent package's format, to exercise the scorer.

  from_analyst.py DIR    run the repository's analyst on the 45 package images and write DIR/reports/<image>.json

This analyst is not independent of the package: both come from one session. What this shows is that the scorer
reads the contract as FORMAT.md writes it and agrees with the repository's own judge on the same work. It writes no
models: the repository's models are not standalone functions.
Standard library only.
"""
import hashlib
import json
import pathlib
import sys

sys.dont_write_bytecode = True
F00 = pathlib.Path(__file__).resolve().parent.parent / "f00"
sys.path.insert(0, str(F00))
import analyze                            # noqa: E402
import qualify                            # noqa: E402

KIND = (("truncated", "truncated"), ("inconsistent header", "inconsistent-header"))


def convert(name, entry, report):
    data = qualify.materialise(entry)
    container = dict(report.get("container") or {})
    problem = container.get("problem")
    if problem is not None:
        kind = next((k for text, k in KIND if text in problem), "other")
        container = {"problem": problem, "kind": kind}
    out = {"image": name, "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data), "container": container}
    if problem is None:
        disassembly = report.get("disassembly") or {}
        out["listing"], out["unreachable"], out["errors"] = disassembly.get("listing"), disassembly.get("unreachable"), disassembly.get("errors")
    out["runs"] = {}
    for st, run in (report.get("runs") or {}).items():
        out["runs"][st] = {"status": run.get("status"), "problem": run.get("problem"), "outputs": run.get("outputs", []),
                           "trace": run.get("frames"), "at_output": run.get("at_output"), "status_events": run.get("status_events")}
    classification = report.get("classification") or {}
    out["description"] = {"measured": (report.get("semantics") or {}).get("items", []),
                          "inferred": {"label": classification.get("label", ""), "class": classification.get("class"),
                                       "basis": classification.get("basis", []), "text": classification.get("evidence", [])}}
    return out


def write(where):
    first, second = qualify.load()
    entries = dict(first["fixtures"])
    entries.update(second["fixtures"])
    entries.update(second["vectors"])
    target = pathlib.Path(where) / "reports"
    target.mkdir(parents=True, exist_ok=True)
    for name, entry in sorted(entries.items()):
        report = analyze.analyse(qualify.materialise(entry), entry["stimuli"], keep_frames=True)
        (target / (name + ".json")).write_text(json.dumps(convert(name, entry, report), default=list), encoding="utf-8")
    return len(entries)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    print("from_analyst: %d reports written to %s" % (write(sys.argv[1]), sys.argv[1]))
