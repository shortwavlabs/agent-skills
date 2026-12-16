#!/usr/bin/env python3
"""Write an empty milestone manifest for a runtime-pipeline phase, and check a filled one.

  milestone.py new --phase A|B|C|D [--out FILE]
  milestone.py check MANIFEST.json [--root DIR] [--shallow]
  milestone.py --self-test

A milestone manifest is the record of one completed phase of references/runtime-pipeline.md. `check` reads it and the
files it names; it changes nothing. Paths in a manifest are relative to --root (default: the manifest's folder), may
not be absolute or contain "..", and may not lead out of the root through a link. Every manifest of a product shares
one root: with a folder per phase, pass the folder above them as --root, and the manifests named in depends_on are
read against that same root.

  kind, schema_version   "runtime-milestone", 1
  phase, title, date     "A".."D", text, YYYY-MM-DD
  identities             [{"role", "path", "sha256"}]  one has the role "asset" (the GLB); others: master, derivative,
                         page-bundle, scene-code ... The same role in a later phase means the same thing
  oracles                [{"runtime": "browser-harness" | "target-webview" | "real-host", "runtime_version", "checksums", "sha256"}]
                         `checksums` is a file of "<sha256>  <name>" lines beside the captures; `sha256` is its digest
  versions               {name: version}  tools and runtimes
  verification           [{"id", "check", "result", "evidence", "reason"}]
                         result    PASS | FAIL | NOT CHECKED | NOT APPLICABLE (the last needs a "reason")
                         evidence  {"file": path, "sha256": digest} for a report, log or written note that exists, or
                                   {"note": text} for a remark or a command description, which nothing can verify
                         id        names one of the phase's exit checks (`new` lists them); a check without an id is
                                   optional. An exit check counts only as PASS with file evidence, or as NOT
                                   APPLICABLE with its reason; NOT CHECKED leaves the phase incomplete
  limitations            [text]  what is not done, not tested or known to be wrong
  owner_acceptance       {"required": bool, "by", "date", "statement", "covers": [sha256 ...]}  by/date/statement are
                         null until the owner has accepted; `covers` lists digests recorded in this manifest.
                         Phases A and D always require it. At B or C, "required": false needs a "reason"
  depends_on             [{"phase", "manifest", "sha256"}]  earlier phases, each checked in turn. B needs A; C and D
                         need A and B; D needs C, or "skips": {"C": "why no optimization was needed"}
  derived                [{"role", "reason"}]  an identity whose digest differs from the same role in an earlier
                         phase (an optimized asset, a rebuilt page): say how this one was accepted. Without it, a
                         different asset or renderer cannot inherit the earlier acceptance

Exit status of `check`:
  0  consistent: every exit check is done, every file and capture has its recorded digest, acceptance is recorded
     where required, and the earlier phases are consistent
  1  incomplete: something is missing, changed, unreadable, failed, not checked or not accepted; or --shallow was
     given, which reads the checksum lists but hashes no capture and therefore never closes a phase
  2  invalid: not a manifest, a placeholder left in, an unsafe path, a malformed entry, a missing dependency

This tool checks that evidence is present and consistent. It cannot know whether the owner accepted anything and has
no command that writes an acceptance: "consistent" never means "approved".
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import io
import json
import os
import re
import sys
import tempfile
from pathlib import Path

PHASES = "ABCD"
RESULTS = ("PASS", "FAIL", "NOT CHECKED", "NOT APPLICABLE")
RUNTIMES = ("browser-harness", "target-webview", "real-host")
HEX = re.compile(r"^[0-9a-f]{64}$")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
PLACEHOLDER = re.compile(r"^<[^<>]*>$")       # a whole value such as "<sha256>", not "p99.9 < 8, patch > 16"
EXIT_CHECKS = {                               # the exit evidence of references/runtime-pipeline.md, phase by phase
    "A": {"asset-validation": "contract, mesh and normal validators on the exported asset",
          "oracle-repeatable": "the browser-harness captures repeat, and are frozen",
          "target-webview-smoke": "the page renders in the target WebView, with every extension and image format it needs",
          "target-webview-memory-baseline": "physical footprint of the web content process, after load and settled"},
    "B": {"controls-and-states": "every control and state exercised against its contract",
          "displays-oblique-and-orbit": "dynamic displays checked in an oblique view and during orbit",
          "oracle-state-views": "the oracle extended with the state views"},
    "C": {"target-webview-profile": "a profile in the target WebView names the cost being reduced",
          "candidate-ledger": "one change per candidate, class declared first, ACCEPT or REJECT with the measurement",
          "oracle-comparison": "accepted candidates compared with the frozen oracle"},
    "D": {"oracle-repeatable": "the target-WebView captures from the plug-in repeat, and are frozen",
          "host-automation-and-restore": "automation, playback and state restore in a host",
          "offline-load": "the packaged editor loads with no network and no dev server",
          "lifecycle-and-instances": "open/close cycles and several instances",
          "memory-per-instance": "physical footprint per editor instance in the target WebView"},
}


def skeleton(phase: str) -> dict:
    earlier = [{"phase": p, "manifest": f"<path of the phase {p} manifest>", "sha256": "<its sha256>"}
               for p in PHASES[:PHASES.index(phase)]]
    return {
        "kind": "runtime-milestone", "schema_version": 1, "phase": phase,
        "title": "<what this milestone is>", "date": "<YYYY-MM-DD>",
        "identities": [{"role": "asset", "path": "<relative path of the GLB>", "sha256": "<sha256>"},
                       {"role": "<master | derivative | page-bundle | scene-code>", "path": "<relative path>", "sha256": "<sha256>"}],
        "oracles": [{"runtime": "target-webview" if phase == "D" else "browser-harness",
                     "runtime_version": "<browser or WebView, and OS, versions>",
                     "checksums": "<relative path of the captures' checksum file>", "sha256": "<its sha256>"}],
        "versions": {"<tool or runtime>": "<version>"},
        "verification": [{"id": i, "check": text, "result": "NOT CHECKED",
                          "evidence": {"file": "<relative path of the report or log>", "sha256": "<its sha256>"}}
                         for i, text in EXIT_CHECKS[phase].items()],
        "limitations": ["<what is not done, not tested or known to be wrong>"],
        "owner_acceptance": {"required": True, "by": None, "date": None, "statement": None, "covers": []},
        "depends_on": earlier,
        **({"skips": {"C": "<only if there is no phase C manifest: why no optimization was needed>"}} if phase == "D" else {}),
        "derived": [],
    }


def digest_of(path: Path) -> str | None:
    """SHA-256 of a file, or None when it cannot be read."""
    h = hashlib.sha256()
    try:
        with path.open("rb") as f:
            for block in iter(lambda: f.read(1 << 20), b""):
                h.update(block)
    except OSError:
        return None
    return h.hexdigest()


def resolve(root: Path, base: Path, rel, problems: list, what: str) -> Path | None:
    """`rel` under `base`, refused when it is absolute, climbs with "..", or leaves `root` through a link."""
    if not isinstance(rel, str) or not rel.strip():
        problems.append(f"{what}: path missing")
        return None
    p = Path(rel)
    if p.is_absolute() or ".." in p.parts or re.match(r"^[A-Za-z]:", rel):
        problems.append(f"{what}: path must be relative to the evidence root, without '..': {rel}")
        return None
    try:
        real = (base / p).resolve()
    except (OSError, RuntimeError):
        problems.append(f"{what}: path cannot be resolved (a link loop?): {rel}")
        return None
    if real != root and root not in real.parents:
        problems.append(f"{what}: path leaves the evidence root through a link: {rel}")
        return None
    return base / p


def file_state(path: Path | None, digest, what: str, invalid: list, incomplete: list) -> bool:
    """True when the file exists with the recorded digest."""
    if not isinstance(digest, str) or not HEX.match(digest):
        invalid.append(f"{what}: sha256 must be 64 lowercase hex digits")
        return False
    if path is None:
        return False
    if not path.is_file():
        incomplete.append(f"{what}: missing, so it cannot be verified: {path.name}")
        return False
    actual = digest_of(path)
    if actual is None:
        incomplete.append(f"{what}: unreadable (check its permissions): {path.name}")
    elif actual != digest:
        incomplete.append(f"{what}: stale, the file no longer has the recorded digest: {path.name}")
    return actual == digest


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


def text(value) -> bool:
    return isinstance(value, str) and bool(value.strip())


def check_oracle(item: dict, what: str, root: Path, deep: bool, invalid: list, incomplete: list, notes: list) -> None:
    if not text(item.get("runtime_version")):
        invalid.append(f"{what}: runtime_version missing: an oracle without its runtime's version has no provenance")
    sums = resolve(root, root, item.get("checksums"), invalid, what)
    if not file_state(sums, item.get("sha256"), what, invalid, incomplete):
        return
    try:
        lines = [ln for ln in sums.read_text(encoding="utf-8").splitlines() if ln.strip()]
    except (OSError, UnicodeError):
        incomplete.append(f"{what}: the checksum file is not readable text")
        return
    if not lines:
        invalid.append(f"{what}: the checksum file lists no capture: an oracle needs at least one view")
        return
    hashed = 0
    for n, line in enumerate(lines, 1):
        parts = line.split(None, 1)
        name = parts[1].lstrip("*").strip() if len(parts) == 2 else ""
        if not HEX.match(parts[0]) or not name:
            invalid.append(f"{what}: line {n} of the checksum file is not '<sha256>  <name>'")
            continue
        target = resolve(root, sums.parent, name, invalid, f"{what} capture")
        if target is None or not deep:
            continue
        if not target.is_file():
            incomplete.append(f"{what}: capture missing: {name}")
        elif digest_of(target) != parts[0]:
            incomplete.append(f"{what}: capture changed or unreadable since the oracle was frozen: {name}")
        else:
            hashed += 1
    notes.append(f"{what}: {len(lines)} captures listed, " + (f"{hashed} verified by digest" if deep else "none hashed (--shallow)"))


def check_verification(data: dict, phase, root: Path, invalid: list, incomplete: list, notes: list) -> None:
    wanted = dict(EXIT_CHECKS.get(phase, {}))
    counts = dict.fromkeys(RESULTS, 0)
    for i, item in enumerate(data["verification"]):
        what = f"verification {i + 1}"
        if not isinstance(item, dict) or item.get("result") not in RESULTS or not text(item.get("check")):
            invalid.append(f"{what}: needs check, and result one of {', '.join(RESULTS)}")
            continue
        ident = item.get("id")
        if ident is not None and not isinstance(ident, str):
            invalid.append(f"{what}: id must be text")
            continue
        what += f" ({ident or item['check']})"
        result = item["result"]
        counts[result] += 1
        exit_check = ident in wanted
        if exit_check:
            del wanted[ident]
        ev = item.get("evidence")
        file_named = isinstance(ev, dict) and "file" in ev
        if file_named:                           # a file that is named is verified, whatever the result
            file_state(resolve(root, root, ev.get("file"), invalid, what), ev.get("sha256"), what + " evidence", invalid, incomplete)
        elif ev is not None and not (isinstance(ev, dict) and text(ev.get("note"))):
            invalid.append(f'{what}: evidence is {{"file": path, "sha256": digest}} or {{"note": text}}')
            continue
        if result == "FAIL":
            incomplete.append(f"{what}: failed")
        elif result == "NOT APPLICABLE":
            if not text(item.get("reason")):
                invalid.append(f"{what}: NOT APPLICABLE needs a reason")
        elif result == "NOT CHECKED":
            if exit_check:
                incomplete.append(f"{what}: an exit check of phase {phase} is NOT CHECKED: the phase is not complete")
        elif exit_check and not file_named:
            incomplete.append(f"{what}: an exit check passes only with file evidence (a report, a log, a written note), not a remark")
        elif ev is None:
            invalid.append(f"{what}: a PASS needs its evidence")
    for ident, description in wanted.items():
        incomplete.append(f"exit check of phase {phase} not recorded: {ident} ({description})")
    notes.append("verification: " + (", ".join(f"{n} {r}" for r, n in counts.items() if n) or "nothing recorded"))


def check_acceptance(data: dict, phase, recorded: set, invalid: list, incomplete: list, notes: list) -> None:
    acc = data.get("owner_acceptance")
    if not isinstance(acc, dict) or not isinstance(acc.get("required"), bool) or not isinstance(acc.get("covers", []), list):
        invalid.append("owner_acceptance: needs required (true or false), by, date, statement and covers")
        return
    given = [acc.get(k) for k in ("by", "date", "statement")]
    if all(text(v) for v in given):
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
    elif not text(acc.get("reason")):
        invalid.append('owner_acceptance: "required": false needs a reason')
    else:
        notes.append(f"acceptance: recorded as not required ({acc['reason']})")


def check(manifest: Path, root: Path, deep: bool, seen: tuple = ()) -> tuple[list, list, list, dict | None]:
    """Returns (invalid, incomplete, notes, data). `root` is already resolved."""
    invalid: list = []
    incomplete: list = []
    notes: list = []
    try:
        data = json.loads(manifest.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return [f"cannot read {manifest.name} as JSON: {type(e).__name__}"], [], [], None
    if not isinstance(data, dict) or data.get("kind") != "runtime-milestone" or data.get("schema_version") != 1:
        return ['not a milestone manifest: kind must be "runtime-milestone" and schema_version 1'], [], [], None
    left = sorted({s for s in strings(data) if PLACEHOLDER.match(s)})
    if left:
        invalid.append(f"{len(left)} placeholder(s) left in, for example {left[0]}")
    phase = data.get("phase")
    if phase not in tuple(PHASES):
        invalid.append("phase must be A, B, C or D")
        phase = None
    if not text(data.get("title")):
        invalid.append("title: missing")
    if not isinstance(data.get("date"), str) or not (DATE.match(data["date"]) or PLACEHOLDER.match(data["date"])):
        invalid.append("date must be YYYY-MM-DD")
    for key in ("identities", "oracles", "verification", "limitations", "depends_on"):
        if not isinstance(data.get(key), list):
            invalid.append(f"{key}: must be a list (empty if there is nothing to record)")
            data[key] = []
    for key in ("versions", "skips"):
        if not isinstance(data.get(key, {}), dict):
            invalid.append(f"{key}: must be an object")
            data[key] = {}
    if not isinstance(data.get("derived", []), list):
        invalid.append("derived: must be a list")
        data["derived"] = []

    recorded: set = set()
    roles: dict = {}
    for i, item in enumerate(data["identities"]):
        if not isinstance(item, dict) or not text(item.get("role")):
            invalid.append(f"identity {i + 1}: needs role, path and sha256")
            continue
        what = f"identity {i + 1} ({item['role']})"
        file_state(resolve(root, root, item.get("path"), invalid, what), item.get("sha256"), what, invalid, incomplete)
        if isinstance(item.get("sha256"), str):
            recorded.add(item["sha256"])
            roles[item["role"]] = item["sha256"]
    if "asset" not in roles:
        invalid.append('identities: one identity must have the role "asset": the exported GLB this phase is about')

    runtimes = set()
    for i, item in enumerate(data["oracles"]):
        what = f"oracle {i + 1}"
        if not isinstance(item, dict) or item.get("runtime") not in RUNTIMES:
            invalid.append(f"{what}: runtime must be one of {', '.join(RUNTIMES)}")
            continue
        runtimes.add(item["runtime"])
        if isinstance(item.get("sha256"), str):
            recorded.add(item["sha256"])
        check_oracle(item, f"{what} ({item['runtime']})", root, deep, invalid, incomplete, notes)
    if phase == "D" and "target-webview" not in runtimes:
        invalid.append("phase D needs a target-webview oracle: a browser capture is not evidence for the plug-in, and a real-host capture is kept "
                       "beside the repeatable target-webview one, not instead of it")
    if phase in ("A", "B", "C") and not runtimes:
        invalid.append(f"phase {phase} needs a frozen oracle")

    check_verification(data, phase, root, invalid, incomplete, notes)
    check_acceptance(data, phase, recorded, invalid, incomplete, notes)

    derived = {d.get("role") for d in data.get("derived", []) if isinstance(d, dict) and text(d.get("role")) and text(d.get("reason"))}
    if len(derived) != len(data.get("derived", [])):
        invalid.append("derived: each entry needs a role and a reason")
    reached: set = set()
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
        path = resolve(root, root, dep.get("manifest"), invalid, what)
        if not file_state(path, dep.get("sha256"), what, invalid, incomplete):
            broken = True
            continue
        if path.resolve() in seen:
            invalid.append(f"{what}: manifests depend on each other in a circle")
            continue
        d_invalid, d_incomplete, _, d_data = check(path, root, deep, seen + (manifest.resolve(),))
        if d_data is None or d_data.get("phase") != dep["phase"]:
            invalid.append(f"{what}: that file is not a phase {dep['phase']} manifest")
            continue
        if d_invalid or d_incomplete:
            broken = True
            incomplete.append(f"{what}: no longer consistent: " + "; ".join((d_invalid + d_incomplete)[:3]))
        else:
            reached |= {dep["phase"]} | d_data["_reached"]
        for role, digest in d_data["_roles"].items():
            if role in roles and roles[role] != digest and role not in derived:
                invalid.append(f"{what}: this phase's {role} is not the one that phase accepted. Record it under "
                               f'"derived" with how it was accepted, or depend on the phase that accepted this {role}')
    skips = data.get("skips", {})
    for p in {"A": "", "B": "A", "C": "AB", "D": "ABC"}.get(phase or "A", ""):
        if p in reached or broken:
            continue
        if p == "C" and text(skips.get("C")):
            notes.append(f"phase C skipped: {skips['C']}")
        elif p == "C":
            invalid.append('phase D without a phase C manifest must say why: "skips": {"C": "reason"}')
        else:
            invalid.append(f"phase {phase} must depend on a consistent phase {p} manifest (depends_on)")
    data["_reached"] = reached
    data["_roles"] = roles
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
    if not deep:
        print(f"verdict: incomplete (phase {phase}): the record is well formed, but --shallow hashed no capture. "
              "Run without --shallow before closing or relying on this phase")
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
        return digest_of(path)

    def status(path: Path, root: Path, deep: bool = True) -> int:
        invalid, incomplete, _, _ = check(path, root, deep)
        return 2 if invalid else 1 if incomplete else 0

    def said(path: Path, root: Path, word: str) -> bool:
        invalid, incomplete, _, _ = check(path, root, True)
        return any(word in line for line in invalid + incomplete)

    with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as elsewhere:
        root = Path(tmp).resolve()
        asset = write(root / "asset/gear.glb", "glb bytes")
        view = write(root / "oracle/front.png", "png bytes")
        sums = write(root / "oracle/SHA256SUMS", f"{view}  front.png\n")
        rep = write(root / "reports/report.json", "{}")
        file_ev = {"file": "reports/report.json", "sha256": rep}

        def exit_checks(phase: str, **override) -> list:
            return [dict({"id": i, "check": t, "result": "PASS", "evidence": file_ev}, **override) for i, t in EXIT_CHECKS[phase].items()]

        def manifest(phase: str, runtime: str = "browser-harness", **changes) -> dict:
            m = {"kind": "runtime-milestone", "schema_version": 1, "phase": phase, "title": "fixture", "date": "2026-01-02",
                 "identities": [{"role": "asset", "path": "asset/gear.glb", "sha256": asset}],
                 "oracles": [{"runtime": runtime, "runtime_version": "fixture 1", "checksums": "oracle/SHA256SUMS", "sha256": sums}],
                 "versions": {"tool": "1"},
                 "verification": exit_checks(phase) + [{"check": "second host", "result": "NOT CHECKED"}],
                 "limitations": ["one host only"],
                 "owner_acceptance": {"required": True, "by": "owner", "date": "2026-01-02", "statement": "accepted", "covers": [asset]},
                 "depends_on": []}
            m.update(changes)
            return m

        a = root / "a.json"
        a_digest = write(a, manifest("A"))
        expect("complete phase A", status(a, root), 0)
        dep_a = {"phase": "A", "manifest": "a.json", "sha256": a_digest}
        b = root / "b.json"
        dep_b = {"phase": "B", "manifest": "b.json", "sha256": write(b, manifest("B", depends_on=[dep_a]))}
        expect("phase B on A", status(b, root), 0)
        c = root / "c.json"
        dep_c = {"phase": "C", "manifest": "c.json", "sha256": write(c, manifest("C", depends_on=[dep_b]))}
        expect("phase C on B", status(c, root), 0)
        d = root / "d.json"
        write(d, manifest("D", "target-webview", depends_on=[dep_c]))
        expect("phase D reaches A and B through C", status(d, root), 0)
        x = root / "x.json"
        both = [{"runtime": r, "runtime_version": "fixture 1", "checksums": "oracle/SHA256SUMS", "sha256": sums} for r in ("target-webview", "real-host")]
        write(x, manifest("D", depends_on=[dep_c], oracles=both))
        expect("phase D with a real-host oracle beside the target-WebView one", status(x, root), 0)
        write(x, manifest("D", "real-host", depends_on=[dep_c]))
        expect("phase D with a real-host oracle alone", status(x, root), 2)
        write(x, manifest("A", "in-a-host-somewhere"))
        expect("an oracle runtime that is not a level", status(x, root), 2)

        # Review findings, each reproduced.
        write(x, manifest("A", verification=exit_checks("A", result="NOT CHECKED")))
        expect("every exit check NOT CHECKED", status(x, root), 1)
        write(x, manifest("A", verification=exit_checks("A")[1:]))
        expect("an exit check not recorded at all", status(x, root), 1)
        write(x, manifest("A", verification=exit_checks("A", evidence={"file": "reports/absent.json", "sha256": rep})))
        expect("PASS naming a report that does not exist", status(x, root), 1)
        write(x, manifest("A", verification=exit_checks("A", evidence={"file": "reports/report.json", "sha256": "0" * 64})))
        expect("PASS naming a report that changed", status(x, root), 1)
        write(x, manifest("A", verification=exit_checks("A", evidence={"note": "ran it, looked fine"})))
        expect("an exit check passed on a remark", status(x, root), 1)
        write(x, manifest("A", verification=exit_checks("A") + [{"check": "extra", "result": "PASS", "evidence": {"note": "by eye"}}]))
        expect("an optional check may pass on a note", status(x, root), 0)
        write(x, manifest("A", verification=exit_checks("A") + [{"check": "extra", "result": "PASS", "evidence": "report.json"}]))
        expect("evidence as a bare string", status(x, root), 2)
        write(x, manifest("A", verification=exit_checks("A") + [{"check": "extra", "result": "PASS"}]))
        expect("an optional PASS with no evidence", status(x, root), 2)
        write(x, manifest("A", verification=exit_checks("A", result="NOT APPLICABLE")))
        expect("NOT APPLICABLE without a reason", status(x, root), 2)
        write(x, manifest("A", verification=exit_checks("A", result="NOT APPLICABLE", reason="no display on this product")))
        expect("NOT APPLICABLE with a reason", status(x, root), 0)
        empty = write(root / "oracle/EMPTY", "")
        write(x, manifest("A", oracles=[{"runtime": "browser-harness", "runtime_version": "1", "checksums": "oracle/EMPTY", "sha256": empty}]))
        expect("empty checksum file, shallow", status(x, root, False), 2)
        bad = write(root / "oracle/BAD", "not a checksum line\n")
        write(x, manifest("A", oracles=[{"runtime": "browser-harness", "runtime_version": "1", "checksums": "oracle/BAD", "sha256": bad}]))
        expect("malformed checksum file, shallow", status(x, root, False), 2)
        outside = Path(elsewhere).resolve() / "gear.glb"
        out_digest = write(outside, "outside bytes")
        try:
            os.symlink(outside, root / "asset/link.glb")
            os.symlink(Path(elsewhere).resolve(), root / "linked")
            links = True
        except (OSError, NotImplementedError):
            links = False
            print("note: this platform refused to make a symbolic link: the link cases did not run")
        if links:
            write(x, manifest("A", identities=[{"role": "asset", "path": "asset/link.glb", "sha256": out_digest}]))
            expect("a link to a file outside the root", status(x, root), 2)
            write(x, manifest("A", identities=[{"role": "asset", "path": "linked/gear.glb", "sha256": out_digest}]))
            expect("a linked folder outside the root", status(x, root), 2)
            expect("says leaves the root", said(x, root, "leaves the evidence root"), True)
            linked_sums = write(root / "oracle/LINKED", f"{out_digest}  ../linked/gear.glb\n{out_digest}  out.png\n")
            os.symlink(outside, root / "oracle/out.png")
            write(x, manifest("A", oracles=[{"runtime": "browser-harness", "runtime_version": "1", "checksums": "oracle/LINKED", "sha256": linked_sums}]))
            expect("captures outside the root", status(x, root), 2)
        (root / "reports/folder.json").mkdir()
        write(x, manifest("A", verification=exit_checks("A", evidence={"file": "reports/folder.json", "sha256": rep})))
        expect("evidence that is a folder", status(x, root), 1)
        with contextlib.redirect_stdout(io.StringIO()):
            shallow = report(a, root, False)
        expect("a shallow run never closes a phase", shallow, 1)

        # Phase paths and inherited evidence.
        write(x, manifest("D", "target-webview", depends_on=[dep_b]))
        expect("phase D without C and without a reason", status(x, root), 2)
        write(x, manifest("D", "target-webview", depends_on=[dep_b], skips={"C": "phase A budgets met"}))
        expect("phase D without C, with the reason", status(x, root), 0)
        write(x, manifest("D", "target-webview", depends_on=[dep_a], skips={"C": "phase A budgets met"}))
        expect("phase D cannot skip B", status(x, root), 2)
        other = write(root / "asset/other.glb", "another asset")
        swapped = dict(identities=[{"role": "asset", "path": "asset/other.glb", "sha256": other}],
                       owner_acceptance={"required": True, "by": "owner", "date": "2026-01-02", "statement": "accepted", "covers": [other]})
        write(x, manifest("C", depends_on=[dep_b], **swapped))
        expect("a different asset inheriting an acceptance", status(x, root), 2)
        write(x, manifest("C", depends_on=[dep_b], derived=[{"role": "asset", "reason": "textures halved, class B passed"}], **swapped))
        expect("a derived asset with its reason", status(x, root), 0)
        write(x, manifest("C", depends_on=[dep_b], derived=[{"role": "asset"}], **swapped))
        expect("derived without a reason", status(x, root), 2)
        write(x, manifest("A", identities=[{"role": "page-bundle", "path": "asset/gear.glb", "sha256": asset}]))
        expect("no identity with the role asset", status(x, root), 2)

        # Acceptance.
        none = {"required": True, "by": None, "date": None, "statement": None, "covers": []}
        write(x, manifest("A", owner_acceptance=none))
        expect("acceptance required and absent", status(x, root), 1)
        expect("says not accepted", said(x, root, "not accepted"), True)
        write(x, manifest("A", owner_acceptance=dict(none, required=False, reason="none needed")))
        expect("phase A cannot waive acceptance", status(x, root), 2)
        write(x, manifest("D", "target-webview", depends_on=[dep_c], owner_acceptance=dict(none, required=False, reason="none needed")))
        expect("phase D cannot waive acceptance", status(x, root), 2)
        write(x, manifest("B", depends_on=[dep_a], owner_acceptance=dict(none, required=False)))
        expect("phase B waiver without a reason", status(x, root), 2)
        write(x, manifest("B", depends_on=[dep_a], owner_acceptance=dict(none, required=False, reason="no visible change")))
        expect("phase B waiver with a reason", status(x, root), 0)
        write(x, manifest("A", owner_acceptance=dict(none, by="owner")))
        expect("half an acceptance", status(x, root), 2)
        write(x, manifest("A", owner_acceptance={"required": True, "by": "o", "date": "d", "statement": "s", "covers": ["0" * 64]}))
        expect("acceptance of an unrecorded digest", status(x, root), 2)
        write(x, manifest("A", owner_acceptance={"required": True, "by": "o", "date": "d", "statement": "s", "covers": [{"x": 1}]}))
        expect("an object in covers", status(x, root), 2)

        # Form.
        write(x, manifest("A", title="<what this milestone is>"))
        expect("placeholder left in", status(x, root), 2)
        write(x, manifest("A", limitations=["p99.9 < 8 codes, patch > 16 px"]))
        expect("angle brackets inside text are not placeholders", status(x, root), 0)
        write(x, manifest("A", identities=[{"role": "asset", "path": "../gear.glb", "sha256": asset}]))
        expect("path climbing out of the root", status(x, root), 2)
        write(x, manifest("A", identities=[{"role": "asset", "path": str(root / "asset/gear.glb"), "sha256": asset}]))
        expect("absolute path", status(x, root), 2)
        write(x, manifest("A", identities=[{"role": "asset", "path": "asset/absent.glb", "sha256": asset}]))
        expect("missing file is not verified", status(x, root), 1)
        write(x, manifest("A", identities=[{"role": "asset", "path": "asset/gear.glb", "sha256": ["x"]}]))
        expect("a list where a digest belongs", status(x, root), 2)
        write(x, manifest("A", verification=exit_checks("A") + [{"check": "normals", "result": "FAIL", "evidence": file_ev}]))
        expect("failed check", status(x, root), 1)
        write(x, manifest("A", verification="none"))
        expect("verification of the wrong type", status(x, root), 2)
        write(x, manifest("A", oracles=[]))
        expect("no oracle", status(x, root), 2)
        write(x, manifest("D", depends_on=[dep_c]))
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
        expect("unreadable JSON", status(x, root), 2)
        for phase in PHASES:
            write(x, skeleton(phase))
            expect(f"an unfilled phase {phase} skeleton is invalid", status(x, root), 2)
            expect(f"a phase {phase} skeleton records no acceptance", skeleton(phase)["owner_acceptance"]["by"], None)
        pa = root / "evidence/phase-a/milestone.json"
        pb = root / "evidence/phase-b/milestone.json"
        pa_digest = write(pa, manifest("A"))
        write(pb, manifest("B", depends_on=[{"phase": "A", "manifest": "evidence/phase-a/milestone.json", "sha256": pa_digest}]))
        expect("a folder per phase, one shared root", status(pb, root), 0)
        expect("a folder per phase, default root: files not found", status(pb, pb.parent.resolve()), 1)

        # Evidence that changes after the record was written.
        write(root / "oracle/front.png", "other bytes")
        expect("capture changed, shallow check does not see it", status(a, root, False), 0)
        expect("capture changed, full check", status(a, root), 1)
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
    new = sub.add_parser("new", help="print an empty manifest with the phase's exit checks, or write it to --out (never overwrites)")
    new.add_argument("--phase", required=True, choices=tuple(PHASES))
    new.add_argument("--out", type=Path)
    chk = sub.add_parser("check", help="exit 0 consistent, 1 incomplete, 2 invalid; changes nothing")
    chk.add_argument("manifest", type=Path)
    chk.add_argument("--root", type=Path, help="evidence root that every path is relative to and must stay inside "
                     "(default: the manifest's folder)")
    chk.add_argument("--shallow", action="store_true", help="quick look: read the checksum lists without hashing the captures. "
                     "Never exits 0: a phase is closed only by a full check")
    args = ap.parse_args()
    if args.self_test:
        return self_test()
    if args.command == "new":
        out = json.dumps(skeleton(args.phase), indent=2) + "\n"
        if args.out is None:
            sys.stdout.write(out)
            return 0
        try:
            with args.out.open("x", encoding="utf-8") as f:
                f.write(out)
        except FileExistsError:
            print(f"error: {args.out} exists: not overwritten", file=sys.stderr)
            return 2
        except OSError as e:
            print(f"error: cannot write {args.out}: {type(e).__name__}", file=sys.stderr)
            return 2
        print(f"written: {args.out} (fill in every <placeholder>; owner_acceptance stays null until the owner accepts)")
        return 0
    if args.command == "check":
        if not args.manifest.is_file():
            print(f"error: no such manifest: {args.manifest}", file=sys.stderr)
            return 2
        try:
            root = (args.root or args.manifest.parent).resolve()
        except (OSError, RuntimeError):
            print("error: the evidence root cannot be resolved", file=sys.stderr)
            return 2
        return report(args.manifest, root, not args.shallow)
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
