#!/usr/bin/env python3
"""What already exists, before anything is created: a static, read-only inventory of explicitly given folders.

    inventory.py PROJECT... [--also FOLDER]... [--need KIND.ROW=VALUE|n/a]... [--sizes]
    inventory.py --self-test
Exit: 0 an inventory was made, its unknowns listed in it; 2 a given folder could not be inspected. JSON on standard output: for
reading, kept nowhere, authorizing nothing (no reuse, creation or cleanup).

Reads only: named configuration and lock files of the given folders, as data; the project's own records (project record, declared
registers, release records, handoffs) and git index; marker files of first-level folders; the location variables named below. A configured
location elsewhere is looked at for existence and mount, never into. Programs (configuration included) are never run or imported; no process
is started (there are no executable queries), nothing is written, no network is used, nothing is searched. Secret-bearing files are
reported by existence at most, and the environment is never listed. Values are shown only in the shape of a plain version, name or path, and
whatever looks like a secret is withheld; a short secret used as a folder name cannot be recognized. The rest is unknown, with the reason.

A class is a proposal from evidence, never from a name. Reuse is "compatible" only when every row that applies is known equal. Not a
compatibility solver, and not a sandbox: it limits what this tool does, nothing else. macOS and Linux. Standard library only.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import re
import stat
import struct
import sys
from pathlib import Path

sys.dont_write_bytecode = True

HERE = Path(__file__).resolve().parent
QUERIES: tuple = ()                                                # executable queries: none. Each would be its own reviewed change
LIMITS = {"projects": 16, "entries": 4000, "files": 200, "file": 1 << 20, "lock": 32 << 20, "records": 100, "locations": 500, "measured": 200_000, "seconds": 10.0}

# Where a tool was told to keep something: read one by one, by name. Nothing else of the environment is read.
VARIABLES = {
    "CARGO_HOME": ("dependency-store", "cargo"), "RUSTUP_HOME": ("toolchain", "rustup"), "CARGO_TARGET_DIR": ("build-tree", "cargo"),
    "SCCACHE_DIR": ("compiler-cache", "sccache"), "CCACHE_DIR": ("compiler-cache", "ccache"), "CPM_SOURCE_CACHE": ("dependency-store", "cpm"),
    "UV_CACHE_DIR": ("dependency-store", "uv"), "UV_PYTHON_INSTALL_DIR": ("toolchain", "uv"), "UV_PROJECT_ENVIRONMENT": ("environment", "uv"),
    "VIRTUAL_ENV": ("environment", "python"), "PIP_CACHE_DIR": ("dependency-store", "pip"), "NPM_CONFIG_CACHE": ("dependency-store", "npm"),
    "npm_config_cache": ("dependency-store", "npm"), "YARN_CACHE_FOLDER": ("dependency-store", "yarn"), "NVM_DIR": ("toolchain", "nvm"),
    "PLAYWRIGHT_BROWSERS_PATH": ("sdk", "playwright"), "HF_HOME": ("asset", "hugging face"), "HF_HUB_CACHE": ("asset", "hugging face"),
    "TORCH_HOME": ("asset", "torch")}
# file: (parser, ((key, kind of location or pinned row, tool), ...)). Other keys are not looked at; more ecosystems belong to their references.
CONFIGS = {
    "rust-toolchain.toml": ("toml", (("toolchain.channel", "pin:toolchain.version", "rust"),)),
    ".cargo/config.toml": ("toml", (("build.target-dir", "build-tree", "cargo"),)),
    "pyproject.toml": ("toml", (("project.requires-python", "pin:toolchain.version", "python"),)),
    "package.json": ("json", (("packageManager", "pin:packages.manager", "node"),)),
    ".python-version": ("line", (("", "pin:environment.interpreter", "python"),))}
LOCKS = {"Cargo.lock": "build-tree", "uv.lock": "environment", "poetry.lock": "environment", "pdm.lock": "environment",
         "package-lock.json": "packages", "pnpm-lock.yaml": "packages", "yarn.lock": "packages", "bun.lock": "packages"}
PROGRAMS = ("CMakeLists.txt", "Makefile", "build.rs", "setup.py", "noxfile.py", ".envrc", "Dockerfile", "vite.config.js", "vite.config.ts",
            "vite.config.mjs", "nuxt.config.ts", "nuxt.config.js", "next.config.js", "next.config.mjs", "conftest.py")
SECRETS = (".env", ".env.local", ".env.production", ".dev.vars", ".npmrc", ".yarnrc.yml", ".pypirc", ".netrc", ".git-credentials",
           ".cargo/credentials.toml", ".cargo/credentials", "credentials.json", "secrets.json", ".aws", ".ssh", ".gnupg")
SECRET_NAME = re.compile(r"(?i)^\.env|credential|secret|token|passw|netrc|npmrc|pypirc|yarnrc|\.(pem|key|p12|pfx|keystore)$|^id_(rsa|ed25519|ecdsa)")
MARKERS = {"pyvenv.cfg": ("environment", "python"), "CMakeCache.txt": ("build-tree", "cmake"), ".package-lock.json": ("packages", "npm")}
NUMBER = r"v?\d+(?:\.\d+){0,3}(?:[.-]?(?:a|b|rc|alpha|beta|dev|pre|post|final)\.?\d{0,4}(?:\.\d{1,4})?)?"
VERSION = re.compile(r"(?:(?:stable|beta|nightly)(?:-\d{4}-\d\d-\d\d)?|" + NUMBER + r"|(?=.*\d)[\d .<>=~^|*xX,-]{1,40})")
SHAPES = {"version": VERSION, "implementation": re.compile(r"(?i)(cpython|pypy|graalpy|micropython)"), "generator": re.compile(
    r"(Ninja( Multi-Config)?|(Unix|MSYS|MinGW|NMake|Borland|Watcom) Makefiles.{0,4}|Xcode|Visual Studio \d+ \d{4}( Win64)?|Green Hills MULTI)"),
    "configuration": re.compile(r"(?i)(debug|release|relwithdebinfo|minsizerel|[a-z]{1,4}san)"), "target": re.compile(r"(?i)((arm|x86|i[3-6]86|aarch64|riscv)\w{0,6};?){1,4}")}
FACTS = {"pyvenv.cfg": {"version_info": "version", "version": "version", "implementation": "implementation", "home": "home"},
         "CMakeCache.txt": {"CMAKE_HOME_DIRECTORY": "source", "CMAKE_GENERATOR": "generator", "CMAKE_CXX_COMPILER": "compiler",
                            "CMAKE_BUILD_TYPE": "configuration", "CMAKE_OSX_ARCHITECTURES": "target"}}     # other keys are not looked at
READABLE = re.compile(r"\.git/index|\.agent-state/budget/project\.json|\.agent-state/handoffs/[^/]+\.md|ops/releases/[^/]+/[^/]+\.json|"
                      r"([^/]+/)?(pyvenv\.cfg|CMakeCache\.txt)")
HINTS = re.compile(r"(?i)^(\.?(cache|venv|nuxt|output|wrangler|data|turbo|next)|node_modules|build.*|cmake-build.*|target|dist|out|tmp|temp|deriveddata)$")
# What must be known equal before existing infrastructure is reused (RFC 0001, document 08, 4.4).
ROWS = {"toolchain": ("tool", "implementation", "version", "target", "shared"), "environment": ("project", "interpreter", "lock"),
        "packages": ("checkout", "lock", "manager"), "build-tree": ("source", "generator", "compiler", "configuration", "target", "dependencies"),
        "compiler-cache": ("tool", "path-mapping", "link-mode"), "dependency-store": ("tool", "key"), "sdk": ("tool", "version"),
        "image": ("digest",), "asset": ("revision", "digests")}
MANAGER = re.compile(r"((?:npm|pnpm|yarn|bun)@" + NUMBER + r")(?:\+.*)?")
WORD = re.compile(r"[\w .+/:()@-]{1,200}")
IDENTITY = re.compile(r"(?:sha256:[0-9a-f]{64}|git:[0-9a-f]{7,40}|[\w.@-]{1,40})")
WITHHELD = "<withheld>"
SECRET_SHAPE = re.compile(r"(?i)gh[oprsu]_\w{8}|github_pat_|glpat-|npm_[a-z0-9]{12}|\bsk-[\w-]{12}|xox[abprs]-|A(?:KIA|SIA)[0-9A-Z]{12}|AIza[\w-]{12}|eyJ[\w-]{12}|"
                          r"-----BEGIN|://|[^/\s]+:[^/\s]*@|(?:token|secret|passw(?:or)?d|api[_-]?key)\s*[=:]|"
                          r"(?=[a-z0-9+=]*\d)(?=[a-z0-9+=]*[a-z])[a-z0-9+=]{32,}")
_ops = None


class Unknown(Exception):
    """Not established. The message never holds file content."""


class Missing(Unknown):
    pass


def ops():
    """artifact_ops.py beside this file (volumes, measuring)."""
    global _ops
    if _ops is None:
        spec = importlib.util.spec_from_file_location("inventory_artifact_ops", HERE / "artifact_ops.py")
        _ops = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(_ops)
    return _ops


# --- what is shown ------------------------------------------------------------------------------------------------

def clean(x):
    """Everything that is printed passes here: what has the shape of a secret is withheld, segment by segment."""
    if isinstance(x, dict):
        return {clean(k): clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [clean(v) for v in x]
    if not isinstance(x, str) or re.fullmatch(r"sha256:[0-9a-f]{64}", x):
        return x
    if re.search(r"(?i)://|-----BEGIN|[^/\s]+:[^/\s]*@", x):
        return WITHHELD
    return "/".join(WITHHELD if SECRET_SHAPE.search(p) or not p.isprintable() or len(p) > 400 else p for p in x.split("/"))


def plain_path(value, base: str) -> str:
    """An absolute path from a configured value, or Unknown: nothing is expanded that a program would expand."""
    if not isinstance(value, str) or not value or len(value) > 1024 or not value.isprintable() or re.search(r"://|[$`*?<>|\"';~]|%\w", value) \
            or any(SECRET_SHAPE.search(p) for p in value.split("/")):
        raise Unknown("a value was given that is not a plain path: not shown")
    return os.path.normpath(os.path.join(base, value))


def plain(pattern: re.Pattern, value) -> str:
    m = pattern.fullmatch(value.strip()) if isinstance(value, str) else None
    if not m or SECRET_SHAPE.search(m.group(0)):
        raise Unknown("a value was given that does not have the expected shape: not shown")
    return m.group(1) if pattern is MANAGER else m.group(0)


# --- what is read -------------------------------------------------------------------------------------------------

def there(path: str):
    """True, False, or "unknown" when it cannot be looked at."""
    try:
        os.lstat(path)
        return True
    except (FileNotFoundError, NotADirectoryError):
        return False
    except (OSError, ValueError):
        return "unknown"


def readable(rel: str) -> bool:
    """The named files, and no others. A secret-bearing name is never among them."""
    return not any(SECRET_NAME.search(p) for p in rel.split("/")) and (rel in CONFIGS or rel in LOCKS or bool(READABLE.fullmatch(rel)))


class Reader:
    """The only place that opens a file: a named one, inside a given folder, plain, not through a link, and not too large."""

    def __init__(self):
        self.opened: list[str] = []

    def read(self, root: str, rel: str, limit: int | None = None, declared: bool = False) -> bytes:
        path, limit = os.path.join(root, rel), LIMITS["file"] if limit is None else limit
        if not readable(rel) and not (declared and rel.endswith(".json") and not any(SECRET_NAME.search(p) for p in rel.split("/"))):
            raise Unknown("not a file this inventory reads")
        try:
            st = os.lstat(path)
            if not stat.S_ISREG(st.st_mode) or os.path.realpath(path) != path:
                raise Unknown("not a plain file there (a link is not followed)")
            if st.st_size > limit or len(self.opened) >= LIMITS["files"]:
                raise Unknown("larger than, or past, what is read")
            fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
            with os.fdopen(fd, "rb") as f:
                self.opened.append(rel)
                data = f.read(limit + 1)
        except (FileNotFoundError, NotADirectoryError):
            raise Missing("not there") from None
        except OSError as e:
            raise Unknown(f"cannot be read ({e.strerror})") from None
        if len(data) > limit:
            raise Unknown("larger than what is read")
        return data


def parse(kind: str, data: bytes):
    """Data, or Unknown. Never an error that quotes the file."""
    try:
        text = data.decode("utf-8")
        if kind == "json":
            return json.loads(text)
        if kind == "toml":
            import tomllib
            return tomllib.loads(text)
        if "\n" in text.strip():
            raise Unknown("more than one value")
        return text.strip()
    except ImportError:
        raise Unknown("this Python cannot parse TOML") from None
    except (ValueError, RecursionError):
        raise Unknown(f"not valid {kind}") from None


def dig(data, key: str):
    for part in key.split(".") if key else ():
        data = data.get(part) if isinstance(data, dict) else None
    return data


def listed(folder: str, limit: int) -> list[os.DirEntry]:
    """One folder, not below it; Unknown when it is larger than the limit or cannot be read."""
    out = []
    try:
        if os.path.realpath(folder) != folder:
            raise Unknown("a link is not followed")
        with os.scandir(folder) as it:
            for e in it:
                out.append(e)
                if len(out) > limit:
                    raise Unknown(f"more than {limit} entries")
    except FileNotFoundError:
        raise Missing("not there") from None
    except OSError as e:
        raise Unknown(f"cannot be listed ({e.strerror})") from None
    return sorted(out, key=lambda e: e.name)


def tracked_paths(data: bytes) -> set[str]:
    """The committed or staged paths of a git index (versions 2 and 3), or Unknown for anything else."""
    try:
        magic, version, count = struct.unpack(">4sLL", data[:12])
        if magic != b"DIRC" or version not in (2, 3) or hashlib.sha1(data[:-20]).digest() != data[-20:]:
            raise Unknown("a git index of another kind")
        at, end, out = 12, len(data) - 20, set()
        for _ in range(count):
            mode, flags = struct.unpack(">L", data[at + 24:at + 28])[0], struct.unpack(">H", data[at + 60:at + 62])[0]
            start = at + (64 if flags & 0x4000 else 62)
            stop = data.index(b"\0", start, end)
            if mode == 0o040000:
                raise Unknown("a sparse git index")
            out.add(os.fsdecode(data[start:stop]))
            at += (stop - at) // 8 * 8 + 8
        while at < end:
            if not data[at:at + 1].isupper():
                raise Unknown("a split git index, or an extension that must be understood")
            at += 8 + struct.unpack(">L", data[at + 4:at + 8])[0]
        return out
    except (struct.error, ValueError):
        raise Unknown("a git index that cannot be read") from None


# --- reuse --------------------------------------------------------------------------------------------------------

def same(needed: str | None, found: str | None) -> str:
    """equal, differs or unknown. Equal only for the same text; a range, or a text that is a part of the other, establishes nothing."""
    if needed is None or found is None or re.search(r"[<>=~^|*]", needed + found):
        return "unknown"
    return "equal" if needed == found else "unknown" if needed in found or found in needed else "differs"


def reuse(kind: str, needed: dict, found: dict) -> dict:
    """Compatible when every row that applies is known equal; incompatible when one is known to differ; else unknown."""
    rows = {}
    for row in ROWS.get(kind, ()):
        n, f = needed.get(row), found.get(row)
        result = "not applicable (the caller's statement)" if n == "n/a" else same(n, f)
        rows[row] = {"needed": n, "found": f, "result": result}
    results = [r["result"] for r in rows.values()]
    state = "unknown" if not rows else "incompatible" if "differs" in results else "unknown" if "unknown" in results or "equal" not in results else "compatible"
    return {"state": state, "rows": rows}


# --- one project --------------------------------------------------------------------------------------------------

class Inventory:
    def __init__(self, project: str, reader: Reader, needs: dict, volumes=None, environ=None):
        self.root, self.reader, self.needs = os.path.realpath(project), reader, needs
        self.volumes, self.environ = volumes or ops().VOLUMES, os.environ if environ is None else environ
        self.entries: list[dict] = []
        self.unknown: list[str] = []
        self.pins: list[dict] = []
        self.locks: dict = {}
        self.needed = {"environment": {"project": self.root}, "packages": {"checkout": self.root}, "build-tree": {"source": self.root}}

    def place(self, path: str) -> tuple[str, str]:
        """(local, verified, or what it is instead; why). A registered location is judged by its record, with Phase 4b's checks."""
        held = max((x for x in self.registered if path == x[0] or path.startswith(x[0] + "/")), key=lambda x: len(x[0]), default=None)
        if held:
            return ops().volume_state(path, self.root, held[1], self.volumes, held[2] if path == held[0] else None)
        try:
            if os.path.realpath(path) != path:
                return "unverifiable", "it is reached through a link, which is not followed"
            if ops().unmounted_folder(path, self.root, self.volumes):
                return "absent", "it lies where volumes are mounted, and nothing is mounted there"
            if ops().same_volume(ops().anchor(path), self.root, self.volumes):
                return "verified", "local"
            return "unverifiable", "on another mount, and not registered"
        except (OSError, ops().Unmeasurable) as e:
            return "unverifiable", getattr(e, "strerror", None) or "where it is mounted cannot be established"

    def add(self, kind: str, tool: str, path: str, how: str, found: dict | None = None, configured: bool = False, marker: str | None = None,
            retention: str | None = None) -> dict:
        e = next((x for x in self.entries if x["path"] == path), None)
        if e is None:
            if len(self.entries) >= LIMITS["locations"]:
                raise Unknown("more locations than are listed")
            state, why = self.place(path)
            e = {"kind": kind, "tool": tool, "path": path, "established": [], "volume": f"{state}: {why}",
                 "exists": there(path) if state == "verified" else "unknown", "found": {}, "configured": False, "marker": None,
                 "retention": None, "known_dependants": [], "other_dependants": "unknown"}
            self.entries.append(e)
        elif e["kind"] in ("unknown", "registered"):
            e.update(kind=kind, tool=tool)
        e["established"].append(how)
        e["found"].update(found or {})
        e["configured"], e["marker"], e["retention"] = e["configured"] or configured, e["marker"] or marker, e["retention"] or retention
        return e

    def attempt(self, what: str, fn, *args, missing: bool = False):
        """fn(), or None with the reason among the unknowns. Absence of a named file is no unknown unless it was expected."""
        try:
            return fn(*args)
        except Missing as e:
            if missing:
                self.unknown.append(f"{what}: {e}")
        except Unknown as e:
            self.unknown.append(f"{what}: {e}")
        return None

    def records(self) -> None:
        """The project's own records: what is registered, and the texts that may name a location."""
        self.registered, self.texts, self.records_complete = [], [], True
        data = self.attempt("project record", lambda: parse("json", self.reader.read(self.root, ".agent-state/budget/project.json")))
        before = len(self.unknown)
        try:
            store = data["storage"] if data else {}
            known = {x["path"]: x["volume"] for x in store.get("locations", [])}
            spaces = [w for w in data.get("workspaces", []) if w["state"] != "removed"] if data else []
            self.registered = [(os.path.abspath(os.path.join(self.root, p)), rec, ino) for p, rec, ino in
                               [(r, known.get(r), None) for r in store.get("roots", [])] + [(w["path"], w.get("volume"), w.get("ino")) for w in spaces]]
            for w in spaces:
                e = self.add("registered", "project record", os.path.abspath(os.path.join(self.root, w["path"])), "registered workspace",
                             retention="run-owned" if w.get("run_owned") else w["retention"])
                if isinstance(w.get("identity"), str) and IDENTITY.fullmatch(w["identity"]):
                    e["found"]["recorded"] = w["identity"]
            declared = store.get("registers")
        except (KeyError, TypeError, AttributeError, ValueError):
            self.unknown.append("project record: not in the expected form")
            declared = None
        if declared is None:
            self.unknown.append("registers: none declared in a project record, so what they name is unknown")
        for r in declared if isinstance(declared, list) else ():
            rel = os.path.relpath(r, self.root) if isinstance(r, str) else ".."
            if rel.startswith(".."):
                self.unknown.append("a declared register lies outside the given folder: not read")
                continue
            self.name("register", rel, declared=True)
        for folder, pattern in ((".agent-state/handoffs", r".*\.md"), ("ops/releases", None)):
            for e in self.attempt(folder, listed, os.path.join(self.root, folder), LIMITS["records"]) or ():
                if pattern and re.fullmatch(pattern, e.name):
                    self.name("handoff", f"{folder}/{e.name}")
                elif not pattern and e.is_dir(follow_symlinks=False):
                    for f in self.attempt(f"a folder of {folder}", listed, e.path, LIMITS["records"]) or ():
                        if f.name.endswith(".json"):
                            self.name("release record", f"{folder}/{e.name}/{f.name}")
        self.records_complete = len(self.unknown) == before and data is not None
        self.tracked = self.attempt("git index", lambda: tracked_paths(self.reader.read(self.root, ".git/index", LIMITS["lock"])), missing=True)

    def name(self, what: str, rel: str, declared: bool = False) -> None:
        data = self.attempt(f"{what} {rel}", lambda: self.reader.read(self.root, rel, None, declared), missing=True)
        if data is not None:
            self.texts.append((what, data.decode("utf-8", "replace")))

    def configuration(self) -> None:
        for rel, (kind, keys) in CONFIGS.items():
            data = self.attempt(rel, lambda rel=rel, kind=kind: parse(kind, self.reader.read(self.root, rel)))
            for key, target, tool in keys:
                value, how = dig(data, key), f"configuration ({rel}{': ' + key if key else ''})"
                if value is not None and target.startswith("pin:"):
                    kind_, row = target[4:].split(".")
                    shown = self.attempt(how, plain, MANAGER if row == "manager" else VERSION, value)
                    if shown:
                        self.pins.append({"row": target[4:], "tool": tool, "value": shown, "from": how})
                        self.needed.setdefault(kind_ if kind_ != "toolchain" else f"toolchain {tool}", {}).update({row: shown})
                elif value is not None:
                    path = self.attempt(how, plain_path, value, self.root)
                    if path:
                        self.attempt(how, self.add, target, tool, path, how, None, True)
        for rel, kind in LOCKS.items():
            data = self.attempt(rel, self.reader.read, self.root, rel, LIMITS["lock"])
            if data is not None:
                self.locks.setdefault(kind, {})[rel] = "sha256:" + hashlib.sha256(data).hexdigest()
        for kind, found in self.locks.items():
            if len(found) == 1 and "lock" in ROWS[kind]:
                self.needed[kind]["lock"] = next(iter(found.values()))
            elif len(found) > 1:
                self.unknown.append(f"which lock file applies to {kind}: there are several")
        for name in VARIABLES:
            value = self.environ.get(name)
            if value is not None:
                kind, tool = VARIABLES[name]
                path = self.attempt(f"variable {name}", plain_path, value, "")
                if path and os.path.isabs(path):
                    self.attempt(name, self.add, kind, tool, path, f"environment ({name})", None, True)
                elif path:
                    self.unknown.append(f"variable {name}: not an absolute path: not shown")
        self.programs = [p for p in PROGRAMS if there(os.path.join(self.root, p)) is True]
        self.unknown += [f"what {p} configures: it is a program, and is not run" for p in self.programs]
        self.secrets = [p for p in SECRETS if there(os.path.join(self.root, p)) is True]

    def folder(self, path: str, rel: str, given: bool) -> None:
        """One folder by its marker files; by its name only as a question. Not looked into unless its volume is verified."""
        m = next((m for m in MARKERS if there(os.path.join(path, m)) is not False), None) if self.place(path)[0] == "verified" else None
        if m is None:
            if given or HINTS.match(os.path.basename(path)):
                self.add("unknown", "unknown", path, "given" if given else "its name only, which establishes nothing")
            return
        kind, tool = MARKERS[m]
        facts = {"checkout": os.path.dirname(path)}
        if m in FACTS:
            data = self.attempt(f"{rel}/{m}", self.reader.read, path if given else self.root, m if given else f"{rel}/{m}")
            if data is None:
                self.add("unknown", "unknown", path, f"a marker file that could not be read ({m})")
                return
            raw = dict(re.findall(r"(?m)^\s*([\w-]+)(?::\w+)?\s*=[ \t]*(\S.*?)\s*$", data.decode("utf-8", "replace")))
            facts = {}
            for key, row in FACTS[m].items():
                value = self.attempt(f"{m}: {key}", plain, SHAPES.get(row, WORD), raw[key]) if key in raw and row not in facts else None
                if value:
                    facts[row] = value
            if kind == "environment":
                facts["project"] = os.path.dirname(path)
                facts["interpreter"] = " ".join(facts[x] for x in ("implementation", "version") if x in facts) or None
                home = facts.pop("home", "")
                if os.path.isabs(home):
                    e = self.add("toolchain", "python", home, "named by an environment", {x: facts[x] for x in ("implementation", "version") if x in facts}, True)
                    e["known_dependants"].append(path)
        self.add(kind, tool, path, f"marker file ({m})", facts, marker=m)

    def classify(self, e: dict) -> None:
        """A proposal from evidence. Up needs one fact; down to 5 needs all of them; otherwise unknown (8)."""
        rel = os.path.relpath(e["path"], self.root)
        inside, why, lacks = not rel.startswith(".."), [], []
        committed = None if self.tracked is None else any(p == rel or p.startswith(rel + "/") for p in self.tracked) if inside else False
        end = r"(?:/|(?=[`\"'\s,;:)]|\.?$|\.\s))" if re.search(r"[\d_./-]", rel) else r"(?:/|(?=[`\"']))"           # "build" alone is a word, "build/" a path
        word = re.compile(r"(?<![\w.-])(?:\./)?" + re.escape(rel) + end + "|" + re.escape(e["path"]) + r"(?![\w-])(?!\.\w)")
        named = sorted({what for what, text in self.texts if word.search(text)})
        kind = e["kind"]
        if committed:
            cls, why = 1, ["committed (the git index has files there)"]
        elif named:
            cls, why = 3 if "release record" in named else 2, [f"named by a {x}" for x in named]
        elif e["retention"]:
            cls = {"original": 2, "qualification": 2, "run-owned": 7}.get(e["retention"], 8)
            why = [f"registered, retention {e['retention']}"]
        elif not e["volume"].startswith("verified"):
            cls, why = 8, [f"its volume is not established ({e['volume']})"]
        elif not inside and e["configured"]:
            cls, why = 6, ["configured as a tool's location; what it holds was not inspected, and re-obtainability is not established"]
        elif not inside:
            cls, why = 8, ["nothing establishes what it is"]
        else:
            lacks = [text for bad, text in ((not e["marker"], "no marker file says what made it"),
                                            (committed is None, "whether it is committed is unknown"), (not self.records_complete, "the project's records were not read completely"),
                                            (kind in ("environment", "packages") and len(self.locks.get(kind, {})) != 1, "not exactly one lock file"),
                                            (kind == "build-tree" and e["found"].get("source") != self.root, "its source folder is not this project")) if bad]
            cls = 8 if lacks else 5
            why = lacks or ["marker file, inputs present, not committed, named by none of the records read", "its contents, manual changes and documents that cite it were not inspected"]
        e.update(proposed_class=cls, evidence=why, reproducibility="inputs present" if cls == 5 else "unknown")

    def run(self, also, sizes: bool) -> dict:
        self.records()
        self.configuration()
        for d in self.attempt("the project folder", listed, self.root, LIMITS["entries"], missing=True) or ():
            if d.is_dir(follow_symlinks=False) and d.name not in (".git", ".agent-state"):
                self.attempt(d.name, self.folder, d.path, d.name, False)
            elif d.is_symlink() and HINTS.match(d.name):
                self.unknown.append(f"{d.name}: a link, which is not followed")
        for path in also:
            self.attempt("a given folder", self.folder, path, os.path.basename(path), True)
        for e in self.entries:
            self.classify(e)
            if "recorded" in e["found"]:                           # what was recorded when it was registered, for reuse to verify
                for row in ("lock", "key", "digests", "digest"):
                    if row in ROWS.get(e["kind"], ()):
                        e["found"].setdefault(row, e["found"]["recorded"])
            needed = {**self.needed.get(e["kind"], {}), **self.needs.get(e["kind"], {})}
            if e["kind"] == "toolchain":
                needed = {**self.needed.get(f"toolchain {e['tool']}", {}), **needed}
            e["reuse"] = reuse(e["kind"], needed, {"tool": e["tool"], **e["found"]})
            if not e["volume"].startswith("verified") and e["reuse"]["state"] == "compatible":
                e["reuse"]["state"] = "unknown"                    # what is recorded about something that is not verified to be there
            if sizes:
                e["size"] = self.size(e, also)
            e.pop("configured"), e.pop("marker")
        return {"project": self.root, "pins": self.pins, "locks": self.locks, "programs_not_run": self.programs, "secret_files_not_opened": self.secrets,
                "entries": self.entries, "unknown": sorted(set(self.unknown))}

    def size(self, e: dict, also) -> dict | str:
        """Allocated bytes, only where the given folders or a registration put it in scope, and its volume is verified before and after."""
        scope = [self.root, *also, *(x[0] for x in self.registered)]
        if e["exists"] is not True or not any(e["path"] == x or e["path"].startswith(x + "/") for x in scope):
            return "unknown: not there, not verified, or outside the given and registered folders"
        try:
            m = ops().measure([e["path"]], LIMITS["measured"], LIMITS["seconds"])
        except ops().Unmeasurable:
            return "unknown: unreadable, or past the entry or time limit"
        if self.place(e["path"])[0] != "verified":
            return "unknown: its volume is not verified after measuring"
        return {"allocated": m["allocated"], "logical": m["logical"], "entries": m["entries"]}


def inventory(projects, also=(), needs=None, sizes: bool = False, volumes=None, environ=None) -> tuple[dict, bool]:
    """(the inventory, whether every given folder could be inspected)."""
    out, good, vols = [], True, volumes or ops().VOLUMES
    if len(projects) + len(also) > LIMITS["projects"]:
        raise SystemExit(f"error: more than {LIMITS['projects']} folders")
    reader = Reader()
    also = [os.path.abspath(p) for p in also]                       # as given: where a link leads is no evidence
    for given in dict.fromkeys(projects):
        root = os.path.realpath(given)
        try:
            if ops().unmounted_folder(root, "/", vols) or not os.path.isdir(root):
                raise OSError
            os.scandir(root).close()
        except (OSError, ops().Unmeasurable):
            out.append({"project": root, "unknown": ["not a readable folder, or nothing is mounted there: not inspected, and not empty"]})
            good = False
            continue
        out.append(Inventory(root, reader, needs or {}, vols, environ).run(also, sizes))
    for a in out:                                                  # what several given projects use is a known dependency, not all of them
        for e in a.get("entries", []):
            e["known_dependants"] += [b["project"] for b in out if b is not a and any(x["path"] == e["path"] for x in b.get("entries", []))]
    return {"inventory": out, "limits": LIMITS, "files_opened": sorted(set(reader.opened)), "executable_queries": list(QUERIES),
            "note": "discovery authorizes nothing; unknown is not empty, not disposable and not compatible; user and parent "
            "configuration is not read, so what applies may differ"}, good


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv == ["--self-test"]:
        failures = self_test()
        for f in failures:
            print("FAIL:", f)
        print("inventory self-test: " + ("PASS" if not failures else f"{len(failures)} FAILED"))
        return 1 if failures else 0
    ap = argparse.ArgumentParser(prog="inventory.py", description=__doc__.split("\n\n")[0])
    ap.add_argument("projects", nargs="+", metavar="PROJECT")
    ap.add_argument("--also", action="append", default=[], metavar="FOLDER", help="an existing folder outside the projects to look at")
    ap.add_argument("--need", action="append", default=[], metavar="KIND.ROW=VALUE", help="what reuse needs; n/a: the row does not apply")
    ap.add_argument("--sizes", action="store_true", help="allocated sizes, bounded")
    a = ap.parse_args(argv)
    needs: dict = {}
    for x in a.need:
        left, eq, value = x.partition("=")
        kind, _, row = left.partition(".")
        if not eq or row not in ROWS.get(kind, ()) or not value.isprintable() or len(value) > 400:
            print("error: --need takes KIND.ROW=VALUE, with a row of that kind", file=sys.stderr)
            return 2
        needs.setdefault(kind, {})[row] = value
    out, good = inventory(a.projects, a.also, needs, a.sizes)
    print(json.dumps(clean(out), indent=1))
    return 0 if good else 2


# --- self-test ----------------------------------------------------------------------------------------------------

def self_test() -> list[str]:
    import subprocess                                              # of the tests only: to watch the inventory from outside
    import tempfile
    failures: list[str] = []

    def expect(label: str, condition, detail="") -> None:
        if not condition:
            failures.append(f"{label}: {detail}"[:400])

    def write(root: Path, files: dict) -> None:
        for rel, data in files.items():
            (root / rel).parent.mkdir(parents=True, exist_ok=True)
            (root / rel).write_bytes(data if isinstance(data, bytes) else data.encode())

    def index(*paths, version=2, tail=b"") -> bytes:
        out = struct.pack(">4sLL", b"DIRC", version, len(paths))
        for x in sorted(paths):
            entry = struct.pack(">10L20sH", *[0] * 6, 0o100644, 0, 0, 0, b"", len(x)) + x.encode()
            out += entry + b"\0" * (8 - len(entry) % 8)
        out += tail
        return out + hashlib.sha1(out).digest()

    def record(spaces=(), roots=(), **kw) -> str:
        return json.dumps({"project": "p", "storage": {"limits": {}, "roots": list(roots), "registers": [], **kw}, "workspaces": list(spaces)})

    def cmake(source, **kw) -> str:
        values = {"CMAKE_HOME_DIRECTORY:INTERNAL": source, "CMAKE_GENERATOR:INTERNAL": "Ninja", "CMAKE_CXX_COMPILER:FILEPATH": "/usr/bin/c++",
                  "CMAKE_BUILD_TYPE:STRING": "Release", "CMAKE_OSX_ARCHITECTURES:STRING": "arm64", **kw}
        return "# comment\n" + "".join(f"{k}={v}\n" for k, v in values.items())

    def snapshot(top: Path) -> dict:
        out = {}
        for x in sorted(top.rglob("*")):
            st = x.lstat()
            out[str(x)] = (st.st_mode, st.st_size, st.st_mtime_ns, st.st_ino, x.read_bytes() if x.is_file() and os.access(x, os.R_OK) else None)
        return out

    def look(root, *also, needs=None, sizes=False, environ=None, **kw) -> dict:
        return inventory([str(root)], [str(x) for x in also], needs, sizes, environ=environ or {}, **kw)[0]["inventory"][0]

    def at(found: dict, path) -> dict:
        return next((e for e in found["entries"] if e["path"] == str(path)), {"proposed_class": None, "reuse": {"state": None}, "evidence": [], "exists": None})

    with tempfile.TemporaryDirectory() as tmp_:
        tmp = Path(os.path.realpath(tmp_))

        def project(name: str, **files) -> Path:
            root = tmp / name
            write(root, {".git/index": index("src/a.c", "README"), ".agent-state/budget/project.json": record(), **files.pop("files", {})})
            return root
        # Classes: from evidence, never from a name. Each case differs from the twin in one thing.
        root = project("classes")
        write(root, {"zeta/CMakeCache.txt": cmake(root), "cache/x": "x", "target/x": "x", ".wrangler/state/x": "x", "src/a.c": "", "build-of-docs/x": "x"})
        got = look(root)
        expect("class: marker, inputs, nothing against it", at(got, root / "zeta")["proposed_class"] == 5 and at(got, root / "zeta")["reproducibility"] == "inputs present", got)
        for name in ("cache", "target", ".wrangler", "build-of-docs"):
            expect(f"class: {name}: a name establishes nothing", at(got, root / name)["proposed_class"] == 8 and at(got, root / name)["reproducibility"] == "unknown", at(got, root / name))
        expect("class: a folder nothing points to is not listed", at(got, root / "src")["proposed_class"] is None)
        base = {".git/index": index("src/a.c", "README"), ".agent-state/budget/project.json": record(), ".agent-state/handoffs/h.md": "see zetas and beta",
                "zeta/CMakeCache.txt": cmake(root)}
        space = {"id": "w", "path": str(root / "zeta"), "state": "retained", "retention": "reference"}
        for label, change, cls, why in (
                ("the twin", {}, 5, "marker file"), ("committed", {".git/index": index("zeta/kept")}, 1, "committed"),
                ("named by a handoff", {".agent-state/handoffs/h.md": "audition `zeta/Synth.vst3`"}, 2, "handoff"),
                ("named by its path", {".agent-state/handoffs/h.md": f"in {root}/zeta."}, 2, "handoff"),
                ("named by a release", {"ops/releases/1.0/release.json": json.dumps({"path": "zeta/a.pkg"})}, 3, "release"),
                ("named by a register", {".agent-state/budget/project.json": record(registers=[str(root / "ops/reg.json")]), "ops/reg.json": '{"x": "./zeta/out"}'}, 2, "register"),
                ("registered, reference", {".agent-state/budget/project.json": record([space])}, 8, "registered"),
                ("registered, qualification", {".agent-state/budget/project.json": record([{**space, "retention": "qualification"}])}, 2, "registered"),
                ("run-owned scratch", {".agent-state/budget/project.json": record([{**space, "run_owned": True, "retention": "disposable"}])}, 7, "registered"),
                ("another source", {"zeta/CMakeCache.txt": cmake(tmp / "other")}, 8, "source"),
                ("no marker that can be read", {"zeta/CMakeCache.txt": b"\xff" * 8}, 8, "source"),
                ("registers not declared", {".agent-state/budget/project.json": record(registers=None)}, 8, "records"),
                ("an invalid record", {".agent-state/budget/project.json": "{"}, 8, "records"),
                ("a record of another form", {".agent-state/budget/project.json": "[1]"}, 8, "records"),
                ("a register elsewhere", {".agent-state/budget/project.json": record(registers=[str(tmp / "r.json")])}, 8, "records"),
                ("a register with a secret's name", {".agent-state/budget/project.json": record(registers=[str(root / "ops/credentials.json")]), "ops/credentials.json": "{}"}, 8, "records"),
                ("a handoff with a secret's name", {".agent-state/handoffs/api-token.md": "x"}, 8, "records"),
                ("an index of another kind", {".git/index": index(version=4)}, 8, "committed is unknown"),
                ("a split index", {".git/index": index("src/a.c", tail=b"link" + struct.pack(">L", 0))}, 8, "committed is unknown"),
                ("a damaged index", {".git/index": index("src/a.c")[:-1] + b"?"}, 8, "committed is unknown"),
                ("an index with an optional extension", {".git/index": index("src/a.c", tail=b"TREE" + struct.pack(">L", 2) + b"xx")}, 5, "marker file")):
            for f in ("ops/releases/1.0/release.json", "ops/reg.json", ".agent-state/handoffs/api-token.md"):
                (root / f).unlink(missing_ok=True)
            write(root, {**base, **change})
            e = at(look(root), root / "zeta")
            expect(f"class: {label}", e["proposed_class"] == cls and why in str(e["evidence"]), e)
        write(root, base)
        os.rename(root / ".agent-state", root / "kept")
        expect("class: no project record", at(look(root), root / "zeta")["proposed_class"] == 8)
        os.rename(root / "kept", root / ".agent-state")
        if os.geteuid() != 0:
            os.chmod(root / ".agent-state/handoffs/h.md", 0)
            got = look(root)
            expect("class: an unreadable record", at(got, root / "zeta")["proposed_class"] == 8 and any("cannot be read" in x for x in got["unknown"]), got["unknown"])
            os.chmod(root / ".agent-state/handoffs/h.md", 0o600)

        # Reuse: compatible only when every row that applies is known equal
        lock = "version = 1\n"
        digest = "sha256:" + hashlib.sha256(lock.encode()).hexdigest()
        root = project("reuse", files={"uv.lock": lock, ".python-version": "3.12.4\n"})
        env = {"id": "e", "path": str(root / ".venv"), "state": "retained", "retention": "reference", "identity": digest}
        cfg = "home = /opt/python@3.12/bin\nimplementation = CPython\nversion_info = 3.12.4\n"
        need = {"environment": {"interpreter": "CPython 3.12.4"}}
        for label, files, needs, state in (
                ("the twin", {}, need, "compatible"), ("another lock file now", {"uv.lock": "version = 2\n"}, need, "incompatible"),
                ("another interpreter", {".venv/pyvenv.cfg": cfg.replace("3.12.4", "3.11.9")}, need, "incompatible"),
                ("another implementation", {".venv/pyvenv.cfg": cfg.replace("CPython", "PyPy")}, need, "incompatible"),
                ("a pin that names no implementation", {}, {}, "unknown"), ("a partial pin", {".python-version": "3.12"}, {}, "unknown"),
                ("a range", {}, {"environment": {"interpreter": ">=3.12"}}, "unknown"), ("no recorded identity", {".agent-state/budget/project.json": record()}, need, "unknown"),
                ("two lock files", {"poetry.lock": "x"}, need, "unknown"), ("no version in it", {".venv/pyvenv.cfg": "home = /opt/bin\n"}, need, "unknown"),
                ("rows that do not apply, and none known equal", {}, {"environment": dict.fromkeys(ROWS["environment"], "n/a")}, "unknown")):
            (root / "poetry.lock").unlink(missing_ok=True)
            write(root, {"uv.lock": lock, ".python-version": "3.12.4\n", ".venv/pyvenv.cfg": cfg, ".agent-state/budget/project.json": record([env]), **files})
            e = at(look(root, needs=needs), root / ".venv")
            expect(f"reuse: {label}", e["reuse"]["state"] == state, e["reuse"])
        (root / "poetry.lock").unlink(missing_ok=True)
        write(root, {"uv.lock": lock, ".python-version": "3.12.4\n", ".venv/pyvenv.cfg": cfg, ".agent-state/budget/project.json": record([env])})
        got = look(root)
        home = at(got, "/opt/python@3.12/bin")
        expect("reuse: an environment depends on its interpreter", home.get("known_dependants") == [str(root / ".venv")] and home["other_dependants"] == "unknown", home)
        other = project("other", files={"uv.lock": lock, ".python-version": "3.12.4\n"})
        e = at(look(other, root / ".venv", needs=need), root / ".venv")
        expect("reuse: another project's environment is not", e["reuse"]["state"] == "incompatible" and e["reuse"]["rows"]["project"]["result"] == "differs", e)
        tree = {"build-tree": {"generator": "Ninja", "compiler": "/usr/bin/c++", "configuration": "Release", "target": "arm64", "dependencies": "n/a"}}
        write(other, {"build/CMakeCache.txt": cmake(other)})
        for label, change, state in (("the twin", {}, "compatible"), ("another generator", {"generator": "Xcode"}, "incompatible"),
                                     ("another configuration", {"configuration": "Debug"}, "incompatible"), ("unknown dependencies", {"dependencies": "abc"}, "unknown")):
            e = at(look(other, needs={"build-tree": {**tree["build-tree"], **change}}), other / "build")
            expect(f"reuse: build tree: {label}", e["reuse"]["state"] == state, e["reuse"])
        write(other, {"build/x": "", "rust-toolchain.toml": '[toolchain]\nchannel = "1.80.1"\n', ".cargo/config.toml": '[build]\ntarget-dir = "elsewhere"\n',
                      "package.json": '{"packageManager": "pnpm@9.1.0+sha512.abc"}'})
        got = look(other, environ={"SCCACHE_DIR": str(other / "sc"), "CARGO_TARGET_DIR": "relative"})
        expect("configuration: pins", {(x["row"], x["value"]) for x in got["pins"]} >= {("toolchain.version", "1.80.1"), ("packages.manager", "pnpm@9.1.0")}, got["pins"])
        e = at(got, other / "elsewhere")
        expect("configuration: a location that is not there yet", e["exists"] is False and e["reuse"]["state"] == "unknown" and "target-dir" in str(e["established"]), e)
        expect("configuration: a variable", "SCCACHE_DIR" in str(at(got, other / "sc").get("established")) and any("CARGO_TARGET_DIR" in x for x in got["unknown"]), got["unknown"])
        write(other, {"package.json": "{", "rust-toolchain.toml": b"\xff", ".python-version": "3.12.4\n3.11.9\n"})
        if os.geteuid() != 0:
            os.chmod(other / "uv.lock", 0)
        got = look(other)
        for name, why in (("package.json", "not valid json"), ("rust-toolchain.toml", "not valid toml"), (".python-version", "more than one"),
                          *((("uv.lock", "cannot be read"),) if os.geteuid() != 0 else ())):
            expect(f"configuration: {name}: {why}", any(x.startswith(name) and why in x for x in got["unknown"]), got["unknown"])
        expect("configuration: nothing is concluded from it", not got["pins"] and (os.geteuid() == 0 or "environment" not in got["locks"]), got)
        os.chmod(other / "uv.lock", 0o600)
        empty = tmp / "empty"
        empty.mkdir()
        got = look(empty)
        expect("missing configuration is unknown, not an error", got["entries"] == [] and any("git index" in x for x in got["unknown"]), got)

        # Secrets, programs and scope: a child process is watched from inside by an audit hook, with an environment that cannot be listed
        key = "ghp_" + "Canary0" * 6
        short = "hunter2canary"
        root, unrelated = project("secrets"), project("unrelated", files={"package.json": "{}", "canary.txt": key})
        ran = tmp / "PROGRAM-RAN"
        python = f"open({str(ran)!r}, 'w').write('x')\n"
        write(root, {"setup.py": python, "conftest.py": python, "noxfile.py": python, "vite.config.js": f"require('fs').writeFileSync({str(ran)!r}, 'x')", ".envrc": f"touch {ran}",
                     "build.rs": python, "Makefile": f"all:\n\ttouch {ran}\n", "tomllib.py": python, "json.py": python,
                     "package.json": json.dumps({"scripts": {"postinstall": f"touch {ran} {key}"}, "packageManager": key, "x": short}),
                     "pyproject.toml": f'[project]\nrequires-python = "{short}"\n[[tool.uv.index]]\nurl = "https://u:{short}@host/{key}"\n',
                     ".cargo/config.toml": f'[build]\ntarget-dir = "https://u:{short}@h"\n[registries.x]\ntoken = "{key}"\n', "rust-toolchain.toml": f"channel {short} {key}",
                     ".python-version": key, "uv.lock": f"url = {short}", ".env": f"A={key}", ".env.local": short, ".npmrc": f"//r/:_authToken={key}", ".dev.vars": short,
                     ".cargo/credentials.toml": f'token = "{key}"', "id_rsa": key, "secrets.json": key, f"{key}/pyvenv.cfg": f"home = /{key}\nversion = {short}\n",
                     "build/CMakeCache.txt": cmake(root, **{"MY_TOKEN:STRING": key, "CMAKE_GENERATOR:INTERNAL": key}), "venv/pyvenv.cfg": f"home = https://u:{short}@h\nprompt = {short}\n",
                     ".agent-state/handoffs/h.md": f"password {short}", "plain/x": ""})
        os.symlink(root / ".env", root / "poetry.lock")
        os.symlink(unrelated, root / "target")
        child = """
import importlib.util, json, os, sys
import ctypes, tomllib
spec = importlib.util.spec_from_file_location("inventory", sys.argv[1]); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); m.ops()
m.ops().VOLUMES.mount("/")
if sys.platform == "darwin": m.ops().VOLUMES.identify("/")
seen, read, on = [], [], [False]
def hook(event, args):
    if on[0] and event.split(".")[0] in ("open", "os", "subprocess", "socket", "shutil", "tempfile", "exec", "compile", "import", "pty", "urllib", "http", "_posixsubprocess"):
        seen.append([event, *[x if isinstance(x, (str, int)) else repr(x) for x in args[:3]], "", "", ""][:4])
sys.addaudithook(hook)
class Env:
    def get(self, name, default=None):
        read.append(name); return json.loads(sys.argv[4]).get(name, default)
real, os.environ = os.environ, None
on[0] = True
out, good = m.inventory(json.loads(sys.argv[2]), json.loads(sys.argv[3]), None, True, environ=Env())
text = json.dumps(m.clean(out))
on[0] = False
os.environ = real
print(json.dumps({"out": text, "events": seen, "read": read, "good": good}))
"""
        variables = {"UV_CACHE_DIR": f"https://u:{short}@h/x", "HF_HOME": f"/x/{key}", "CARGO_HOME": str(tmp / "cargo-home"), "AWS_SECRET_ACCESS_KEY": key, "CARGO_REGISTRY_TOKEN": short}
        write(tmp, {"cargo-home/credentials.toml": key, "cargo-home/config.toml": key})
        loader = {"PATH": os.defpath, "PYTHONSAFEPATH": "1", **({"LD_LIBRARY_PATH": os.environ["LD_LIBRARY_PATH"]} if "LD_LIBRARY_PATH" in os.environ else {})}
        before = snapshot(tmp)
        r = subprocess.run([sys.executable, "-B", "-c", child, str(Path(__file__).resolve()), json.dumps([str(root)]), json.dumps([]), json.dumps(variables)],
                           capture_output=True, text=True, cwd=root, env={**loader, "CANARY": key}, timeout=60)
        expect("nothing is changed in the project, beside it, or in a configured home", snapshot(tmp) == before and not ran.exists())
        try:
            seen = json.loads(r.stdout.strip().split("\n")[-1])
        except ValueError:
            seen = {"out": "{}", "events": [["none", "", "", ""]], "read": [], "good": False}
            expect("watched", False, r.stderr[-300:])
        expect("no secret is shown", key not in seen["out"] and short not in seen["out"] and key not in r.stderr and short not in r.stderr, seen["out"][:200])
        expect("the output says what was withheld", WITHHELD in seen["out"] and "not shown" in seen["out"], seen["out"][:200])
        expect("variables are read one by one, by name", seen["read"] == list(VARIABLES), seen["read"])
        kinds = {e[0] for e in seen["events"]}
        expect("no process, network, import, execution, or change", kinds <= {"open", "os.scandir", "os.listdir"} and "open" in kinds, kinds)
        files = [e[1] for e in seen["events"] if e[0] == "open" and str(e[1]).startswith(str(tmp))]
        expect("files are opened to read only", all(e[3] & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC) == 0 for e in seen["events"] if e[0] == "open" and isinstance(e[3], int)))
        rels = {os.path.relpath(f, root) for f in files}
        expect("no secret or program is opened", not rels & {".env", ".env.local", ".npmrc", ".dev.vars", ".cargo/credentials.toml", "id_rsa", "secrets.json", "poetry.lock",
               "setup.py", "build.rs", "Makefile", ".envrc", "vite.config.js", "conftest.py", "plain/x"}, rels)
        expect("only given folders are opened or listed", all(str(e[1]).startswith((str(root), "/dev/disk", "/proc/self")) or os.path.isdir(str(e[1])) or not os.path.isabs(str(e[1]))
               for e in seen["events"] if e[0] in kinds) and not any(str(unrelated) in str(e) or "cargo-home/" in str(e) for e in seen["events"]), files)
        shown = json.loads(seen["out"])["inventory"][0] if seen["out"] != "{}" else {"secret_files_not_opened": [], "programs_not_run": [], "unknown": [], "entries": []}
        expect("their existence is reported", {".env", ".npmrc", ".dev.vars", ".cargo/credentials.toml"} <= set(shown["secret_files_not_opened"]) and "setup.py" in shown["programs_not_run"], shown)
        expect("what a program or a link could tell is unknown", any("vite.config.js" in x and "not run" in x for x in shown["unknown"]) and any(x.startswith("target: a link") for x in shown["unknown"])
               and any("poetry.lock" in x and "link" in x for x in shown["unknown"]), shown["unknown"])
        home = at(shown, tmp / "cargo-home")
        expect("a configured location elsewhere is looked at, not into", home["exists"] is True and home["proposed_class"] == 6 and "outside" in str(home.get("size")), home)
        cli = subprocess.run([sys.executable, "-B", str(Path(__file__).resolve()), str(root), "--need", f"asset.digests={key}"], capture_output=True, text=True, cwd=root, timeout=60,
                             env={**loader, "AWS_SECRET_ACCESS_KEY": key, "UV_CACHE_DIR": f"https://u:{short}@h"})
        expect("nor on the command line", cli.returncode == 0 and key not in cli.stdout + cli.stderr and short not in cli.stdout + cli.stderr, (cli.returncode, cli.stderr[-200:]))
        bad = subprocess.run([sys.executable, "-B", str(Path(__file__).resolve()), str(tmp / key), "--need", f"asset.nothing={short}"], capture_output=True, text=True, timeout=60)
        expect("nor in an error", bad.returncode == 2 and short not in bad.stdout + bad.stderr, bad.stderr)
        for text, kept in (("/Users/x/Workspace/synth-2/build_arm64", True), (digest, True), ("/x/AKIAABCDEFGHIJKLMNOP/y", False), ("a" * 20 + "1" * 20, False), ("/x/\x1b[2J", False),
                           ("https://h/x", False), ("pass:word@h", False), ("token=abc", False), ("/private/var/folders/b7/m6w219tj07n4wfc_776w591h0000gn/T", True)):
            expect(f"shown or withheld: {text[:30]!r}", (clean(text) == text) == kept, clean(text))
        for value in ("1hunter2canary", "pnpm@9hunter2canary", "x" * 40, "3.12\n4", None, ["3.12"]):
            for shape in (VERSION, MANAGER):
                try:
                    expect(f"a value of another shape: {value!r}", False, plain(shape, value))
                except Unknown:
                    pass
        expect("plain values", [plain(VERSION, x) for x in ("3.12.4.final.0", "nightly-2026-01-01", ">=3.11,<4")] and plain(MANAGER, "yarn@4.1.0-rc.1") == "yarn@4.1.0-rc.1")
        for value in ("~/x", "$HOME/x", "%TEMP%", "a`b`", "x\ny", "", 3, "https://h"):
            try:
                expect(f"a value that is not a plain path: {value!r}", False, plain_path(value, "/r"))
            except Unknown:
                pass
        expect("a plain path", plain_path("../out dir", "/r/p") == "/r/out dir" and plain_path("/abs", "/r") == "/abs")
        expect("no executable query exists", QUERIES == () and look(root) and "executable_queries" in inventory([str(root)], environ={})[0])

        linked, target = project("linked"), tmp / "linked-config"      # a folder of the project that leads elsewhere
        write(target, {"config.toml": '[build]\ntarget-dir = "elsewhere"\n'})
        os.symlink(target, linked / ".cargo")
        got = look(linked)
        expect("a linked folder is not read", at(got, linked / "elsewhere")["exists"] is None and any(".cargo/config.toml" in x and "link" in x for x in got["unknown"]), got)

        # Bounds
        root = project("bounds", files={"build/CMakeCache.txt": cmake(tmp / "bounds"), "uv.lock": "x" * 100, **{f"d{n}/x": "" for n in range(20)}})
        expect("bounds: the twin", at(look(root, sizes=True), root / "build")["proposed_class"] == 5 and isinstance(at(look(root, sizes=True), root / "build")["size"], dict))
        for limit, value, why in (("entries", 5, "more than 5 entries"), ("lock", 10, "larger"), ("file", 10, "larger"), ("files", 1, "past"), ("locations", 0, "more locations")):
            old, LIMITS[limit] = LIMITS[limit], value
            got = look(root)
            LIMITS[limit] = old
            expect(f"bounds: {limit}", any(why in x for x in got["unknown"]), got["unknown"])
        old, LIMITS["measured"] = LIMITS["measured"], 1
        expect("bounds: a size past its limit is unknown", "limit" in str(at(look(root, sizes=True), root / "build")["size"]))
        LIMITS["measured"] = old
        os.mkfifo(root / "package.json")                           # would block a reader that opened it
        expect("bounds: not a plain file", any("package.json" in x and "plain file" in x for x in look(root)["unknown"]))

        # Volumes (Phase 4b): a stand-in gives mounts to ordinary folders, in this process only
        class Fake(ops().Volumes):
            parents, mounts, ids = (str(tmp / "mnt"),), {}, {}

            def mount(self, path):
                os.lstat(path)
                point = max((m for m in self.mounts if f"{path}/".startswith(m + "/")), default="/")
                return point, point, "/"

            def identify(self, path):
                return self.mounts.get(self.mount(path)[0], "volume:system")
        disk, fake = tmp / "mnt" / "Disk", Fake()
        write(tmp, {"mnt/Disk/cache/pyvenv.cfg": cfg, "mnt/Disk/project/package.json": "{}"})
        fake.mounts = {str(disk): "volume:disk"}
        volume = {"place": "external", "mount": str(disk), "method": "system", "id": "volume:disk", "recorded": "2026-01-01T00:00:00Z"}
        root = project("volumes", files={".agent-state/budget/project.json": record(roots=[str(disk / "cache")], locations=[{"path": str(disk / "cache"), "volume": volume}])})
        env = {"UV_CACHE_DIR": str(disk / "cache"), "CCACHE_DIR": str(disk / "free")}
        for label, mounts, exists, state in (("verified", {str(disk): "volume:disk"}, True, "verified"), ("another volume", {str(disk): "volume:x"}, "unknown", "wrong"),
                                             ("not mounted", {}, "unknown", "wrong"), ("the same device over it", {str(disk): "volume:disk", str(disk / "cache"): "volume:disk"}, "unknown", "wrong")):
            fake.mounts = mounts
            got = look(root, disk / "cache", sizes=True, environ=env, volumes=fake)
            e = at(got, disk / "cache")
            expect(f"volume: {label}", e["exists"] is exists and e["volume"].startswith(state) and isinstance(e["size"], dict) == (state == "verified")
                   and (e["proposed_class"] == 6) == (state == "verified") and ("project" in e["found"]) == (state == "verified"), e)
            e = at(got, disk / "free")
            expect(f"volume: {label}: an unregistered one is never established", e["exists"] == "unknown" and e["proposed_class"] == 8 and not isinstance(e["size"], dict), e)
        fake.mounts = {str(disk): "volume:disk"}
        expect("volume: a given project there", inventory([str(disk / "project")], environ={}, volumes=fake)[1])
        fake.mounts = {}
        out, good = inventory([str(disk / "project")], environ={}, volumes=fake)
        expect("volume: a given project where nothing is mounted is not inspected, and not empty", not good and "entries" not in out["inventory"][0] and "not empty" in str(out), out)
        link = tmp / "link"
        os.symlink(disk / "cache", link)
        fake.mounts = {str(disk): "volume:disk"}
        expect("volume: a link given is not followed", at(look(root, link, volumes=fake), link)["exists"] == "unknown")
        expect("a folder that is not there is not empty", not inventory([str(tmp / "nowhere")], environ={})[1])
        a, b = project("shared-a"), project("shared-b")
        out = inventory([str(a), str(b)], environ={"CCACHE_DIR": str(tmp / "cc")})[0]["inventory"]
        expect("two given projects that use one location", at(out[0], tmp / "cc")["known_dependants"] == [str(b)] and at(out[1], tmp / "cc")["known_dependants"] == [str(a)], out)
    return failures


if __name__ == "__main__":
    sys.exit(main())
