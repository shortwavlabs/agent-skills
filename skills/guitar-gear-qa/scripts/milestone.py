#!/usr/bin/env python3
"""Write an empty milestone manifest for a runtime-pipeline phase, and check a filled one.

  milestone.py new --phase A|B|C|D [--out FILE]
  milestone.py check MANIFEST.json [--root DIR] [--deep]
  milestone.py --self-test

A milestone manifest is the record of one completed phase of references/runtime-pipeline.md. `check` reads it and the
files it names; it changes nothing. Paths in a manifest are relative to --root (default: the manifest's folder), and
may not be absolute or contain "..". Every manifest of a product shares one root: with a folder per phase, pass the
folder above them as --root, and the manifests named in depends_on are read against that same root.

  kind, schema_version   "runtime-milestone", 1
  phase, title, date     "A".."D", text, YYYY-MM-DD
  identities             [{"role", "path", "sha256"}]  source, derivative, asset, page bundle, scene code ...
  oracles                [{"runtime": "browser-harness" | "target-webview", "runtime_version", "checksums", "sha256"}]
                         `checksums` is a file of "<sha256>  <name>" lines beside the captures; `sha256` is its digest
  versions               {name: version}  tools and runtimes
  verification           [{"check", "result": "PASS" | "FAIL" | "NOT CHECKED" | "NOT APPLICABLE", "evidence"}]
  limitations            [text]
  owner_acceptance       {"required": bool, "by", "date", "statement", "covers": [sha256 ...]}  by/date/statement are
                         null until the owner has accepted; `covers` lists digests recorded in this manifest.
                         Phases A and D always require it. At B or C, "required": false needs a "reason" (for
                         example: nothing visible changed, every view identical to the oracle)
  depends_on             [{"phase", "manifest", "sha256"}]  earlier phases, each checked in turn

Exit status of `check`:
  0  consistent: complete, every digest matches, no check failed, acceptance recorded where required
  1  incomplete: a file is missing or changed, a check failed, acceptance is required and not recorded, or an earlier
     phase is no longer consistent
  2  invalid: not a manifest, a placeholder left in, an unsafe path, a missing dependency on an earlier phase

This tool checks that evidence is present and consistent. It cannot know whether the owner accepted anything and has
no command that writes an acceptance: "consistent" never means "approved". --deep also hashes every capture listed in
an oracle's checksum file.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import tempfile
from pathlib import Path

PHASES = "ABCD"
RESULTS = ("PASS", "FAIL", "NOT CHECKED", "NOT APPLICABLE")
RUNTIMES = ("browser-harness", "target-webview")
HEX = re.compile(r"^[0-9a-f]{64}$")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
PLACEHOLDER = re.compile(r"^<[^<>]*>$")       # a whole value such as "<sha256>", not "p99.9 < 8, patch > 16"


def skeleton(phase: str) -> dict:
    earlier = [{"phase": p, "manifest": f"<path of the phase {p} manifest>", "sha256": "<its sha256>"}
               for p in PHASES[:PHASES.index(phase)] if p != "C"]
    return {
        "kind": "runtime-milestone", "schema_version": 1, "phase": phase,
        "title": "<what this milestone is>", "date": "<YYYY-MM-DD>",
        "identities": [{"role": "<master | derivative | asset | page-bundle | scene-code>", "path": "<relative path>",
                        "sha256": "<sha256>"}],
        "oracles": [{"runtime": "target-webview" if phase == "D" else "browser-harness",
                     "runtime_version": "<browser or WebView, and OS, versions>",
                     "checksums": "<relative path of the captures' checksum file>", "sha256": "<its sha256>"}],
        "versions": {"<tool or runtime>": "<version>"},
        "verification": [{"check": "<what was checked>", "result": "NOT CHECKED", "evidence": "<file, command or note>"}],
        "limitations": ["<what is not done, not tested or known to be wrong>"],
        "owner_acceptance": {"required": True, "by": None, "date": None, "statement": None, "covers": []},
        "depends_on": earlier,
    }


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def resolve(root: Path, rel, invalid: list, what: str) -> Path | None:
    if not isinstance(rel, str) or not rel:
        invalid.append(f"{what}: path missing")
        return None
    p = Path(rel)
    if p.is_absolute() or ".." in p.parts or re.match(r"^[A-Za-z]:", rel):
        invalid.append(f"{what}: path must be relative to --root, without '..': {rel}")
        return None
    return root / p


def file_state(path: Path | None, digest, what: str, invalid: list, incomplete: list) -> None:
    if not isinstance(digest, str) or not HEX.match(digest):
        invalid.append(f"{what}: sha256 must be 64 lowercase hex digits")
    elif path is not None:
        if not path.is_file():
            incomplete.append(f"{what}: missing (cannot be verified): {path.name}")
        elif sha256(path) != digest:
            incomplete.append(f"{what}: stale, the file no longer has the recorded digest: {path.name}")


def strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for k, v in value.items():
            yield from strings(k)
            yield from strings(v)
    elif isinstance(value, list):
        for v in value:
            yield from strings(v)


def check(manifest: Path, root: Path, deep: bool, seen: tuple = ()) -> tuple[list, list, list, dict | None]:
    """Returns (invalid, incomplete, notes, data)."""
    invalid: list = []
    incomplete: list = []
    notes: list = []
    try:
        data = json.loads(manifest.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return [f"cannot read {manifest.name}: {type(e).__name__}"], [], [], None
    if not isinstance(data, dict) or data.get("kind") != "runtime-milestone" or data.get("schema_version") != 1:
        return ['not a milestone manifest: kind must be "runtime-milestone" and schema_version 1'], [], [], None
    left = sorted({s for s in strings(data) if PLACEHOLDER.search(s)})
    if left:
        invalid.append(f"{len(left)} placeholder(s) left in, for example {left[0]}")
    phase = data.get("phase")
    if phase not in tuple(PHASES):
        invalid.append("phase must be A, B, C or D")
        phase = None
    for key in ("title", "date"):
        if not isinstance(data.get(key), str) or not data[key].strip():
            invalid.append(f"{key}: missing")
    if isinstance(data.get("date"), str) and not DATE.match(data["date"]) and not PLACEHOLDER.search(data["date"]):
        invalid.append("date must be YYYY-MM-DD")
    for key in ("identities", "oracles", "verification", "limitations", "depends_on"):
        if not isinstance(data.get(key), list):
            invalid.append(f"{key}: must be a list (empty if there is nothing to record)")
            data[key] = []
    if not isinstance(data.get("versions"), dict):
        invalid.append("versions: must be an object")

    recorded = set()
    if not data["identities"]:
        invalid.append("identities: at least one source or asset must be identified")
    for i, item in enumerate(data["identities"]):
        what = f"identity {i + 1}" + (f" ({item.get('role')})" if isinstance(item, dict) and item.get("role") else "")
        if not isinstance(item, dict) or not isinstance(item.get("role"), str):
            invalid.append(f"identity {i + 1}: needs role, path and sha256")
            continue
        file_state(resolve(root, item.get("path"), invalid, what), item.get("sha256"), what, invalid, incomplete)
        if isinstance(item.get("sha256"), str):
            recorded.add(item["sha256"])

    runtimes = set()
    for i, item in enumerate(data["oracles"]):
        what = f"oracle {i + 1}"
        if not isinstance(item, dict) or item.get("runtime") not in RUNTIMES:
            invalid.append(f"{what}: runtime must be one of {', '.join(RUNTIMES)}")
            continue
        what += f" ({item['runtime']})"
        runtimes.add(item["runtime"])
        if not isinstance(item.get("runtime_version"), str) or not item["runtime_version"].strip():
            invalid.append(f"{what}: runtime_version missing: an oracle without its runtime's version has no provenance")
        sums = resolve(root, item.get("checksums"), invalid, what)
        file_state(sums, item.get("sha256"), what, invalid, incomplete)
        if isinstance(item.get("sha256"), str):
            recorded.add(item["sha256"])
        if deep and sums is not None and sums.is_file():
            lines = [ln.split(None, 1) for ln in sums.read_text(encoding="utf-8", errors="replace").splitlines() if ln.strip()]
            if not lines:
                incomplete.append(f"{what}: the checksum file lists no capture")
            for parts in lines:
                name = parts[1].lstrip("*").strip() if len(parts) == 2 else ""
                target = resolve(sums.parent, name, incomplete, f"{what} capture")
                if not HEX.match(parts[0]) or target is None:
                    incomplete.append(f"{what}: unreadable line in the checksum file")
                elif not target.is_file():
                    incomplete.append(f"{what}: capture missing: {name}")
                elif sha256(target) != parts[0]:
                    incomplete.append(f"{what}: capture changed since the oracle was frozen: {name}")
            notes.append(f"{what}: {len(lines)} captures hashed")
    if phase == "D" and "target-webview" not in runtimes:
        invalid.append("phase D needs a target-webview oracle: a browser capture is not evidence for the plug-in")
    if phase in ("A", "B", "C") and not runtimes:
        invalid.append(f"phase {phase} needs a frozen oracle")

    counts = dict.fromkeys(RESULTS, 0)
    for i, item in enumerate(data["verification"]):
        if not isinstance(item, dict) or item.get("result") not in RESULTS or not isinstance(item.get("check"), str):
            invalid.append(f"verification {i + 1}: needs check, and result one of {', '.join(RESULTS)}")
            continue
        counts[item["result"]] += 1
        if item["result"] == "FAIL":
            incomplete.append(f"verification failed: {item['check']}")
        if item["result"] in ("PASS", "FAIL") and not (isinstance(item.get("evidence"), str) and item["evidence"].strip()):
            invalid.append(f"verification {i + 1}: a {item['result']} needs its evidence")
    if not data["verification"]:
        invalid.append("verification: nothing was recorded as checked")
    notes.append("verification: " + ", ".join(f"{n} {r}" for r, n in counts.items() if n))

    acc = data.get("owner_acceptance")
    if not isinstance(acc, dict) or not isinstance(acc.get("required"), bool) or not isinstance(acc.get("covers", []), list):
        invalid.append("owner_acceptance: needs required (true or false), by, date, statement and covers")
    else:
        given = [acc.get(k) for k in ("by", "date", "statement")]
        if all(isinstance(v, str) and v.strip() for v in given):
            covers = acc.get("covers", [])
            if not covers:
                invalid.append("owner_acceptance: covers must list the digests the owner accepted")
            for d in covers:
                if not isinstance(d, str) or d not in recorded:
                    invalid.append("owner_acceptance: covers a digest this manifest does not record")
            notes.append(f"acceptance recorded: by {acc['by']} on {acc['date']}, covering {len(covers)} digest(s)")
        elif any(v is not None for v in given):
            invalid.append("owner_acceptance: by, date and statement are given together or are all null")
        elif acc["required"]:
            incomplete.append("owner acceptance is required and not recorded: the phase is not accepted")
        elif phase in ("A", "D"):
            invalid.append(f"owner_acceptance: phase {phase} always requires the owner's acceptance; it cannot be marked not required")
        elif not (isinstance(acc.get("reason"), str) and acc["reason"].strip()):
            invalid.append("owner_acceptance: \"required\": false needs a reason")
        else:
            notes.append(f"acceptance: recorded as not required ({acc['reason']})")

    needs = {"A": "", "B": "A", "C": "AB", "D": "AB"}.get(phase or "A", "")
    reached = set()
    broken = False                     # a declared dependency that could not be followed: what it reaches is unknown
    for i, dep in enumerate(data["depends_on"]):
        what = f"dependency {i + 1}"
        if not isinstance(dep, dict) or dep.get("phase") not in tuple(PHASES):
            invalid.append(f"{what}: needs phase, manifest and sha256")
            continue
        what += f" (phase {dep['phase']})"
        if phase and PHASES.index(dep["phase"]) >= PHASES.index(phase):
            invalid.append(f"{what}: a phase depends on earlier phases only")
            continue
        path = resolve(root, dep.get("manifest"), invalid, what)
        before = len(invalid) + len(incomplete)
        file_state(path, dep.get("sha256"), what, invalid, incomplete)
        if path is None or len(invalid) + len(incomplete) != before:
            broken = True
            continue
        if path.resolve() in seen:
            invalid.append(f"{what}: manifests depend on each other in a circle")
            continue
        d_invalid, d_incomplete, _, d_data = check(path, root, deep, seen + (manifest.resolve(),))
        if d_data is None or d_data.get("phase") != dep["phase"]:
            invalid.append(f"{what}: that file is not a phase {dep['phase']} manifest")
        elif d_invalid or d_incomplete:
            broken = True
            incomplete.append(f"{what}: no longer consistent: " + "; ".join((d_invalid + d_incomplete)[:3]))
        else:
            reached |= {dep["phase"]} | d_data.get("_reached", set())
    for p in needs:
        if p not in reached and not broken:
            invalid.append(f"phase {phase} must depend on a consistent phase {p} manifest (depends_on)")
    data["_reached"] = reached
    return invalid, incomplete, notes, data


def report(manifest: Path, root: Path, deep: bool) -> int:
    invalid, incomplete, notes, data = check(manifest, root, deep)
    phase = data.get("phase") if data else "?"
    for line in notes:
        print(f"note: {line}")
    for line in invalid:
        print(f"invalid: {line}")
    for line in incomplete:
        print(f"incomplete: {line}")
    if data:
        for line in data.get("limitations", []):
            print(f"limitation: {line}")
    if invalid:
        print(f"verdict: invalid (phase {phase}): correct the manifest")
        return 2
    if incomplete:
        print(f"verdict: incomplete (phase {phase}): do not rely on this phase until every line above is resolved")
        return 1
    print(f"verdict: consistent (phase {phase}): the recorded evidence is present and unchanged. This is not an approval.")
    return 0


def self_test() -> int:
    failures: list = []

    def expect(name: str, got, want) -> None:
        if got != want:
            failures.append(f"{name}: got {got!r}, expected {want!r}")

    def write(path: Path, obj) -> str:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(obj if isinstance(obj, str) else json.dumps(obj, indent=1), encoding="utf-8")
        return sha256(path)

    def status(path: Path, root: Path, deep: bool = False) -> int:
        invalid, incomplete, _, _ = check(path, root, deep)
        return 2 if invalid else 1 if incomplete else 0

    def said(path: Path, root: Path, word: str) -> bool:
        invalid, incomplete, _, _ = check(path, root, False)
        return any(word in line for line in invalid + incomplete)

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        asset = write(root / "asset/gear.glb", "glb bytes")
        view = write(root / "oracle/front.png", "png bytes")
        sums = write(root / "oracle/SHA256SUMS", f"{view}  front.png\n")

        def manifest(phase: str, runtime: str = "browser-harness", **changes) -> dict:
            m = {"kind": "runtime-milestone", "schema_version": 1, "phase": phase, "title": "fixture", "date": "2026-01-02",
                 "identities": [{"role": "asset", "path": "asset/gear.glb", "sha256": asset}],
                 "oracles": [{"runtime": runtime, "runtime_version": "fixture 1", "checksums": "oracle/SHA256SUMS", "sha256": sums}],
                 "versions": {"tool": "1"},
                 "verification": [{"check": "contract", "result": "PASS", "evidence": "report.json"},
                                  {"check": "second host", "result": "NOT CHECKED", "evidence": ""}],
                 "limitations": ["one host only"],
                 "owner_acceptance": {"required": True, "by": "owner", "date": "2026-01-02", "statement": "accepted", "covers": [asset]},
                 "depends_on": []}
            m.update(changes)
            return m

        a = root / "a.json"
        a_digest = write(a, manifest("A"))
        expect("complete phase A", status(a, root), 0)
        expect("deep, captures unchanged", status(a, root, True), 0)
        dep_a = {"phase": "A", "manifest": "a.json", "sha256": a_digest}
        b = root / "b.json"
        b_digest = write(b, manifest("B", depends_on=[dep_a]))
        expect("phase B on A", status(b, root), 0)
        dep_b = {"phase": "B", "manifest": "b.json", "sha256": b_digest}
        d = root / "d.json"
        write(d, manifest("D", "target-webview", depends_on=[dep_b]))
        expect("phase D reaches A through B", status(d, root), 0)

        x = root / "x.json"
        none = {"required": True, "by": None, "date": None, "statement": None, "covers": []}
        write(x, manifest("A", owner_acceptance=none))
        expect("acceptance required and absent", status(x, root), 1)
        expect("says not accepted", said(x, root, "not accepted"), True)
        write(x, manifest("A", owner_acceptance=dict(none, required=False, reason="none needed")))
        expect("phase A cannot waive acceptance", status(x, root), 2)
        write(x, manifest("D", "target-webview", depends_on=[dep_b], owner_acceptance=dict(none, required=False, reason="none needed")))
        expect("phase D cannot waive acceptance", status(x, root), 2)
        write(x, manifest("B", depends_on=[dep_a], owner_acceptance=dict(none, required=False)))
        expect("phase B waiver without a reason", status(x, root), 2)
        write(x, manifest("B", depends_on=[dep_a], owner_acceptance=dict(none, required=False, reason="no visible change")))
        expect("phase B waiver with a reason", status(x, root), 0)
        write(x, manifest("A", verification=[{"check": "p99.9 < 8 codes, patch > 16 px", "result": "PASS", "evidence": "a <b> c"}]))
        expect("angle brackets inside evidence are not placeholders", status(x, root), 0)
        write(x, manifest("A", identities=[{"role": "asset", "path": "asset/gear.glb", "sha256": ["x"]}]))
        expect("a list where a digest belongs", status(x, root), 2)
        write(x, manifest("A", owner_acceptance={"required": True, "by": "o", "date": "d", "statement": "s", "covers": [{"x": 1}]}))
        expect("an object in covers", status(x, root), 2)
        pa = root / "evidence/phase-a/milestone.json"
        pb = root / "evidence/phase-b/milestone.json"
        pa_digest = write(pa, manifest("A"))
        write(pb, manifest("B", depends_on=[{"phase": "A", "manifest": "evidence/phase-a/milestone.json", "sha256": pa_digest}]))
        expect("a folder per phase, one shared root", status(pb, root), 0)
        expect("a folder per phase, default root: files not found", status(pb, pb.parent), 1)
        write(x, manifest("A", owner_acceptance=dict(none, by="owner")))
        expect("half an acceptance", status(x, root), 2)
        write(x, manifest("A", owner_acceptance={"required": True, "by": "o", "date": "d", "statement": "s", "covers": ["0" * 64]}))
        expect("acceptance of an unrecorded digest", status(x, root), 2)
        write(x, manifest("A", title="<what this milestone is>"))
        expect("placeholder left in", status(x, root), 2)
        write(x, manifest("A", identities=[{"role": "asset", "path": "../gear.glb", "sha256": asset}]))
        expect("path leaving the root", status(x, root), 2)
        write(x, manifest("A", identities=[{"role": "asset", "path": str(root / "asset/gear.glb"), "sha256": asset}]))
        expect("absolute path", status(x, root), 2)
        write(x, manifest("A", identities=[{"role": "asset", "path": "asset/absent.glb", "sha256": asset}]))
        expect("missing file is not verified", status(x, root), 1)
        write(x, manifest("A", verification=[{"check": "normals", "result": "FAIL", "evidence": "audit.json"}]))
        expect("failed check", status(x, root), 1)
        write(x, manifest("A", verification=[{"check": "normals", "result": "PASS", "evidence": ""}]))
        expect("PASS without evidence", status(x, root), 2)
        write(x, manifest("A", oracles=[]))
        expect("no oracle", status(x, root), 2)
        write(x, manifest("D", depends_on=[dep_b]))
        expect("phase D with a browser oracle only", status(x, root), 2)
        write(x, manifest("B"))
        expect("phase B without phase A", status(x, root), 2)
        write(x, manifest("B", depends_on=[dict(dep_a, sha256="0" * 64)]))
        expect("dependency by a wrong digest", status(x, root), 1)
        write(x, manifest("B", depends_on=[dict(dep_a, manifest="absent.json")]))
        expect("dependency missing", status(x, root), 1)
        write(x, manifest("A", depends_on=[dep_b]))
        expect("dependency on a later phase", status(x, root), 2)
        write(x, "not json")
        expect("unreadable", status(x, root), 2)
        write(x, skeleton("C"))
        expect("an unfilled skeleton is invalid", status(x, root), 2)
        expect("a skeleton records no acceptance", skeleton("D")["owner_acceptance"]["by"], None)

        write(root / "oracle/front.png", "other bytes")
        expect("capture changed, shallow check", status(a, root), 0)
        expect("capture changed, deep check", status(a, root, True), 1)
        write(root / "oracle/front.png", "png bytes")
        write(root / "asset/gear.glb", "changed after acceptance")
        expect("asset changed after acceptance", status(a, root), 1)
        expect("says stale", said(a, root, "stale"), True)
        expect("a later phase inherits the stale state", status(d, root), 1)

    for line in failures:
        print(f"FAIL {line}")
    print("milestone.py self-test: " + ("FAILED" if failures else "ok"))
    return 1 if failures else 0


def main() -> int:
    ap = argparse.ArgumentParser(prog="milestone.py", allow_abbrev=False, description="Write an empty milestone manifest for a "
                                 "runtime-pipeline phase, or check a filled one. Checks evidence; never records an approval.")
    ap.add_argument("--self-test", action="store_true", help="run the built-in fixtures and exit")
    sub = ap.add_subparsers(dest="command")
    new = sub.add_parser("new", help="print an empty manifest, or write it to --out (never overwrites)")
    new.add_argument("--phase", required=True, choices=tuple(PHASES))
    new.add_argument("--out", type=Path)
    chk = sub.add_parser("check", help="exit 0 consistent, 1 incomplete, 2 invalid; changes nothing")
    chk.add_argument("manifest", type=Path)
    chk.add_argument("--root", type=Path, help="folder the manifest's paths are relative to (default: the manifest's folder)")
    chk.add_argument("--deep", action="store_true", help="also hash every capture listed in the oracles' checksum files")
    args = ap.parse_args()
    if args.self_test:
        return self_test()
    if args.command == "new":
        text = json.dumps(skeleton(args.phase), indent=2) + "\n"
        if args.out is None:
            sys.stdout.write(text)
            return 0
        try:
            with args.out.open("x", encoding="utf-8") as f:
                f.write(text)
        except FileExistsError:
            print(f"error: {args.out} exists: not overwritten", file=sys.stderr)
            return 2
        print(f"written: {args.out} (fill in every <placeholder>; owner_acceptance stays null until the owner accepts)")
        return 0
    if args.command == "check":
        if not args.manifest.is_file():
            print(f"error: no such manifest: {args.manifest}", file=sys.stderr)
            return 2
        return report(args.manifest, (args.root or args.manifest.parent).resolve(), args.deep)
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
