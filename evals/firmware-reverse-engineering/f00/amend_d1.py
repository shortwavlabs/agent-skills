"""Apply amendment D1 to the original frozen file: write frozen.json.txt.

An amendment of frozen evidence is the owner's decision (risk level R3). This is the only way the amended file is
written: from the original, by qualify.amend, and only with --write and --approved, which must quote the owner. The
original is never written. Nothing else in the amended file can differ: qualify.intact re-derives it on every run.

  amend_d1.py                     says what the amendment is and whether the file holds it; writes nothing
  amend_d1.py --write --approved "..."   writes frozen.json.txt when it is missing; refuses to overwrite anything
  amend_d1.py --self-test        the three outcomes on copies in a temporary folder
Standard library only.
"""
import argparse
import hashlib
import pathlib
import sys
import tempfile

sys.dont_write_bytecode = True          # no __pycache__ behind: the repository's validator scans the whole tree
import qualify                          # noqa: E402

APPROVAL = "Correct D1 while preserving the original frozen listing and original results."


def apply(original_path, amended_path, approved, write):
    """(exit status, lines). approved is the owner's statement; write allows the file to be created."""
    original = original_path.read_bytes()
    if hashlib.sha256(original).hexdigest() != qualify.FROZEN_ORIGINAL_SHA256:
        return 1, ["the original is not the committed file: sha256 %s" % hashlib.sha256(original).hexdigest()]
    try:
        amended = qualify.amend(original)
    except (ValueError, KeyError, TypeError) as trouble:
        return 1, ["amendment D1 cannot be made: %s" % trouble]
    lines = ["original %s: %d bytes, sha256 %s" % (original_path.name, len(original), hashlib.sha256(original).hexdigest()),
             "amended %d bytes, sha256 %s; changes: %s" % (len(amended), hashlib.sha256(amended).hexdigest(),
                                                          "; ".join("%s -> %s in %s" % (old, new, name) for name, changes in qualify.D1.items() for old, new in changes))]
    current = amended_path.read_bytes() if amended_path.exists() else None
    if current == amended:
        return 0, lines + ["%s already holds the amendment" % amended_path.name]
    if current is not None:
        return 1, lines + ["%s exists and is not the amendment (sha256 %s): not overwritten" % (amended_path.name, hashlib.sha256(current).hexdigest())]
    if not write:
        return 0, lines + ["%s is missing: --write --approved \"...\" creates it" % amended_path.name]
    if approved.strip().rstrip(".") != APPROVAL.rstrip("."):
        return 1, lines + ["--approved must quote the owner's approval: %s" % APPROVAL]
    amended_path.write_bytes(amended)
    return 0, lines + ["%s written" % amended_path.name]


def self_test():
    """The amendment on copies in a temporary folder: created once, recognised, never overwriting, never without approval."""
    original = qualify.FROZEN_ORIGINAL.read_bytes()
    with tempfile.TemporaryDirectory() as folder:
        folder = pathlib.Path(folder)
        (folder / "frozen.v1.json.txt").write_bytes(original)
        target = folder / "frozen.json.txt"
        code, lines = apply(folder / "frozen.v1.json.txt", target, "", False)
        if code or target.exists() or "is missing" not in lines[-1]:
            raise RuntimeError("without --write nothing is written: %r" % lines)
        code, _ = apply(folder / "frozen.v1.json.txt", target, "approved by nobody in particular", True)
        if code == 0 or target.exists():
            raise RuntimeError("a statement that is not the owner's approval must not write")
        code, _ = apply(folder / "frozen.v1.json.txt", target, "The owner wrote: " + APPROVAL, True)
        if code == 0 or target.exists():
            raise RuntimeError("only the owner's statement itself writes: a paraphrase does not")
        code, lines = apply(folder / "frozen.v1.json.txt", target, APPROVAL, True)
        if code or target.read_bytes() != qualify.amend(original) or lines[-1] != "frozen.json.txt written":
            raise RuntimeError("the approval writes the amendment")
        code, lines = apply(folder / "frozen.v1.json.txt", target, APPROVAL, True)
        if code or "already holds" not in lines[-1]:
            raise RuntimeError("a second application changes nothing")
        target.write_bytes(qualify.amend(original) + b"\n")
        code, lines = apply(folder / "frozen.v1.json.txt", target, APPROVAL, True)
        if code == 0 or target.read_bytes() != qualify.amend(original) + b"\n":
            raise RuntimeError("a file that is not the amendment is never overwritten")
        (folder / "frozen.v1.json.txt").write_bytes(original + b"\n")
        code, _ = apply(folder / "frozen.v1.json.txt", folder / "other.txt", APPROVAL, True)
        if code == 0 or (folder / "other.txt").exists():
            raise RuntimeError("a changed original amends nothing")
    if apply(pathlib.Path(qualify.FROZEN_ORIGINAL), pathlib.Path(qualify.FROZEN), "", False)[0]:
        raise RuntimeError("in the repository the amendment must be recognised or missing, never refused")
    print("amend_d1: self-test passed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Amendment D1 of the frozen F00 expectations.")
    parser.add_argument("--approved", default="", help="the owner's approval, quoted")
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--write", action="store_true", help="create frozen.json.txt when it is missing")
    args = parser.parse_args()
    if args.self_test and not (args.write or args.approved):
        self_test()
    elif args.self_test:
        parser.error("--self-test takes nothing else")
    else:
        code, lines = apply(qualify.FROZEN_ORIGINAL, qualify.FROZEN, args.approved, args.write)
        for line in lines:
            print(line)
        sys.exit(code)
