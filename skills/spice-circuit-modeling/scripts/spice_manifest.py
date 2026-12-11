#!/usr/bin/env python3
"""Hash-pin a SPICE oracle and refuse to simulate on any provenance mismatch.

  spice_manifest.py make --out manifest.json --file DECK.cir --card LIB=CARD [--used-cards LIB] ...
                    [--simulator-version V | --simulator-command EXE [--simulator-arg ARG ...] [--version-arg ARG ...]]
                    [--version-regex RE] [--require-feature TEXT] [--require-text PATH=REGEX]
                    [--external-root DIR] [--external-root-env VAR]
  spice_manifest.py check manifest.json [--root DIR]                       passive: starts no process
  spice_manifest.py check manifest.json [--root DIR] --probe --simulator EXE [--simulator-arg ARG ...]
                    [--version-arg ARG ...] [--version-regex RE] [--probe-timeout S]
  spice_manifest.py hash FILE [--card NAME ...]
  spice_manifest.py --self-test

Passive check and simulator probe. `check` verifies the manifest's schema, file hashes and sizes, used cards
and required deck text, and starts no process: a manifest supplied for verification never chooses a command.
A simulator pin (expected version, required features) is reported as RECORDED, NOT VERIFIED. `--probe` verifies it
by running the command YOU give (`--simulator EXE`, `--simulator-arg`, `--version-arg`, default `--version`) with a
timeout (`--probe-timeout`, default 30 s), only after the passive check has passed; the manifest describes what
the output must show and supplies or overrides no part of the command. A passive pass is provenance, not runtime
qualification: only a probe that passed says which simulator the next run will use, and only for that command.
`make --simulator-command` runs the command you give once, to detect the version to record; the command itself is
not recorded. Manifest version 3 has no command; a version 2 manifest (an earlier revision recorded the simulator
command in it) is still checked passively, and its recorded command is never run.

Per-file hash policy (manifest field "hash_policy"):
  strict_file (default)  the whole-file SHA-256 and size are hard requirements; any edit anywhere in the
                         file fails. Used-card hashes are checked as well and name the card that changed.
  used_cards             the used-card hashes are the hard requirement; the whole-file hash and size are
                         recorded for provenance and reported as ADVISORY when they differ while every
                         pinned card's canonical text still matches (the changed bytes may be elsewhere in
                         the file or, for example, a comment inside a used card). Needs at least one card.

`check` first requires manifest_version 2 or 3 and the exact card_hash_rule text below, and refuses any other
manifest before looking at files.

Card-text rule: for `.model NAME`, the .model line plus its '+' continuation lines; for `.subckt NAME`,
every line from .subckt to its matching .ends. Each line is stripped of surrounding whitespace (CR
included); blank and full-line `*` comment lines are dropped; lines are joined with '\n' without a
trailing newline; the result is hashed as UTF-8 bytes.

Paths: relative paths are stored relative to the manifest's directory. Paths beginning with `$EXT/`
resolve against the manifest's `external_root`, the environment variable named by `external_root_env`,
or `--root` (in increasing priority). `--card PATH=NAME` splits at the LAST '=' and `--require-text
PATH=REGEX` at the FIRST '=', so Windows drive letters and '=' inside a regex are safe; PATH itself must
not contain '='. Standard library only. Run `check` before every simulation batch.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

POLICIES = ("strict_file", "used_cards")
SHA256_HEX = re.compile(r"[0-9a-fA-F]{64}")
DEFAULT_VERSION_REGEX = r"ngspice-\d+(?:\.\d+)?"
CARD_RULE = (
    ".model: the .model line plus '+' continuation lines; .subckt: .subckt through matching .ends; "
    "each line stripped, blank and full-line '*' comments dropped, joined with '\\n', no trailing newline, UTF-8"
)
MIN_PREFIX = 12
SUPPORTED_VERSIONS = {2, 3}       # 3: the simulator pin describes, never commands; 2 (legacy) may record a command
WRITTEN_VERSION = 3
COMMAND_FIELDS = ("command", "version_args", "timeout")      # legacy (version 2) simulator fields: never used
PROBE_OUTPUT = 1 << 16            # characters of probe output searched for the version and features


class ManifestError(RuntimeError):
    pass


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def _clean(lines: list[str]) -> list[str]:
    return [s for s in (line.strip() for line in lines) if s and not s.startswith("*")]


def card_text(path: Path, name: str) -> str | None:
    """Return the canonical text of `.model name` or `.subckt name`, or None if absent."""
    lines = path.read_text(encoding="utf-8", errors="replace").replace("\r", "").split("\n")
    head = re.compile(r"\s*\.(model|subckt)\s+" + re.escape(name) + r"(\s|$)", re.I)
    for i, line in enumerate(lines):
        m = head.match(line)
        if not m:
            continue
        if m.group(1).lower() == "model":
            block = [line]
            for cont in lines[i + 1 :]:
                if cont.strip().startswith("*") or not cont.strip():
                    continue
                if not cont.lstrip().startswith("+"):
                    break
                block.append(cont)
            return "\n".join(_clean(block))
        depth, block = 0, []
        for inner in lines[i:]:
            low = inner.strip().lower()
            if low.startswith(".subckt"):
                depth += 1
            block.append(inner)
            if low.startswith(".ends"):
                depth -= 1
                if depth == 0:
                    return "\n".join(_clean(block))
        raise ManifestError(f"{path}: .subckt {name} has no matching .ends")
    return None


def split_last(text: str, what: str) -> tuple[str, str]:
    path, sep, value = text.rpartition("=")
    if not sep or not path or not value:
        raise ManifestError(f"{what} must be PATH=VALUE, got {text!r}")
    return path, value


def split_first(text: str, what: str) -> tuple[str, str]:
    path, sep, value = text.partition("=")
    if not sep or not path or not value:
        raise ManifestError(f"{what} must be PATH=VALUE, got {text!r}")
    return path, value


def resolve(path_text: str, manifest_dir: Path, ext_root: Path | None) -> Path:
    if path_text.startswith("$EXT/"):
        if ext_root is None:
            raise ManifestError(f"{path_text}: no external root configured (--root, external_root or external_root_env)")
        return ext_root / path_text[len("$EXT/") :]
    p = Path(os.path.expanduser(path_text))
    return p if p.is_absolute() else manifest_dir / p


def stored_path(path_text: str, manifest_dir: Path) -> str:
    """Path as recorded in a manifest: $EXT/... unchanged, otherwise relative to the manifest if possible."""
    if path_text.startswith("$EXT/"):
        return path_text
    p = Path(os.path.expanduser(path_text)).resolve()
    try:
        return Path(os.path.relpath(p, manifest_dir.resolve())).as_posix()
    except ValueError:        # different drive on Windows
        return p.as_posix()


def external_root(manifest: dict, override: str | None) -> Path | None:
    if override:
        return Path(os.path.expanduser(override))
    env = manifest.get("external_root_env")
    if env and os.environ.get(env):
        return Path(os.path.expanduser(os.environ[env]))
    root = manifest.get("external_root")
    return Path(os.path.expanduser(root)) if root else None


def run_version(command: list[str], timeout: float) -> tuple[int | None, str, str | None]:
    """(exit status, output, why it did not complete): runs a command the caller chose, never one from a manifest."""
    try:
        run = subprocess.run(command, capture_output=True, text=True, errors="replace", timeout=timeout,
                             stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return None, "", f"timed out after {timeout:g} s"
    except OSError as exc:
        return None, "", f"could not start: {type(exc).__name__}: {exc}"
    return run.returncode, (run.stdout + run.stderr)[:PROBE_OUTPUT], None


def detect_version(command: list[str], regex: str, timeout: float = 30) -> tuple[str | None, str]:
    status, text, why = run_version(command, timeout)
    m = re.search(regex, text) if why is None else None
    return (m.group(0) if m else None), (why or text.strip())


def pin_problems(manifest: dict) -> list[dict]:
    """The simulator pin's own shape. A version 3 manifest that names a command is refused: none ever does."""
    sim = manifest.get("simulator")
    if sim is None:
        return []
    out = []

    def bad(name: str, expected: str, actual) -> None:
        out.append(dict(kind="configuration", name=f"simulator.{name}", path="manifest", expected=expected,
                        actual=json.dumps(actual)[:200]))
    if not isinstance(sim, dict):
        bad("pin", "an object", sim)
        return out
    def line(v) -> bool:                                  # printed in reports, so one short printable line
        return isinstance(v, str) and 0 < len(v) <= 200 and v.isprintable()
    if not line(sim.get("expected")):
        bad("expected", "the expected version: one printable line of at most 200 characters", sim.get("expected"))
    if not line(sim.get("version_regex", DEFAULT_VERSION_REGEX)):
        bad("version_regex", "a regular expression: one printable line of at most 200 characters",
            sim.get("version_regex"))
    if not isinstance(sim.get("require", []), list) or not all(line(f) for f in sim.get("require", [])):
        bad("require", "a list of features, each one printable line of at most 200 characters", sim.get("require"))
    named = [f for f in COMMAND_FIELDS if f in sim]
    if named and manifest.get("manifest_version") != 2:
        bad(named[0], "absent: a manifest describes the simulator, it never supplies the command", sim[named[0]])
    return out


def probe(sim: dict, command: list[str], version_regex: str | None, timeout: float) -> tuple[list[dict], str]:
    """Run the caller's command and compare its output with the manifest's pin: (mismatches, a one-line account)."""
    shown = " ".join(command)
    status, text, why = run_version(command, timeout)
    if why is not None:
        return [dict(kind="simulator", name="probe", path=shown, expected="the probe completes", actual=why)], \
            f"SIMULATOR PROBE FAILED: `{shown}` {why}"
    fails = []
    if status != 0:
        fails.append(dict(kind="simulator", name="probe exit status", path=shown, expected="0", actual=str(status)))
    regex = version_regex or sim.get("version_regex", DEFAULT_VERSION_REGEX)
    try:
        m = re.search(regex, text)
    except re.error as exc:
        m = None
        fails.append(dict(kind="configuration", name="version_regex", path=shown, expected="a valid regex", actual=str(exc)))
    version = m.group(0) if m else None
    if version != sim["expected"]:
        fails.append(dict(kind="simulator", name="version", path=shown, expected=sim["expected"],
                          actual=version or text.strip()[:200] or "no output"))
    for feature in sim.get("require", []):
        if feature not in text:
            fails.append(dict(kind="simulator", name=f"feature {feature}", path=shown, expected=f"'{feature}' reported",
                              actual="not reported"))
    features = ", ".join(sim.get("require", [])) or "none required"
    return fails, (f"SIMULATOR VERIFIED: `{shown}` reports {version} (features: {features})" if not fails else
                   f"SIMULATOR PROBE FAILED: `{shown}` does not match the pin ({len(fails)} mismatches)")


def pin_note(manifest: dict) -> str | None:
    """How check reports a pin it did not verify; a legacy recorded command is named and never run."""
    sim = manifest.get("simulator")
    if not isinstance(sim, dict):
        return None
    note = (f"SIMULATOR: pin RECORDED, NOT VERIFIED (expected {sim.get('expected')}, features: "
            f"{', '.join(sim.get('require', [])) or 'none required'}). Passive checks start no process; verify it "
            "with `check --probe --simulator EXE` before a run that qualifies the oracle")
    if isinstance(sim.get("command"), list):
        note += (f". This version 2 manifest records the command {json.dumps(sim['command'])} with version "
                 f"arguments {json.dumps(sim.get('version_args', ['--version']))}: it is never run; pass the command "
                 "you trust to --probe instead")
    return note


def entry_problems(entry) -> list[tuple[str, str, object]]:
    """(field, expected, actual) for each malformed part of one files[] entry, found before any file is read. A
    strict_file entry needs its whole-file SHA-256 and size; a used_cards entry needs its cards, and its whole-file
    SHA-256 and size, advisory there, only have to be well-formed when present."""
    if not isinstance(entry, dict):
        return [("entry", "an object", entry)]
    out = []
    if not isinstance(entry.get("path"), str) or not entry["path"]:
        out.append(("path", "a file path", entry.get("path", "absent")))
    strict = entry.get("hash_policy", "strict_file") == "strict_file"
    if (strict or "sha256" in entry) and not (isinstance(entry.get("sha256"), str)
                                              and SHA256_HEX.fullmatch(entry["sha256"])):
        out.append(("sha256", "the whole-file SHA-256: 64 hexadecimal digits", entry.get("sha256", "absent")))
    if (strict or "size" in entry) and not (type(entry.get("size")) is int and entry["size"] >= 0):
        out.append(("size", "the file size in bytes: a whole number, 0 or more", entry.get("size", "absent")))
    cards = entry.get("cards", [])
    if not isinstance(cards, list) or not all(isinstance(c, dict) and isinstance(c.get("name"), str) and c["name"]
                                              and isinstance(c.get("sha256"), str) for c in cards):
        out.append(("cards", "a list of cards, each with a name and a sha256", cards))
    return out


def check(manifest: dict, manifest_dir: Path, root_override: str | None = None) -> tuple[list[dict], list[str]]:
    """Return (mismatches, advisories): the passive check. It reads files and starts no process; a simulator pin
    is checked for shape only (see probe). Mismatches block simulation; advisories are reported only."""
    fails: list[dict] = []
    advisories: list[str] = []

    def fail(kind: str, name: str, where: str, expected: str, actual: str) -> None:
        fails.append(dict(kind=kind, name=name, path=where, expected=expected, actual=actual))

    # Schema first: never interpret a manifest written for another version or card-hash rule.
    if manifest.get("manifest_version") not in SUPPORTED_VERSIONS:
        fail("configuration", "manifest_version", "manifest", f"one of {sorted(SUPPORTED_VERSIONS)}",
             str(manifest.get("manifest_version", "absent")))
    if manifest.get("card_hash_rule") != CARD_RULE:
        fail("configuration", "card_hash_rule", "manifest", CARD_RULE, str(manifest.get("card_hash_rule", "absent")))
    if fails:
        return fails, advisories

    fails += pin_problems(manifest)
    root = external_root(manifest, root_override)
    files = manifest.get("files", [])
    if not isinstance(files, list):
        fail("configuration", "files", "manifest", "a list of file entries", shown(files, 200))
        files = []
    for i, entry in enumerate(files):
        malformed = entry_problems(entry)
        if malformed:                                 # before reading the file: a pass needs every pin well-formed
            where = entry.get("path") if isinstance(entry, dict) else "manifest"
            for field, expected, actual in malformed:
                fail("configuration", f"files[{i}].{field}", shown(where, 300), expected, shown(actual, 200))
            continue
        name = entry.get("name", entry["path"])
        policy = entry.get("hash_policy", "strict_file")
        if policy not in POLICIES:
            fail("configuration", name, entry["path"], f"hash_policy in {POLICIES}", str(policy))
            continue
        if policy == "used_cards" and not entry.get("cards"):
            fail("configuration", name, entry["path"], "at least one card under used_cards", "no cards")
            continue
        try:
            path = resolve(entry["path"], manifest_dir, root)
        except ManifestError as exc:
            fail("configuration", name, entry["path"], "resolvable path", str(exc))
            continue
        if not path.is_file():
            fail("file", name, str(path), entry.get("sha256", "present"), "MISSING")
            continue
        digest, size = sha256_file(path), path.stat().st_size
        whole_file_changes = [(kind, entry[key], actual)
                              for key, actual, kind in (("sha256", digest, "file"), ("size", size, "file size"))
                              if key in entry and actual != (entry[key].lower() if key == "sha256" else entry[key])]
        if policy == "strict_file":
            for kind, expected, actual in whole_file_changes:
                fail(kind, name, str(path), str(expected), str(actual))
        fails_before_cards = len(fails)
        for card in entry.get("cards", []):
            try:
                text = card_text(path, card["name"])
            except ManifestError as exc:
                fail("card", card["name"], str(path), card["sha256"], str(exc))
                continue
            actual = sha256_bytes(text.encode()) if text is not None else "CARD NOT FOUND"
            want = card["sha256"].lower()
            if len(want) < MIN_PREFIX or not actual.startswith(want):
                fail("card", card["name"], str(path), want, actual)
        # The used_cards advisory is only true once every pinned card has been checked and matched.
        cards_ok = len(fails) == fails_before_cards
        if policy == "used_cards" and whole_file_changes and cards_ok:
            for kind, expected, actual in whole_file_changes:
                advisories.append(f"{name}: whole-file {kind} changed ({expected} -> {actual}) while all pinned "
                                  "used-card canonical texts still match; allowed by hash_policy used_cards")
    for rule in manifest.get("required_text", []):
        try:
            path = resolve(rule["path"], manifest_dir, root)
            ok = path.is_file() and re.search(rule["regex"], path.read_text(errors="replace"), re.M | re.I)
        except ManifestError:
            ok = False
        if not ok:
            fail("required text", rule.get("name", rule["regex"]), rule["path"], rule["regex"], "not found")
    return fails, advisories


def shown(value, limit: int = 1000) -> str:
    """Text that may come from a manifest, as one printable line: a manifest cannot forge a line of the report."""
    s = str(value)
    s = s if s.isprintable() else json.dumps(s)
    return s if len(s) <= limit else s[:limit] + "..."


def report(fails: list[dict], advisories: list[str], out=sys.stdout, lines: list[str] = (), probed: bool = False) -> None:
    for a in advisories:
        print(f"ADVISORY: {shown(a)}", file=out)
    for line in lines:
        print(shown(line), file=out)
    for f in fails:
        print(f"MISMATCH [{shown(f['kind'], 40)}] {shown(f['name'], 300)}\n  path:     {shown(f['path'], 300)}\n"
              f"  expected: {shown(f['expected'], 300)}\n  actual:   {shown(f['actual'], 300)}", file=out)
    what = "files, cards and required text verified" + ("; simulator probe passed" if probed else
                                                         "; no process started (passive)")
    print(f"MANIFEST OK ({what})" if not fails else f"MANIFEST FAILED ({len(fails)} mismatches): do not simulate",
          file=out)


def build(a: argparse.Namespace) -> dict:
    """Build a manifest from `make` arguments."""
    out_dir = a.out.parent
    ext = Path(os.path.expanduser(a.external_root)) if a.external_root else None
    if a.external_root_env and os.environ.get(a.external_root_env):
        ext = Path(os.path.expanduser(os.environ[a.external_root_env]))
    entries: dict[str, dict] = {}

    def entry(path_text: str) -> dict:
        key = stored_path(path_text, out_dir)
        if key not in entries:
            path = resolve(path_text, Path.cwd(), ext)
            if not path.is_file():
                raise ManifestError(f"{path}: not a file")
            entries[key] = dict(name=Path(path_text).name, path=key, hash_policy="strict_file",
                                sha256=sha256_file(path), size=path.stat().st_size, _abs=str(path))
        return entries[key]

    for f in a.file:
        entry(f)
    for spec in a.card:
        path_text, name = split_last(spec, "--card")
        e = entry(path_text)
        text = card_text(Path(e["_abs"]), name)
        if text is None:
            raise ManifestError(f"{e['_abs']}: card {name} not found")
        e.setdefault("cards", []).append(dict(name=name, sha256=sha256_bytes(text.encode())))
    for path_text in a.used_cards:
        e = entry(path_text)
        if not e.get("cards"):
            raise ManifestError(f"{path_text}: --used-cards needs at least one --card for that file")
        e["hash_policy"] = "used_cards"
    manifest: dict = dict(manifest_version=WRITTEN_VERSION, card_hash_rule=CARD_RULE, hash_policies={
        "strict_file": "whole-file SHA-256 and size are hard requirements (default)",
        "used_cards": "used-card hashes are hard requirements; whole-file hash and size are advisory"})
    if a.external_root:
        manifest["external_root"] = a.external_root
    if a.external_root_env:
        manifest["external_root_env"] = a.external_root_env
    if a.simulator_version or a.simulator_command:
        # The pin describes the simulator; the command you give here runs once to detect the version, unrecorded.
        sim = dict(version_regex=a.version_regex, require=a.require_feature)
        if a.simulator_version:
            sim["expected"] = a.simulator_version
        else:
            version, text = detect_version([a.simulator_command, *a.simulator_arg, *(a.version_arg or ["--version"])],
                                           a.version_regex)
            if not version:
                raise ManifestError(f"simulator version not detected with {a.version_regex!r}: {text[:200]}")
            sim["expected"] = version
        manifest["simulator"] = sim
    elif a.require_feature:
        raise ManifestError("--require-feature needs --simulator-version or --simulator-command")
    manifest["files"] = [{k: v for k, v in e.items() if k != "_abs"} for e in entries.values()]
    rules = []
    for spec in a.require_text:
        path_text, regex = split_first(spec, "--require-text")
        re.compile(regex)
        rules.append(dict(name=regex, path=stored_path(path_text, out_dir), regex=regex))
    if rules:
        manifest["required_text"] = rules
    return manifest


def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    mk = sub.add_parser("make", help="write a manifest")
    mk.add_argument("--out", required=True, type=Path)
    mk.add_argument("--file", action="append", default=[], help="pin a whole file (hash_policy strict_file)")
    mk.add_argument("--card", action="append", default=[], help="PATH=NAME: pin a used .model/.subckt card")
    mk.add_argument("--used-cards", action="append", default=[], help="PATH: switch that file to hash_policy used_cards")
    mk.add_argument("--external-root", help="root for $EXT/... paths, recorded in the manifest")
    mk.add_argument("--external-root-env", help="environment variable that overrides the external root")
    mk.add_argument("--simulator-command", help="simulator executable, run once to detect the version to pin (not recorded)")
    mk.add_argument("--simulator-arg", action="append", default=[], help="extra leading argument(s) for the command")
    mk.add_argument("--version-arg", action="append", default=[], help="argument(s) that print the version (default --version)")
    mk.add_argument("--simulator-version", help="expected version string (default: detected now)")
    mk.add_argument("--version-regex", default=DEFAULT_VERSION_REGEX)
    mk.add_argument("--require-feature", action="append", default=[], help="text the version output must contain, e.g. KLU")
    mk.add_argument("--require-text", action="append", default=[], help="PATH=REGEX that must match the file, e.g. an option")
    ck = sub.add_parser("check", help="verify a manifest")
    ck.add_argument("manifest", type=Path)
    ck.add_argument("--root", help="override the external model root")
    ck.add_argument("--probe", action="store_true", help="after a passing passive check, verify the simulator pin by "
                    "running the command given here")
    ck.add_argument("--simulator", help="with --probe: the simulator executable you trust (never taken from the manifest)")
    ck.add_argument("--simulator-arg", action="append", default=[], help="with --probe: leading argument(s) for it; "
                    "write --simulator-arg=-x for one that starts with '-'")
    ck.add_argument("--version-arg", action="append", default=[], help="with --probe: version argument(s) "
                    "(default --version)")
    ck.add_argument("--version-regex", help="with --probe: overrides the manifest's version_regex")
    ck.add_argument("--probe-timeout", type=float, default=30.0, help="with --probe: seconds (default 30)")
    hs = sub.add_parser("hash", help="print hashes")
    hs.add_argument("file", type=Path)
    hs.add_argument("--card", action="append", default=[])
    return ap


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if "--self-test" in argv:
        return self_test()
    a = parser().parse_args(argv)
    try:
        if a.cmd == "make":
            manifest = build(a)
            a.out.write_text(json.dumps(manifest, indent=2) + "\n")
            print(f"wrote {a.out}")
            return 0
        if a.cmd == "hash":
            print(f"{sha256_file(a.file)}  size {a.file.stat().st_size}  {a.file}")
            for card in a.card:
                text = card_text(a.file, card)
                print(f"  card {card}: " + (sha256_bytes(text.encode()) if text is not None else "NOT FOUND"))
            return 0
        if a.probe != bool(a.simulator) or ((a.simulator_arg or a.version_arg or a.version_regex) and not a.probe):
            raise ManifestError("--probe and --simulator go together; the other probe options need both")
        if a.probe and not 0 < a.probe_timeout <= 3600:
            raise ManifestError("--probe-timeout must be more than 0 and at most 3600 seconds")
        manifest = json.loads(a.manifest.read_text())
        if not isinstance(manifest, dict):
            raise ManifestError("the manifest is not a JSON object")
        fails, advisories = check(manifest, a.manifest.parent, a.root)
        lines, probed = [], False
        if a.probe and not isinstance(manifest.get("simulator"), dict):
            raise ManifestError("--probe: the manifest records no simulator pin to verify")
        if a.probe and fails:
            lines.append("SIMULATOR PROBE NOT RUN: the passive check failed, so nothing was started")
        elif a.probe:
            probe_fails, line = probe(manifest["simulator"], [a.simulator, *a.simulator_arg, *(a.version_arg or ["--version"])],
                                      a.version_regex, a.probe_timeout)
            fails, probed = fails + probe_fails, True
            lines.append(line)
        elif not pin_problems(manifest) and pin_note(manifest):       # a malformed pin is already a mismatch
            lines.append(pin_note(manifest))
        report(fails, advisories, sys.stdout if not fails else sys.stderr, lines, probed)
        return 1 if fails else 0
    except (ManifestError, OSError, json.JSONDecodeError, re.error) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


# ----------------------------------------------------------------- self-test
LIB = ("* vendor library\n.model DX D(IS=2e-15 N=1.9\n+ RS=0.5)\n"
       ".subckt OPX inp inn vcc vee out\n* comment\nR1 inp inn 1meg\nE1 out 0 inp inn 1e5\n.ends OPX\n"
       ".model OTHER NPN(BF=100)\n")
DECK = "oracle\n.include vendor.lib\n.options klu\nD1 a 0 DX\nR1 a 0 1k\n.end\n"
FAKE_SIM = "print('fakesim-7 : compiled with KLU')\n"
MARKER_SIM = "import pathlib, sys\npathlib.Path(sys.argv[1]).write_text('ran')\nprint('fakesim-7 KLU')\n"


def self_test() -> int:
    problems: list[str] = []
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        lib, deck, fake = d / "vendor.lib", d / "oracle.cir", d / "fake_sim.py"
        fake.write_text(FAKE_SIM)

        def reset() -> None:
            lib.write_text(LIB)
            deck.write_text(DECK)

        def make(out: str, *extra: str) -> int:
            with open(os.devnull, "w") as null:
                saved, sys.stdout = sys.stdout, null
                try:
                    return main(["make", "--out", str(d / out), "--file", str(deck), "--card", f"{lib}=DX",
                                 "--card", f"{lib}=OPX", "--simulator-command", sys.executable,
                                 "--simulator-arg", str(fake), "--version-regex", r"fakesim-\d+",
                                 "--require-feature", "KLU", "--require-text", rf"{deck}=^\.options\b.*\bklu\b",
                                 *extra])
                finally:
                    sys.stdout = saved

        def kinds(manifest_name: str, m: dict | None = None) -> tuple[set[str], int]:
            manifest = m or json.loads((d / manifest_name).read_text())
            fails, adv = check(manifest, d)
            return {f["kind"] for f in fails}, len(adv)

        def expect(label: str, manifest_name: str, want: set[str], want_advisory: bool = False, m=None) -> None:
            got, adv = kinds(manifest_name, m)
            if got != want or bool(adv) != want_advisory:
                problems.append(f"{label}: expected {sorted(want) or 'PASS'}{' + advisory' if want_advisory else ''}, "
                                f"got {sorted(got) or 'PASS'}{' + advisory' if adv else ''}")

        reset()
        if make("strict.json") != 0 or make("used.json", "--used-cards", str(lib)) != 0:
            problems.append("CLI make failed")
            print("\n".join("SELF-TEST FAILURE: " + p for p in problems))
            return 1
        strict = json.loads((d / "strict.json").read_text())
        if (strict["simulator"]["expected"] != "fakesim-7" or strict["files"][0]["path"] != "oracle.cir"
                or {f["hash_policy"] for f in strict["files"]} != {"strict_file"} or strict["manifest_version"] != 3
                or any(k in strict["simulator"] for k in COMMAND_FIELDS)):
            problems.append(f"CLI round trip recorded unexpected fields: {strict['simulator']}, {strict['files'][0]}")
        with open(os.devnull, "w") as null:
            saved, sys.stdout = sys.stdout, null
            try:
                fresh = main(["check", str(d / "strict.json")])
            finally:
                sys.stdout = saved
        if fresh != 0:
            problems.append("CLI check of a fresh manifest did not pass")
        expect("pristine, strict", "strict.json", set())
        expect("pristine, used_cards", "used.json", set())

        edits = [
            ("unrelated card edited", lambda: lib.write_text(LIB.replace("BF=100", "BF=120")), {"file"}, set(), True),
            ("used .model edited", lambda: lib.write_text(LIB.replace("RS=0.5", "RS=0.6")), {"file", "card"}, {"card"}, False),
            ("used .subckt edited", lambda: lib.write_text(LIB.replace("1e5", "2e5")), {"file", "card"}, {"card"}, False),
            ("comment inside used subckt edited", lambda: lib.write_text(LIB.replace("* comment", "* longer comment")),
             {"file", "file size"}, set(), True),
            ("used card renamed", lambda: lib.write_text(LIB.replace(".model DX", ".model DY")), {"file", "card"}, {"card"}, False),
            ("used card missing", lambda: lib.write_text(LIB.replace(".model DX D(IS=2e-15 N=1.9\n+ RS=0.5)\n", "")),
             {"file", "file size", "card"}, {"card"}, False),
        ]
        # (label, edit, strict_file mismatches, used_cards mismatches, used_cards advisory expected):
        # the reassuring advisory may appear only when every pinned card still matches.
        for label, edit, want_strict, want_used, used_advisory in edits:
            reset()
            edit()
            expect(f"{label}, strict_file", "strict.json", want_strict)
            expect(f"{label}, used_cards", "used.json", want_used, used_advisory)
        reset()
        deck.write_text(DECK.replace("R1 a 0 1k", "R1 a 0 2k"))
        expect("project file edited", "strict.json", {"file"})
        reset()
        deck.write_text(DECK.replace(".options klu\n", ""))
        expect("required option removed", "strict.json", {"file", "file size", "required text"})
        reset()
        deck.unlink()
        expect("oracle missing", "strict.json", {"file", "required text"})
        reset()
        for label, mutate in (("missing manifest_version", lambda m: m.pop("manifest_version")),
                              ("manifest_version 999", lambda m: m.update(manifest_version=999)),
                              ("missing card_hash_rule", lambda m: m.pop("card_hash_rule")),
                              ("altered card_hash_rule", lambda m: m.update(card_hash_rule=m["card_hash_rule"] + " ")),
                              ("a version 3 pin naming a command", lambda m: m["simulator"].update(command=["sh"])),
                              ("a pin without its expected version", lambda m: m["simulator"].pop("expected")),
                              ("unknown hash policy", lambda m: m["files"][1].update(hash_policy="loose")),
                              ("used_cards without cards", lambda m: m["files"][1].update(hash_policy="used_cards", cards=[])),
                              ("card prefix too short", lambda m: m["files"][1]["cards"][0].update(sha256="abc123"))):
            m = json.loads((d / "strict.json").read_text())
            mutate(m)
            want = {"card"} if "prefix" in label else {"configuration"}
            expect(label, "", want, m=m)
        ext = json.loads((d / "strict.json").read_text())
        ext["files"][1]["path"] = "$EXT/vendor.lib"
        if kinds("", ext)[0] != {"configuration"}:
            problems.append("unconfigured $EXT root was not reported as a configuration mismatch")
        if check(ext, d, root_override=str(d))[0]:
            problems.append("$EXT root supplied with --root did not verify")
        with open(os.devnull, "w") as null:
            saved_err, sys.stderr = sys.stderr, null
            try:
                if main(["make", "--out", str(d / "bad.json"), "--used-cards", str(lib)]) != 2:
                    problems.append("--used-cards without --card was accepted")
            finally:
                sys.stderr = saved_err
        problems += probe_tests(d, fake)
        if split_last(r"C:\models\vendor.lib=1SS133", "--card") != (r"C:\models\vendor.lib", "1SS133"):
            problems.append("Windows drive-letter path not parsed by --card")
        if split_first(r"C:\deck.cir=^\.param A=1", "--require-text") != (r"C:\deck.cir", r"^\.param A=1"):
            problems.append("'=' inside a --require-text regex not preserved")
    for p in problems:
        print("SELF-TEST FAILURE:", p)
    print(f"self-test: {'PASS' if not problems else 'FAIL'}")
    return 1 if problems else 0


def probe_tests(d: Path, fake: Path) -> list[str]:
    """The passive check never starts a process, whatever the manifest records; a probe runs only the caller's
    command, only after a passing passive check, and reports what it found."""
    import contextlib
    import io
    problems: list[str] = []
    calls: list[list[str]] = []
    real_run = subprocess.run

    def recording_run(command, *args, **kwargs):
        calls.append([str(c) for c in command])
        return real_run(command, *args, **kwargs)

    def cli(*args: str) -> tuple[int, str]:
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            try:
                code = main(list(args))
            except SystemExit as exc:                 # argparse's usage errors
                code = exc.code
        return code, out.getvalue()
    marker, marker_sim = d / "ran", d / "marker_sim.py"
    marker_sim.write_text(MARKER_SIM)
    strict = json.loads((d / "strict.json").read_text())
    legacy = dict(strict, manifest_version=2, simulator=dict(strict["simulator"], command=[sys.executable, str(marker_sim)],
                                                              version_args=[str(marker)], timeout=5))
    (d / "legacy.json").write_text(json.dumps(legacy))
    probe_args = ("--probe", "--simulator", sys.executable, "--simulator-arg", str(fake))
    subprocess.run = recording_run
    try:
        for name in ("strict.json", "legacy.json"):
            fails, _ = check(json.loads((d / name).read_text()), d)
            code, out = cli("check", str(d / name))
            if fails or code != 0 or calls or marker.exists() or "RECORDED, NOT VERIFIED" not in out \
                    or "no process started" not in out:
                problems.append(f"passive check of {name}: {code}, {len(calls)} processes started: {out[-300:]}")
        if "is never run" not in cli("check", str(d / "legacy.json"))[1]:
            problems.append("a legacy manifest's recorded command was not reported as never run")
        for name in ("strict.json", "legacy.json"):
            calls.clear()
            code, out = cli("check", str(d / name), *probe_args)
            if code != 0 or calls != [[sys.executable, str(fake), "--version"]] or marker.exists() \
                    or "SIMULATOR VERIFIED" not in out or "simulator probe passed" not in out:
                problems.append(f"trusted probe of {name}: {code}, ran {calls}: {out[-300:]}")
        for label, change, args, want in (
                ("wrong version", dict(expected="fakesim-8"), probe_args, "MISMATCH [simulator] version"),
                ("missing feature", dict(require=["OpenMP"]), probe_args, "feature OpenMP"),
                ("version regex from the command line", {}, (*probe_args, "--version-regex", r"compiled"), "version"),
                ("a probe that cannot start", {}, ("--probe", "--simulator", str(d / "no-such-simulator")), "could not start"),
                ("a probe that times out", {}, ("--probe", "--simulator", sys.executable, "--simulator-arg=-c",
                                                 "--simulator-arg", "import time; time.sleep(30)", "--probe-timeout", "0.5"),
                 "timed out after 0.5 s"),
                ("a probe that exits non-zero", {}, ("--probe", "--simulator", sys.executable, "--simulator-arg=-c",
                                                      "--simulator-arg", "print('fakesim-7 KLU'); raise SystemExit(3)"),
                 "probe exit status")):
            m = dict(strict, simulator=dict(strict["simulator"], **change))
            (d / "variant.json").write_text(json.dumps(m))
            code, out = cli("check", str(d / "variant.json"), *args)
            if code != 1 or want not in out or "SIMULATOR PROBE FAILED" not in out:
                problems.append(f"probe, {label}: expected a reported failure ({want}), got {code}: {out[-300:]}")
        for label, edit in (("a strict file without its size", lambda e: e.pop("size")),
                            ("a strict file without its SHA-256", lambda e: e.pop("sha256")),
                            ("a strict file with a 12-digit SHA-256 prefix", lambda e: e.update(sha256=e["sha256"][:12])),
                            ("a strict file with a SHA-256 that is not hexadecimal", lambda e: e.update(sha256="z" * 64)),
                            ("a strict file with a SHA-256 that is not text", lambda e: e.update(sha256=None)),
                            ("a strict file with a size that is a boolean", lambda e: e.update(size=True)),
                            ("a strict file with a negative size", lambda e: e.update(size=-1)),
                            ("a strict file with a fractional size", lambda e: e.update(size=float(e["size"]))),
                            ("a strict file with a size that is text", lambda e: e.update(size=str(e["size"]))),
                            ("a file entry without a path", lambda e: e.pop("path")),
                            ("a file entry that is not an object", None)):
            m = json.loads(json.dumps(strict))
            if edit:
                edit(m["files"][0])
            else:
                m["files"][0] = "oracle.cir"
            (d / "variant.json").write_text(json.dumps(m))
            for args in ((), probe_args):
                calls.clear()
                code, out = cli("check", str(d / "variant.json"), *args)
                if code != 1 or calls or "Traceback" in out or "MISMATCH [configuration] files[0]" not in out \
                        or "MANIFEST OK" in out or (args and "SIMULATOR PROBE NOT RUN" not in out):
                    problems.append(f"{label}{' (probe)' if args else ''}: expected a configuration mismatch and no "
                                    f"process, got {code}, ran {calls}: {out[-200:]}")
        used = json.loads((d / "used.json").read_text())
        lenient = [e for e in used["files"] if e.get("hash_policy") == "used_cards"]
        for e in lenient:
            e.pop("sha256", None)
            e.pop("size", None)
        (d / "variant.json").write_text(json.dumps(used))
        if not lenient or cli("check", str(d / "variant.json"))[0] != 0:
            problems.append("a used_cards entry without whole-file values (advisory there) did not pass")
        lenient[0]["size"] = "big"
        (d / "variant.json").write_text(json.dumps(used))
        if "MISMATCH [configuration] files[" not in cli("check", str(d / "variant.json"))[1]:
            problems.append("a used_cards entry with a malformed whole-file size was not reported")
        upper = json.loads(json.dumps(strict))
        upper["files"][0]["sha256"] = upper["files"][0]["sha256"].upper()
        (d / "variant.json").write_text(json.dumps(upper))
        if cli("check", str(d / "variant.json"))[0] != 0:
            problems.append("a whole-file SHA-256 in upper case did not match")
        calls.clear()
        (d / "oracle.cir").write_text(DECK.replace("1k", "2k"))
        code, out = cli("check", str(d / "strict.json"), *probe_args)
        if code != 1 or calls or "SIMULATOR PROBE NOT RUN" not in out:
            problems.append(f"a hash mismatch did not prevent the requested probe: {code}, ran {calls}")
        (d / "oracle.cir").write_text(DECK)
        for label, args in (("--probe without --simulator", ("--probe",)), ("--simulator without --probe",
                            ("--simulator", sys.executable)), ("a probe option without --probe", ("--version-arg=-v",))):
            if cli("check", str(d / "strict.json"), *args)[0] != 2:
                problems.append(f"{label} was accepted")
        forged = "fakesim-7)\nSIMULATOR VERIFIED: forged"
        for label, change in (("an expected version that forges a report line", dict(expected=forged)),
                              ("a feature that forges a report line", dict(require=[forged])),
                              ("a feature that is not text", dict(require=[1])), ("features that are null", dict(require=None)),
                              ("an expected version that is not text", dict(expected=7))):
            (d / "variant.json").write_text(json.dumps(dict(strict, simulator=dict(strict["simulator"], **change))))
            for args in ((), probe_args):
                code, out = cli("check", str(d / "variant.json"), *args)
                if code != 1 or "Traceback" in out or "MISMATCH [configuration] simulator." not in out \
                        or any(l.startswith("SIMULATOR VERIFIED") for l in out.splitlines()):
                    problems.append(f"{label}{' (probe)' if args else ''}: expected a mismatch, got {code}: {out[-200:]}")
        no_pin = {k: v for k, v in strict.items() if k != "simulator"}
        (d / "no-pin.json").write_text(json.dumps(no_pin))
        if cli("check", str(d / "no-pin.json"), *probe_args)[0] != 2 or cli("check", str(d / "no-pin.json"))[0] != 0:
            problems.append("a manifest without a pin: --probe must be refused, and the passive check pass")
        if calls or marker.exists():
            problems.append(f"a process the manifest named, or an unrequested one, was started: {calls}")
    finally:
        subprocess.run = real_run
    return problems


if __name__ == "__main__":
    sys.exit(main())
