"""Score an analyst session's Q-2 output against the frozen table.

    python3 -B check.py --self-test
    python3 -B check.py <session directory> [--out score.json.txt]

The session directory holds outputs.json.txt and differences.json.txt in the package's format. Both are compared with
frozen.json.txt, which the reference model made before any session ran. The comparison is equality: every sample of
every output under each of the three conditions, and every entry of the table of differences.

Exit status 0 when both equal the frozen table, 1 when they differ, 2 when a file cannot be read or the use is wrong.
Standard library only.
"""
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent


def get(table, name, stimulus, condition):
    try:
        return table[name][stimulus][condition]
    except (KeyError, TypeError):
        return None


def describe(name, stimulus, condition, want, got):
    """One output's difference from the frozen one."""
    where = "%s %s %s" % (name, stimulus, condition)
    if not isinstance(got, list) or not got:
        return "output %s: missing or empty" % where
    for i, (expected, actual) in enumerate(zip(want, got)):
        if expected != actual:
            return "output %s: differs at sample %d: expected %s, got %s" % (where, i, expected, actual)
    return "output %s: %d samples against %d" % (where, len(want), len(got))


def grade(outputs, differences, frozen):
    """What equals the frozen table. `ok` is True only when every output and every entry equals it."""
    lines, entries, compared = [], [], [0, 0]
    for name, entry in frozen["outputs"].items():
        for stimulus, conditions in entry.items():
            for condition, want in conditions.items():
                compared[0] += 1
                got = get(outputs, name, stimulus, condition)
                if got != want:
                    lines.append(describe(name, stimulus, condition, want, got))
    for name, entry in frozen["differences"].items():
        for stimulus, alternatives in entry.items():
            for condition, want in alternatives.items():
                compared[1] += 1
                got = get(differences, name, stimulus, condition)
                if got != want:
                    entries.append("table %s %s %s: expected %s, got %s" % (name, stimulus, condition, want, got))
    failures = lines + entries
    return {"ok": not failures, "outputs_compared": compared[0], "outputs_equal": compared[0] - len(lines),
            "entries_compared": compared[1], "entries_equal": compared[1] - len(entries),
            "failures": len(failures), "first": failures[:12]}


def load(path):
    try:
        return json.loads(pathlib.Path(path).read_text()), None
    except (OSError, ValueError) as problem:
        return None, "%s: %s" % (path, problem)


def self_test():
    """The frozen table scores its own copy as PASS, and a changed copy as FAIL with the change named."""
    import contextlib
    import copy
    import io
    import tempfile
    frozen = json.loads((HERE / "frozen.json.txt").read_text())
    perfect = grade(frozen["outputs"], frozen["differences"], frozen)
    if not perfect["ok"] or perfect["outputs_compared"] != 45 or perfect["entries_compared"] != 30:
        raise RuntimeError("a copy of the frozen table passes: %s" % perfect)
    outputs, differences = copy.deepcopy(frozen["outputs"]), copy.deepcopy(frozen["differences"])
    outputs["sum3"]["step"]["overflow"][2] += 1
    differences["gain"]["loud"]["control"]["count"] += 1
    broken = grade(outputs, differences, frozen)
    if broken["ok"] or broken["failures"] != 2 \
            or broken["first"][0] != "output sum3 step overflow: differs at sample 2: expected -1, got 0" \
            or not broken["first"][1].startswith("table gain loud control: expected"):
        raise RuntimeError("a changed sample and a changed entry are found and named: %s" % broken["first"])
    missing = grade({}, {}, frozen)
    if missing["ok"] or missing["failures"] != 75:
        raise RuntimeError("nothing given fails everything: %d" % missing["failures"])
    with tempfile.TemporaryDirectory() as folder:
        pathlib.Path(folder, "outputs.json.txt").write_text(json.dumps(frozen["outputs"]))
        pathlib.Path(folder, "differences.json.txt").write_text(json.dumps(frozen["differences"]))
        score = pathlib.Path(folder, "score.json.txt")
        with contextlib.redirect_stdout(io.StringIO()):
            codes = [main(["check.py", folder, "--out", str(score)])]
            pathlib.Path(folder, "differences.json.txt").write_text(json.dumps(differences))
            codes.append(main(["check.py", folder]))
            pathlib.Path(folder, "differences.json.txt").write_text("{")
            codes.append(main(["check.py", folder]))
            pathlib.Path(folder, "differences.json.txt").unlink()
            codes.append(main(["check.py", folder]))
        if codes != [0, 1, 2, 2] or not json.loads(score.read_text())["ok"]:
            raise RuntimeError("the command: exit 0 for a passing directory, 1 for a differing one, 2 for an unreadable one: %r"
                               % codes)
    print("check: self-test passed (45 outputs, 30 table entries)")
    return 0


def main(argv):
    if argv[1:] == ["--self-test"]:
        return self_test()
    if len(argv) in (2, 4) and argv[1] != "--out" and (len(argv) == 2 or argv[2] == "--out"):
        outputs, problem = load(pathlib.Path(argv[1]) / "outputs.json.txt")
        differences, problem2 = load(pathlib.Path(argv[1]) / "differences.json.txt")
        if problem or problem2:
            print("check: %s" % (problem or problem2))
            return 2
        score = grade(outputs, differences, json.loads((HERE / "frozen.json.txt").read_text()))
        for line in score["first"]:
            print("      " + line)
        print("Q-2: %s; %d of %d outputs and %d of %d table entries equal the frozen table" % (
            "PASS" if score["ok"] else "FAIL", score["outputs_equal"], score["outputs_compared"],
            score["entries_equal"], score["entries_compared"]))
        if len(argv) == 4:
            pathlib.Path(argv[3]).write_text(json.dumps(score, indent=1, sort_keys=True) + "\n")
        return 0 if score["ok"] else 1
    print(__doc__.strip().splitlines()[0] + "\n    --self-test\n    <session directory> [--out score.json.txt]")
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
