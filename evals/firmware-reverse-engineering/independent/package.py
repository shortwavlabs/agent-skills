"""The independent qualification package: derive it, check it, materialise it.

  package.py                 re-derive package.json.txt and heldout.json.txt in memory and compare them with the
                             committed bytes; write nothing
  package.py --write         the same, and write a file that does not exist (never over one that does)
  package.py --materialise D  write the package an analyst session will see into D, which must be new or empty
  package.py --self-test     the rules below on made-up data

What an independent analyst receives is the package: the manual, the images, the stimuli to run, the task and the
output contract. What it never receives is everything the package is derived from: the frozen expectations, the
generators, the reference interpreter, this repository's own analyst, and the held-out stimuli and their expected
outputs that its models will be scored on.

Both files are derived from the frozen documents and nothing else, so that either can be re-derived and compared at
any time. The held-out expectations are made here, before any evaluation, by the frozen reference interpreter, and
are refused unless the traced and the untraced interpreter and the mathematical oracle of each programme agree.
Standard library only.
"""
import hashlib
import json
import pathlib
import sys

sys.dont_write_bytecode = True
F00 = pathlib.Path(__file__).resolve().parent.parent / "f00"
sys.path.insert(0, str(F00))
import oracles                              # noqa: E402
import oracles_b                            # noqa: E402
import qualify                              # noqa: E402
import refsim                               # noqa: E402
import statusfacts                          # noqa: E402
import statusref                            # noqa: E402
import fx16                                 # noqa: E402
import freeze_b                             # noqa: E402

HERE = pathlib.Path(__file__).resolve().parent
MANIFEST = HERE / "package.json.txt"
HELDOUT = HERE / "heldout.json.txt"
VALUES = freeze_b.EDGES                     # the held-out samples are drawn from these thirty-two values
CONTROL = ([freeze_b.freeze.AMP] * 160, [(24, 0, 12345), (120, 0, 23456)])     # frames and values no frozen stimulus uses


def sha(data):
    return hashlib.sha256(data).hexdigest()


def serialise(doc):
    return (json.dumps(doc, sort_keys=True, indent=1) + "\n").encode()      # indented: no long lines in the repository


def samples(name, n):
    """n input samples from a linear congruential generator seeded by the image's name: the same on every machine."""
    state, out = int(sha(name.encode())[:8], 16), []
    for _ in range(n):
        state = (state * 1103515245 + 12345) % (1 << 31)
        out.append(VALUES[state >> 16 & 31])
    return out


def heldout_stimuli(name, entry):
    """What no analyst is shown: random samples for every image that runs, and mailbox writes where the image has a
    control path (its frozen stimuli include a write)."""
    out = [{"name": "random", "inputs": samples(name, 96), "params": []}]
    if any(st["params"] for st in entry["stimuli"]):
        out.append({"name": "control", "inputs": list(CONTROL[0]), "params": [list(w) for w in CONTROL[1]]})
    return out


def runnable(entry):
    want = next(v for v in entry["expected"].values() if isinstance(v, dict))
    return want["status"] != "error"


def derive():
    """(package manifest, held-out document). SystemExit at the first disagreement."""
    first, second = qualify.load()
    images = {}
    for name, entry in sorted(first["fixtures"].items()):
        images[name] = {"hex": entry["image"]["hex"], "sha256": entry["image"]["sha256"], "bytes": entry["image"]["bytes"],
                        "stimuli": entry["stimuli"], "base": entry["source"][:-4], "entry": entry}
    for name, entry in sorted(list(second["fixtures"].items()) + list(second["vectors"].items())):
        images[name] = {"hex": entry["image"]["hex"], "sha256": entry["image"]["sha256"], "bytes": entry["image"]["bytes"],
                        "stimuli": entry["stimuli"], "base": name, "entry": entry}
    # the package as an analyst sees it
    files = {"TASK.md": (HERE / "TASK.md").read_bytes(), "FORMAT.md": (HERE / "FORMAT.md").read_bytes(),
             "isa.md": (F00 / "isa.md").read_bytes()}
    first_bytes = (F00 / "frozen.json.txt").read_bytes()
    if hashlib.sha256(files["isa.md"]).hexdigest() != json.loads(first_bytes)["frozen"]["isa_md_sha256"]:
        raise SystemExit("isa.md is not the manual the frozen expectations were made from")
    for name, image in images.items():
        files["images/%s.hex" % name] = (image["hex"] + "\n").encode()
    files["stimuli.json.txt"] = serialise({name: image["stimuli"] for name, image in images.items()})
    listing = {"files": {path: {"sha256": sha(data), "bytes": len(data)} for path, data in sorted(files.items())}}
    files["MANIFEST.json.txt"] = serialise(listing)
    # the held-out stimuli and what the frozen reference interpreter gives for them
    heldout, loaded = {}, {}
    for name, image in images.items():
        if name in second["vectors"] or not runnable(image["entry"]):
            continue                                     # a vector has its one stimulus and no model; a broken image runs nothing
        source = image["base"] + ".asm"
        if source not in loaded:
            loaded[source] = fx16.assemble((F00 / "fixtures" / source).read_text())
        program = loaded[source]
        oracle = oracles_b.ORACLES[name] if name in second["fixtures"] else oracles.ORACLES[image["base"]]
        rows = []
        for st in heldout_stimuli(name, image["entry"]):
            traced = statusref.Traced(program).run(st["inputs"], st["params"])
            plain = refsim.Ref(program).run(st["inputs"], st["params"])
            want = oracle(st["inputs"], st["params"])
            if traced["status"] != plain["status"] or traced["outputs"] != plain["outputs"]:
                raise SystemExit("%s / %s (held out): the traced and the untraced interpreter disagree" % (name, st["name"]))
            if want is None:
                if traced["outputs"] or traced["status"] == "ok":
                    raise SystemExit("%s / %s (held out): output where the oracle has none" % (name, st["name"]))
            elif traced["outputs"] != want:
                raise SystemExit("%s / %s (held out): the reference interpreter and the oracle disagree\n  interpreter %r\n  oracle      %r"
                                 % (name, st["name"], traced["outputs"][:12], want[:12]))
            rows.append(dict(st, status=traced["status"], outputs=traced["outputs"], at_output=traced["at_output"],
                             facts_status=statusfacts.facts(traced["frames"], traced["at_output"])))
        heldout[name] = rows
    manifest = {"package": {"first_freeze_sha256": qualify.FROZEN_SHA256, "second_freeze_sha256": qualify.FROZEN_B_SHA256,
                            "images": {name: {"sha256": image["sha256"], "bytes": image["bytes"]} for name, image in images.items()},
                            "heldout_images": sorted(heldout)},
                "files": {path: sha(data) for path, data in sorted(files.items())},
                "heldout_sha256": sha(serialise(heldout))}
    return manifest, heldout, files


def materialise(directory, files, manifest):
    """Write the package into a new or empty directory and verify every file against the manifest."""
    target = pathlib.Path(directory)
    if target.exists() and any(target.iterdir()):
        raise SystemExit("%s is not empty: the package is written into a new or empty directory only" % target)
    (target / "images").mkdir(parents=True, exist_ok=True)
    for path, data in sorted(files.items()):
        (target / path).write_bytes(data)
        if sha((target / path).read_bytes()) != manifest["files"][path]:
            raise SystemExit("%s: what was written is not what the manifest names" % path)
    return len(files)


def self_test():
    if samples("gain", 4) != samples("gain", 4) or len(set(samples("gain", 96))) < 20:
        raise RuntimeError("the held-out samples are the same on every run and use most of the values")
    if samples("gain", 96) == samples("comb", 96):
        raise RuntimeError("each image has held-out samples of its own")
    manifest, heldout, files = derive()
    if serialise(manifest) != MANIFEST.read_bytes() or serialise(heldout) != HELDOUT.read_bytes():
        raise RuntimeError("the committed package and held-out files are not what this derives")
    if len(manifest["package"]["images"]) != 45 or len(manifest["package"]["heldout_images"]) != 21:
        raise RuntimeError("forty-five images, twenty-one of them with held-out stimuli: %d %d" % (len(manifest["package"]["images"]), len(manifest["package"]["heldout_images"])))
    # nothing an analyst must not see is in the package: no grader's program, no held-out value, no commit
    text = b"".join(data for path, data in files.items() if not path.startswith("images/")).decode()
    for word in ("oracle", "qualify", "refsim", "12345", "23456", "4beddb9", "42b7478"):
        if word in text:
            raise RuntimeError("the package names %r, which is the grader's" % word)
    if any(path.startswith("images/") and b" " not in data for path, data in files.items()):
        raise RuntimeError("an image is not hex text")
    # a wrong image, a wrong task: both make the manifest differ
    if dict(files, **{"TASK.md": files["TASK.md"] + b"\n"})["TASK.md"] == files["TASK.md"] or \
            sha(files["TASK.md"] + b"\n") == manifest["files"]["TASK.md"]:
        raise RuntimeError("a changed task must change its digest")
    print("package: self-test passed")


if __name__ == "__main__":
    if "--self-test" in sys.argv:
        self_test()
        sys.exit(0)
    manifest, heldout, files = derive()
    written = []
    for path, raw in ((MANIFEST, serialise(manifest)), (HELDOUT, serialise(heldout))):
        if not path.exists():
            if "--write" not in sys.argv:
                raise SystemExit("%s does not exist: --write creates it" % path.name)
            path.write_bytes(raw)
            written.append(path.name)
        elif path.read_bytes() != raw:
            raise SystemExit("%s is not what this derives now: sha256 of the file %s, of the derivation %s" % (path.name, sha(path.read_bytes()), sha(raw)))
    if written:
        print("package: written %s" % " and ".join(written))
    elif "--materialise" in sys.argv:
        where = sys.argv[sys.argv.index("--materialize" if "--materialize" in sys.argv else "--materialise") + 1]
        count = materialise(where, files, manifest)
        print("package: %d files written to %s and verified against package.json.txt" % (count, where))
    else:
        print("package: package.json.txt and heldout.json.txt are what this derives (%d images, %d with held-out stimuli)"
              % (len(manifest["package"]["images"]), len(manifest["package"]["heldout_images"])))
