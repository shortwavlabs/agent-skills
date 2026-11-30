#!/usr/bin/env python3
# Generated from skills/workspace-housekeeping/scripts/artifact_ops.py (sha256 fdb33ad06b28a211318c140f88df122ab33131906907cc40ed32a80ecc267732). Do not edit this copy: change the source and regenerate.
"""Measure, count and search artifacts without overclaiming, and remove one run-owned scratch directory.

    artifact_ops.py measure PATH...                         allocated and logical bytes of the union of the paths
    artifact_ops.py count MANIFEST [--root DIR]             entries, paths, objects, digests and bytes, kept apart
    artifact_ops.py references TARGET... --root DIR... --control FILE:TOKEN...
    artifact_ops.py unreferenced MANIFEST... --candidate PATH...
    artifact_ops.py absence --control "CMD" -- CMD...       an empty search is absence only if the search can succeed
    artifact_ops.py --self-test
Exit: 0 established; 1 a finding (referenced, or a refusal); 2 UNKNOWN. All of these only read.

Every figure names what it counts. `measure` counts each inode once over all paths (hard links, overlapping paths) and
follows no symlink; anything unreadable, and a named path that does not exist, makes the result UNKNOWN, never smaller. The allocated sum is an upper bound on
what deletion frees: copy-on-write clones share blocks and are counted once per clone, snapshots keep blocks, and
compression changes both. Only a change in the volume's free space measures recovery, and other writers share it.

`references` and `unreferenced` say "not found" only for the stated scope, when every part of it was inspected and each
known-positive control was found by the same search. Digests match at any abbreviation of 7 characters or more.

remove_scratch() is the only code here that deletes. It removes one directory that a run created and marked, under its
expected base, with the recorded device and inode, not in use, not protected; it follows no symlink, crosses no device or mount,
changes no permission, suppresses no error, stops at the first failure and reports the partial state. Callers hold the
owner's authorization; this function does not check it. Standard library only.
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import importlib.util
import io
import json
import os
import re
import shlex
import stat
import struct
import subprocess
import sys
import tempfile
import time
import unicodedata
import uuid
from pathlib import Path

sys.dont_write_bytecode = True

HERE = Path(__file__).resolve().parent
MARKER = ".run-scratch.json"
MAX_SEARCH = 64 * 1024 * 1024                         # larger files are reported as uninspected, never skipped silently
PACKED = (b"\x1f\x8b", b"PK\x03\x04", b"\xfd7zXZ", b"\x28\xb5\x2f\xfd", b"BZh", b"7z\xbc\xaf")
HEX = re.compile(r"(?<![0-9a-f])[0-9a-f]{7,64}(?![0-9a-f])")


class Unmeasurable(Exception):
    """A required measurement could not be obtained: the result is unknown."""


class NotWithin(Unmeasurable):
    """What `within` refused, or could not be asked about: known not to be measurable, not merely unread."""


def measure(paths, max_entries: int | None = None, max_seconds: float | None = None, within=None, exclude=(), also: set | None = None) -> dict:
    """Allocated and logical bytes of the union of the paths, each inode once. Raises Unmeasurable, never guesses, also past a limit
    (asked before each entry is taken from a folder; it interrupts no system call) or at an entry that `within`, when given, refuses.
    A path that does not exist occupies nothing; an entry that vanishes during the walk is counted as vanished. `exclude`: directories
    left out, by name and by identity, since one can have several names. `also`: inodes counted elsewhere before; `new` is what is not among them."""
    t0, seen, names, left_out = time.monotonic(), set(), {os.path.abspath(x) for x in exclude}, set()
    out = {"allocated": 0, "logical": 0, "entries": 0, "vanished": 0, **({} if also is None else {"new": 0})}
    for x in names:
        try:
            st = os.lstat(x)
        except OSError as e:
            raise Unmeasurable(f"{x}: {e.strerror}") from None
        left_out.add((st.st_dev, st.st_ino))

    def excluded(path, st) -> bool:
        return bool(names) and (os.fspath(path) in names or (st.st_dev, st.st_ino) in left_out)

    def bounded() -> None:
        if (max_entries is not None and out["entries"] + out["vanished"] >= max_entries) or (max_seconds is not None and time.monotonic() - t0 > max_seconds):
            raise Unmeasurable("past the entry or time limit")

    def allowed(path) -> None:
        try:
            if within is None or within(path):
                return
        except OSError:                                             # never taken for a folder that vanished
            pass
        raise NotWithin("something that is not to be measured, or cannot be asked about, is inside")

    def add(path, st) -> bool:
        allowed(path)
        out["entries"] += 1
        if not hasattr(st, "st_blocks"):
            raise Unmeasurable("this platform does not report allocated blocks")
        if (st.st_dev, st.st_ino) in seen:
            return False
        seen.add((st.st_dev, st.st_ino))
        out["allocated"] += st.st_blocks * 512
        out["logical"] += st.st_size
        if also is not None and (st.st_dev, st.st_ino) not in also:
            also.add((st.st_dev, st.st_ino))
            out["new"] += st.st_blocks * 512
        return True

    for root in paths:
        bounded()
        try:
            st = os.lstat(root)
        except FileNotFoundError:
            continue
        except OSError as e:
            raise Unmeasurable(f"{root}: {e.strerror}") from None
        if excluded(root, st):
            continue
        add(root, st)
        stack = [os.fspath(root)] if stat.S_ISDIR(st.st_mode) else []
        while stack:
            top = stack.pop()
            try:
                allowed(top)
                with os.scandir(top) as it:
                    for entry in it:
                        bounded()
                        try:
                            st = os.lstat(entry.path)
                        except FileNotFoundError:
                            out["vanished"] += 1
                            continue
                        except OSError as e:
                            raise Unmeasurable(f"{entry.path}: {e.strerror}") from None
                        if not excluded(entry.path, st) and add(entry.path, st) and stat.S_ISDIR(st.st_mode):
                            stack.append(entry.path)
            except FileNotFoundError:
                out["vanished"] += 1
            except OSError as e:
                raise Unmeasurable(f"{top}: {e.strerror}") from None
    out["objects"] = len(seen)
    out["seconds"] = time.monotonic() - t0
    return out


def existing(path) -> Path:
    """The path, or its nearest existing ancestor."""
    p = Path(os.path.abspath(path))
    while not os.path.lexists(p) and p != p.parent:
        p = p.parent
    return p


def free_bytes(path) -> int:
    """Bytes available to this user on the path's volume. Raises Unmeasurable."""
    try:
        s = os.statvfs(existing(path))
    except (OSError, AttributeError) as e:
        raise Unmeasurable(f"free space of {path}: {e}") from None
    return s.f_bavail * s.f_frsize


def volume(path) -> int:
    try:
        return os.stat(existing(path)).st_dev
    except OSError as e:
        raise Unmeasurable(f"volume of {path}: {e.strerror}") from None


# --- volumes ------------------------------------------------------------------------------------------------------

VOLUME_MARKER = ".volume-identity"
NOTES: list[str] = []                                              # what the self-test observed on this platform


class VolumeUnavailable(Unmeasurable):
    """A location whose volume is absent, wrong or unverifiable. Unknown is not empty."""

    def __init__(self, path, state: str, why: str):
        super().__init__(f"{path}: its volume is {state}: {why}")
        self.state = state


def mount_entry(fdinfo: str, mountinfo: str) -> tuple[str, str, str, str]:
    """(mount ID, mount point, the part of its filesystem it shows, source) of an open path, from Linux's fdinfo and mountinfo.
    Raises ValueError unless the table has exactly one entry for that mount."""
    ident = re.findall(r"^mnt_id:\s*([0-9]+)\s*$", fdinfo, re.M)
    found = [[half.split(" ") for half in x.split(" - ", 1)] for x in mountinfo.split("\n") if x.split(" ", 1)[0] in ident]
    if len(ident) != 1 or len(found) != 1:
        raise ValueError("the mount table does not say which mount it is on")

    def plain(x: str) -> str:
        return re.sub(r"\\([0-7]{3})", lambda m: chr(int(m.group(1), 8)), x)
    left, right = found[0]
    return ident[0], plain(left[4]), plain(left[3]), right[1]


class Volumes:
    """How filesystems and mounts are told apart: read-only system calls. The self-tests stand in for it, in their own process; no
    option, variable or file selects another."""
    parents = ("/Volumes", "/media", "/run/media", "/mnt")          # where volumes are mounted by convention

    def mount(self, path, follow: bool = True) -> tuple[str, str, str]:
        """(which mount, its mount point, the part of its filesystem it shows) an existing path really leads into, as the system
        resolves it; of a symlink itself without `follow`. Not a comparison of device numbers: a directory mounted again elsewhere has the number of its filesystem.
        Raises Unmeasurable where the platform does not say exactly that."""
        try:
            if sys.platform == "darwin":
                point = os.fsdecode(self._attribute(path, 0x00001000, 0 if follow else 1))      # FSOPT_NOFOLLOW
                return point, point, "/"
            if sys.platform.startswith("linux"):
                return self._entry(path, 0 if follow else os.O_NOFOLLOW)[:3]
        except (OSError, ValueError, AttributeError, IndexError) as e:
            raise Unmeasurable(f"where {path} is mounted cannot be established: {e}") from None
        raise Unmeasurable("this platform's mounts are not supported")

    def identify(self, path) -> str:
        """The identifier the system gives the filesystem that holds the path. Raises Unmeasurable when it gives none, or not
        exactly one. A device number is not one: it is reused, and volumes of one group share it."""
        try:
            found = self._darwin(path) if sys.platform == "darwin" else self._linux(path) if sys.platform.startswith("linux") else None
        except (OSError, ValueError, AttributeError, IndexError) as e:
            raise Unmeasurable(f"the identity of the volume of {path} cannot be read: {e}") from None
        if not found or not found.strip("0-"):
            raise Unmeasurable(f"the system gives no single identifier for the volume of {path}")
        return "volume:" + found.lower()

    @staticmethod
    def _attribute(path, which: int, options: int = 0) -> bytes:
        """getattrlist(2) of one volume attribute, ATTR_VOL_MOUNTPOINT (a string) or ATTR_VOL_UUID: it only reads."""
        import ctypes
        libc, buf = ctypes.CDLL(None, use_errno=True), ctypes.create_string_buffer(4096)
        want = struct.pack("=HHIIIII", 5, 0, 0, 0x80000000 | which, 0, 0, 0)
        if libc.getattrlist(os.fsencode(path), want, buf, ctypes.c_size_t(4096), ctypes.c_uint32(options)) != 0:
            raise OSError(ctypes.get_errno(), os.strerror(ctypes.get_errno()))
        size, at, length = struct.unpack_from("=IiI", buf.raw)
        out = buf.raw[4:size] if which == 0x00040000 else buf.raw[4 + at:4 + at + length].rstrip(b"\0")
        if not 12 < size < 4096 or not out:
            raise ValueError("the system gave no such attribute")
        return out

    def _darwin(self, path) -> str:
        return str(uuid.UUID(bytes=self._attribute(path, 0x00040000)))

    @staticmethod
    def _entry(path, flags: int = 0) -> tuple[str, str, str, str]:
        """mount_entry of the mount that resolving the path really reached: never the longest matching name, which a mount over
        one of its folders, or a second one on the same point, makes wrong."""
        fd = os.open(path, os.O_PATH | os.O_CLOEXEC | flags)
        try:
            for last in (False, True):                              # older kernels can skip an entry while others change
                try:
                    return mount_entry(Path(f"/proc/self/fdinfo/{fd}").read_text(), Path("/proc/self/mountinfo").read_text(
                        encoding="utf-8", errors="surrogateescape"))
                except ValueError:
                    if last:
                        raise
        finally:
            os.close(fd)

    @classmethod
    def _linux(cls, path) -> str | None:
        """ioctl FS_IOC_GETFSUUID on the open directory (it only reads); on kernels and filesystems without it, the one name
        in /dev/disk/by-uuid of the device that the mount table gives for the path."""
        import fcntl
        fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
        try:
            buf = bytearray(17)
            fcntl.ioctl(fd, 0x80111500, buf, True)
            return str(uuid.UUID(bytes=bytes(buf[1:17]))) if buf[0] == 16 else bytes(buf[1:1 + buf[0]]).hex()
        except OSError:
            return cls._by_uuid(path)
        finally:
            os.close(fd)

    @classmethod
    def _by_uuid(cls, path) -> str | None:
        source = cls._entry(path)[3]
        names = [n for n in os.listdir("/dev/disk/by-uuid") if source.startswith("/dev/")
                 and os.path.realpath(f"/dev/disk/by-uuid/{n}") == os.path.realpath(source)]
        return names[0] if len(names) == 1 else None


VOLUMES = Volumes()


def anchor(path) -> str:
    """The nearest existing directory at or above the path."""
    p = existing(path)
    return os.fspath(p if p.is_dir() else p.parent)


def same_volume(a, b, volumes: Volumes) -> bool:
    """Whether two existing paths are in one mount now, with nothing mounted in between."""
    return volumes.mount(a) == volumes.mount(b)


def boundary(path, volumes: Volumes) -> bool:
    """Whether a filesystem is mounted exactly here."""
    return volumes.mount(path)[1] == path


def unmounted_folder(path, home, volumes: Volumes) -> bool:
    """Whether a path lies where volumes are mounted by convention, with nothing mounted on the way to it (unless the home
    checkout itself lives there)."""
    for parent in volumes.parents:
        if not os.fspath(path).startswith(parent + "/"):
            continue
        first = os.path.join(parent, os.fspath(path)[len(parent) + 1:].split("/")[0])
        if home == first or home.startswith(first + "/"):
            return False
        point = volumes.mount(anchor(path))[1]
        return not (point == parent or point.startswith(parent + "/"))
    return False


def volume_state(path, home, rec: dict | None, volumes: Volumes | None = None, ino: int | None = None) -> tuple[str, str]:
    """(verified, absent, wrong or unverifiable; why) for a registered location, or a path in it, exactly as it was registered:
    where it leads now is no evidence for it. Only verified allows anything. `rec` is what was recorded at registration; without
    it the registration predates identities."""
    volumes, home = volumes or VOLUMES, os.path.realpath(home)
    path = os.path.abspath(path)
    try:
        if os.path.realpath(path) != path:
            return ("wrong", "its path now passes through a symlink") if rec else \
                ("unverifiable", "its path passes through a symlink, and no identity was recorded: register it again")
        if rec is None:
            inside = path == home or path.startswith(home + os.sep)
            if unmounted_folder(path, home, volumes):
                return "unverifiable", "it lies where volumes are mounted, nothing is mounted there, and no identity was recorded"
            if not same_volume(anchor(path), home, volumes):
                return "unverifiable", "it is on another volume, and no identity was recorded: register it again"
            if not inside and not os.path.lexists(path):
                return "unverifiable", "it is not there, and was registered without an identity: register it again"
            if not inside and ino is not None and os.lstat(path).st_ino != ino:
                return "unverifiable", "another directory has its path, and no identity was recorded: register it again"
            return "verified", "local"
        if rec["place"] == "local":
            return ("verified", "local") if same_volume(anchor(path), home, volumes) else \
                ("wrong", "a local location now leads to another volume")
        mount = rec["mount"]
        if not os.path.lexists(mount):
            return "absent", "its mount point is not there"
        if os.path.realpath(mount) != mount or not os.path.isdir(mount) or not boundary(mount, volumes):
            return "wrong", "an ordinary folder stands at its mount point: the volume is not mounted"
        at, held = anchor(path), volumes.mount(mount)
        if volumes.mount(at) != held:
            return "wrong", "another filesystem is mounted inside it" if path.startswith(mount.rstrip("/") + "/") else \
                "it is not under its recorded mount point"
        if held[2] != rec.get("root", "/"):
            return "wrong", "another part of its filesystem is mounted there"
        if rec["method"] == "marker":
            st = os.lstat(rec["marker"])
            if not stat.S_ISREG(st.st_mode) or volumes.mount(rec["marker"]) != held or st.st_size > 200:
                return "unverifiable", "its marker is not a plain file on that volume"
            found = Path(rec["marker"]).read_text(encoding="utf-8").strip()
        else:
            found = volumes.identify(at)
        return ("verified", rec["method"]) if found == rec["id"] else ("wrong", "another volume is mounted there")
    except (OSError, ValueError, KeyError, Unmeasurable) as e:
        return "unverifiable", str(e)


def volume_record(path, home, volumes: Volumes | None = None, marker: bool = False) -> dict:
    """What to record when an existing directory is registered. Raises VolumeUnavailable. With `marker` (the owner approved it
    here) a volume without an identifier gets a random one in a file, which counts only with the mount boundary. `root`: which
    part of its filesystem is mounted there, where that is not all of it."""
    volumes, path, home = volumes or VOLUMES, os.path.realpath(path), os.path.realpath(home)
    try:
        if unmounted_folder(path, home, volumes):
            raise VolumeUnavailable(path, "wrong", "an ordinary folder where volumes are mounted, with nothing mounted there")
        if same_volume(path, home, volumes):
            return {"place": "local"}
        _, mount, root = volumes.mount(path)
        out = {"place": "external", "mount": mount, "method": "system", **({"root": root} if root != "/" else {})}
        try:
            return {**out, "id": volumes.identify(path)}
        except Unmeasurable as e:
            if not marker:
                raise VolumeUnavailable(path, "unverifiable", f"{e}; a marker file needs the owner's approval") from None
        token, where = "marker:" + uuid.uuid4().hex, os.path.join(path, VOLUME_MARKER)
        with open(where, "x", encoding="utf-8") as f:
            f.write(token + "\n")
        return {**out, "method": "marker", "id": token, "marker": where}
    except VolumeUnavailable:
        raise
    except (OSError, Unmeasurable) as e:
        raise VolumeUnavailable(path, "unverifiable", str(e)) from None


# --- counting -----------------------------------------------------------------------------------------------------

class Incomplete(Exception):
    """A manifest could not be enumerated completely."""


def manifest_entries(path: Path) -> list[tuple[str, str | None]]:
    """[(path, sha256 or None)] from `DIGEST  PATH` lines, plain paths, or a JSON list of paths or {path, sha256}.
    A `# entries: N` line (or {"entries": N, "files": [...]}) must match. Anything unparsable raises Incomplete."""
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        raise Incomplete(f"{path}: unreadable ({e.__class__.__name__})") from None
    declared, out = None, []
    if text.lstrip().startswith(("[", "{")):
        try:
            data = json.loads(text)
        except ValueError:
            raise Incomplete(f"{path}: not valid JSON") from None
        if isinstance(data, dict):
            declared, data = data.get("entries"), data.get("files")
        if not isinstance(data, list):
            raise Incomplete(f"{path}: no list of files")
        for item in data:
            name = item if isinstance(item, str) else item.get("path") if isinstance(item, dict) else None
            if not isinstance(name, str) or not name:
                raise Incomplete(f"{path}: an entry has no path")
            out.append((name, item.get("sha256") if isinstance(item, dict) else None))
    else:
        for line in text.splitlines():
            m = re.fullmatch(r"#\s*entries:\s*(\d+)\s*", line)
            if m:
                declared = int(m.group(1))
            elif line.strip() and not line.startswith("#"):
                m = re.fullmatch(r"([0-9a-f]{64})[ \t]+\*?(.+)", line)
                out.append((m.group(2), m.group(1)) if m else (line, None))
    if declared is not None and declared != len(out):
        raise Incomplete(f"{path}: declares {declared} entries, {len(out)} enumerated")
    return out


def count(entries, root: Path) -> dict:
    """What a manifest's entries are, each under its own name: an entry is not a file, a path is not an object."""
    paths = {os.path.normpath(p) for p, _ in entries}
    objects, missing, unreadable, logical, allocated = set(), 0, 0, 0, 0
    for p in paths:
        try:
            st = os.lstat(root / p)
        except FileNotFoundError:
            missing += 1
            continue
        except OSError:
            unreadable += 1
            continue
        if (st.st_dev, st.st_ino) not in objects:
            objects.add((st.st_dev, st.st_ino))
            logical += st.st_size
            allocated += getattr(st, "st_blocks", 0) * 512
    return {"entries": len(entries), "unique_paths": len(paths), "unique_objects_present": len(objects),
            "unique_digests_listed": len({d for _, d in entries if d}), "entries_without_digest":
            sum(1 for _, d in entries if not d), "missing_paths": missing, "unreadable_paths": unreadable,
            "logical_bytes_present": logical, "allocated_bytes_present": allocated,
            "recoverable_bytes": "unknown (only a measured change in free space establishes it)"}


# --- absence ------------------------------------------------------------------------------------------------------

def _matches(target: str, text: str) -> bool:
    if re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", target):
        return any(target.startswith(t) for t in HEX.findall(text.lower()))
    forms = {target, target.replace("/", "\\/"), target.replace("/", "\\"), target.replace("/", "\\\\")}
    return any(f in text for f in forms)


def names(text: str, rel: str, full: str, whole: bool = False) -> bool:
    """Whether a text names a path, as written from its project or in full, or something in it; `whole`: that path itself. One rule for the inventory
    and for cleanup. "build" alone is a word, `build` or build/ a path. Too much rather than too little: another case or normalization is the same
    path, and the end of a longer one too. Not seen: another name of it (a link, a variable)."""
    stop = r"(?![\w-])(?!\.\w)"                                     # not the beginning of a longer name
    end, bare = (rf"(?:/{stop}|(?!/){stop})" if whole else stop), rf"(?:/{stop if whole else ''}|(?=[`\"']))"
    forms = [re.escape(x) + end for x in (re.sub("^/private/", "/", full), re.sub("^/(?:Users|home)/[^/]+/", "~/", full))]
    if re.search("[^./]", rel):                                     # not the project itself, or what is above it
        forms.append(r"(?<![\w.-])(?:\./)?" + re.escape(rel) + (end if re.search(r"[\d_./-]", rel) else bare))
    text, pattern = (unicodedata.normalize("NFC", x) for x in (text, "|".join(forms)))
    return re.search(pattern, text, re.IGNORECASE) is not None


def references(targets, roots, controls) -> dict:
    """{"status": {target: referenced|not-found|unknown}, ...}. Not-found holds for the stated roots only, and only when
    every entry was inspected and every (file, token) control was found by this same scan."""
    found = {t: [] for t in targets}
    pending = {(os.path.abspath(f), tok) for f, tok in controls}
    why, files = [], 0
    for root in roots:
        if not os.path.isdir(root):
            why.append(f"{root} is not a readable directory")
            continue
        for top, dirs, names in os.walk(root, onerror=lambda e: why.append(f"{e.filename}: {e.strerror}")):
            for name in names + [d for d in dirs if os.path.islink(os.path.join(top, d))]:
                p = os.path.join(top, name)
                try:
                    st = os.lstat(p)
                    if stat.S_ISLNK(st.st_mode):
                        data = os.fsencode(os.readlink(p))
                    elif not stat.S_ISREG(st.st_mode):
                        why.append(f"{p}: not a regular file")
                        continue
                    elif st.st_size > MAX_SEARCH:
                        why.append(f"{p}: larger than the search limit")
                        continue
                    else:
                        with open(p, "rb") as f:
                            data = f.read()
                except OSError as e:
                    why.append(f"{p}: {e.strerror}")
                    continue
                if data.startswith(PACKED):
                    why.append(f"{p}: compressed, contents not inspected")
                    continue
                files += 1
                text = data.decode("latin-1")
                for t in targets:
                    if _matches(t, text):
                        found[t].append(p)
                pending -= {(f, tok) for f, tok in pending if f == os.path.abspath(p) and _matches(tok, text)}
    if not controls:
        why.append("no known-positive control was given")
    why += [f"control not found: {tok!r} in {f}" for f, tok in sorted(pending)]
    return {"status": {t: "referenced" if found[t] else "unknown" if why else "not-found" for t in targets},
            "found_in": {t: f for t, f in found.items() if f}, "scope": [str(r) for r in roots],
            "files_inspected": files, "unestablished": why}


def unreferenced(candidates, manifests) -> dict:
    """{path: referenced|unreferenced|unknown}: unreferenced only when every manifest was enumerated completely."""
    listed, why = set(), []
    for m in manifests:
        try:
            listed |= {os.path.normpath(p) for p, _ in manifest_entries(Path(m))}
        except Incomplete as e:
            why.append(str(e))
    if not manifests:
        why.append("no manifest was given")
    return {"status": {c: "referenced" if os.path.normpath(c) in listed else "unknown" if why else "unreferenced"
                       for c in candidates}, "unestablished": why}


def absence(argv, control) -> tuple[str, str]:
    """present | absent | unknown for an external search. An empty result means absence only when the same tool just
    found a known positive; a missing tool or an error exit is unknown."""
    def go(cmd):
        try:
            return subprocess.run(cmd, capture_output=True, timeout=120).returncode
        except (OSError, subprocess.SubprocessError) as e:
            return f"{cmd[0]}: {e.__class__.__name__}"
    result = go(argv)
    if result == 0:
        return "present", "the search matched"
    if result != 1:
        return "unknown", f"the search did not run correctly ({result})"
    known = go(control)
    return ("absent", "no match; the known positive was found") if known == 0 else \
        ("unknown", f"the known-positive control failed ({known})")


# --- the one deletion path ----------------------------------------------------------------------------------------

def in_use(path) -> tuple[bool, str]:
    """(clear, report) from path_in_use.py, which must lie beside this file. UNKNOWN is not clear."""
    script = HERE / "path_in_use.py"
    if not script.exists():
        return False, "path_in_use.py is not available: UNKNOWN"
    spec = importlib.util.spec_from_file_location("artifact_ops_path_in_use", script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    verdict, lines, _ = module.check(str(path))
    return verdict == module.CLEAR, lines[-1] if lines else "no report"


def scratch_problems(path: Path, base: Path, ident: str, dev: int, ino: int, protect=(), use=in_use,
                     resuming: bool = False) -> list[str]:
    """Why this directory may not be removed as that run's scratch; empty when every check passed. `resuming`: a record
    says an earlier removal of this very directory was interrupted, so it may be empty and have lost its marker."""
    out = []
    try:
        st = os.lstat(path)
    except OSError as e:
        return [f"{path}: {e.strerror}"]
    if not stat.S_ISDIR(st.st_mode):
        return [f"{path} is not a directory (or is a symlink)"]
    if os.path.realpath(path) != os.path.join(os.path.realpath(base), path.name) or path.is_symlink():
        out.append(f"{path} is not directly under {base}")
    if (st.st_dev, st.st_ino) != (dev, ino):
        out.append("its device and inode are not the recorded ones: another directory now has this path")
    try:
        marker = json.loads((path / MARKER).read_text(encoding="utf-8"))
        if not isinstance(marker, dict) or marker.get("id") != ident:
            out.append("its marker names another workspace")
    except FileNotFoundError:
        if not resuming or out or os.listdir(path):      # interrupted just before its rmdir: emptied, and the same inode
            out.append("it has no marker: not established as run-owned scratch")
    except (OSError, ValueError) as e:
        out.append(f"its marker cannot be read ({e.__class__.__name__}): not established as run-owned scratch")
    real = os.path.realpath(path)
    for p in protect:
        q = os.path.realpath(p)
        if q == real or q.startswith(real + os.sep) or real.startswith(q + os.sep):
            out.append(f"a record references {p}")
    if not out:
        clear, report = use(path)
        if not clear:
            out.append(f"not established as unused: {report}")
    return out


def remove_scratch(path: Path, base: Path, ident: str, dev: int, ino: int, protect=(), use=in_use,
                   resuming: bool = False, volumes: Volumes | None = None) -> dict:
    """Removes it, or says exactly why not and what is left. Never raises for a filesystem refusal, never continues
    after one: the caller must treat anything but "removed" as a failure and stop what depends on it."""
    problems, volumes = scratch_problems(path, base, ident, dev, ino, protect, use, resuming), volumes or VOLUMES
    try:
        held = volumes.mount(base)
        if not problems and volumes.mount(path) != held:
            problems = ["something is mounted over it"]
    except (OSError, Unmeasurable) as e:
        problems = problems or [str(e)]
    if problems:
        return {"status": "refused", "problems": problems, "removed_entries": 0}
    try:
        before = free_bytes(base)
    except Unmeasurable:
        before = None
    done = 0

    def clear(top: str) -> None:
        nonlocal done
        with os.scandir(top) as it:
            entries = sorted(it, key=lambda e: e.name)              # the marker is kept for last, so a resume can verify it
        for entry in entries:
            if top == os.fspath(path) and entry.name == MARKER:
                continue
            st = os.lstat(entry.path)
            if st.st_dev != dev:
                raise OSError(f"{entry.path} is on another device")
            if stat.S_ISDIR(st.st_mode):
                if volumes.mount(entry.path) != held:               # also a directory of this same device, mounted here
                    raise OSError(f"{entry.path}: something is mounted there")
                clear(entry.path)
                os.rmdir(entry.path)
            else:
                os.unlink(entry.path)
            done += 1

    try:
        clear(os.fspath(path))
        if os.path.lexists(path / MARKER):
            os.unlink(path / MARKER)
        os.rmdir(path)
    except (OSError, Unmeasurable) as e:
        return {"status": "partial", "problems": [str(e)], "removed_entries": done}
    if os.path.lexists(path):
        return {"status": "partial", "problems": [f"{path} still exists after removal"], "removed_entries": done}
    try:
        after = free_bytes(base)
    except Unmeasurable:
        after = None
    return {"status": "removed", "problems": [], "removed_entries": done + 2, "free_before": before,
            "free_after": after, "note": "the free-space change includes every other writer on the volume"}


# --- command line -------------------------------------------------------------------------------------------------

def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv == ["--self-test"]:
        failures = self_test()
        for f in failures:
            print("FAIL:", f)
        for n in NOTES:
            print("NOTE:", n)
        print("artifact_ops self-test: " + ("PASS" if not failures else f"{len(failures)} FAILED"))
        return 1 if failures else 0
    command = []
    if "--" in argv:
        i = argv.index("--")
        argv, command = argv[:i], argv[i + 1:]
    ap = argparse.ArgumentParser(prog="artifact_ops.py", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("measure").add_argument("paths", nargs="+")
    c = sub.add_parser("count")
    c.add_argument("manifest")
    c.add_argument("--root", default=".")
    r = sub.add_parser("references")
    r.add_argument("targets", nargs="+")
    r.add_argument("--root", action="append", required=True)
    r.add_argument("--control", action="append", default=[], help="FILE:TOKEN, a known positive in the searched scope")
    u = sub.add_parser("unreferenced")
    u.add_argument("manifests", nargs="+")
    u.add_argument("--candidate", action="append", required=True)
    sub.add_parser("absence").add_argument("--control", required=True)
    a = ap.parse_args(argv)
    try:
        if a.cmd == "measure":
            gone = [x for x in a.paths if not os.path.lexists(x)]
            if gone:
                raise Unmeasurable(f"{', '.join(gone)}: not there: it may be empty, or on a volume that is not mounted")
            print(json.dumps(measure(a.paths)))
            return 0
        if a.cmd == "count":
            print(json.dumps(count(manifest_entries(Path(a.manifest)), Path(a.root)), indent=1))
            return 0
        if a.cmd == "absence":
            status, why = absence(command, shlex.split(a.control)) if command else ("unknown", "no command after --")
            print(f"{status}: {why}")
            return {"absent": 0, "present": 1, "unknown": 2}[status]
        out = references(a.targets, a.root, [tuple(x.split(":", 1)) for x in a.control if ":" in x]) \
            if a.cmd == "references" else unreferenced(a.candidate, a.manifests)
        print(json.dumps(out, indent=1))
        states = set(out["status"].values())
        return 2 if "unknown" in states else 1 if "referenced" in states else 0
    except (Unmeasurable, Incomplete) as e:
        print(f"UNKNOWN: {e}", file=sys.stderr)
        return 2


# --- self-test ----------------------------------------------------------------------------------------------------

def self_test() -> list[str]:
    """Explicit checks, not assert, so it also runs under python -O. Temporary directories only, under 2 MiB."""
    failures: list[str] = []

    def expect(label: str, condition: bool, detail="") -> None:
        if not condition:
            failures.append(f"{label}{': ' + str(detail) if detail != '' else ''}")

    def unknown(label: str, fn) -> None:
        try:
            failures.append(f"{label}: gave {fn()} instead of unknown")
        except (Unmeasurable, Incomplete):
            pass

    root_user = hasattr(os, "geteuid") and os.geteuid() == 0
    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp)
        # Volumes, real: the platform's own query, on whatever is mounted here; it only reads. The states of a volume are tested
        # with a stand-in in resource-budgeting, which acts on them.
        r, home = os.path.realpath(t), f"{os.path.realpath(t)}/home"
        os.mkdir(home)
        try:
            here = VOLUMES.identify(r)
            expect("the identity is stable and the same from inside", VOLUMES.identify(home) == here == VOLUMES.identify(r), here)
            seen = "an identifier"
        except Unmeasurable as e:
            here, seen = None, f"no identifier ({e})"
        expect("a real local location", volume_state(home, r, volume_record(home, r)) == ("verified", "local"))
        there = VOLUMES.mount(r)
        expect("the mount is the same from inside, and known at its point", VOLUMES.mount(home) == there == VOLUMES.mount(there[1]) and boundary(there[1], VOLUMES)
               and not boundary(home, VOLUMES), there)
        unknown("where nothing is", lambda: VOLUMES.mount(r + "/nowhere"))
        os.symlink("/dev", r + "/to-dev")                           # another mount: the link itself is in this one
        expect("a symlink's own mount", VOLUMES.mount(r + "/to-dev", False) == there != VOLUMES.mount(r + "/to-dev") == VOLUMES.mount("/dev"), VOLUMES.mount(r + "/to-dev"))
        os.unlink(r + "/to-dev")
        platform, sys.platform = sys.platform, "other"
        try:
            got = volume_state(home, r, {"place": "local"})
        finally:
            sys.platform = platform
        expect("a platform whose mounts are not known", got[0] == "unverifiable" and "not supported" in got[1], got)
        # Linux's table as text, so that it is tested everywhere. 41 and 57 have one device number, and so do 41 and 58.
        table = "22 1 8:1 / / rw shared:1 - ext4 /dev/sda1 rw\n41 22 8:17 / /mnt/Disk rw - ext4 /dev/sdb1 rw\n" \
            "57 41 8:17 /old /mnt/Disk/cache rw - ext4 /dev/sdb1 rw\n58 41 8:17 / /mnt/Disk rw - ext4 /dev/sdb1 rw\n" \
            "59 22 0:9 / /mnt/a\\040b rw - tmpfs tmpfs rw\n"
        for ident, want in (("41", ("41", "/mnt/Disk", "/", "/dev/sdb1")), ("57", ("57", "/mnt/Disk/cache", "/old", "/dev/sdb1")),
                            ("58", ("58", "/mnt/Disk", "/", "/dev/sdb1")), ("59", ("59", "/mnt/a b", "/", "tmpfs"))):
            expect(f"mount {ident}", mount_entry(f"pos:\t0\nmnt_id:\t{ident}\n", table) == want, want)
        for label, ident, text in (("unlisted", "mnt_id:\t99", table), ("not said", "pos:\t0", table), ("listed twice", "mnt_id:\t41", table * 2),
                                   ("malformed", "mnt_id:\t60", "60 22 8:1 /\n"), ("no table", "mnt_id:\t41", "")):
            try:
                expect(f"a mount that is {label}", False, mount_entry(ident, text))
            except ValueError:
                pass
        points = ["/", "/System/Volumes/Preboot", "/System/Volumes/VM"]
        if os.path.exists("/proc/self/mountinfo"):
            points = [x.split()[4] for x in Path("/proc/self/mountinfo").read_text(errors="replace").splitlines()][:60]
        good = blind = agreed = part = unread = passed = 0
        for point in dict.fromkeys(points):
            try:
                if not os.path.isdir(point) or same_volume(point, r, VOLUMES) or not boundary(point, VOLUMES):
                    passed += 1
                    continue
                real = volume_record(point, home)
            except VolumeUnavailable as e:
                expect(f"{point}: refused, not guessed", e.state == "unverifiable", e)
                blind += 1
                continue
            except (OSError, Unmeasurable):                         # counted, never silent
                unread += 1
                continue
            part += "root" in real
            good += 1
            if sys.platform.startswith("linux"):                    # two independent sources, where both answer
                with contextlib.suppress(OSError, ValueError):
                    other = VOLUMES._by_uuid(point)
                    expect(f"{point}: both sources agree", not other or len(other) != 36 or real["id"] == f"volume:{other}", (real, other))
                    agreed += bool(other) and real["id"] == f"volume:{other}".lower()
            expect(f"{point}: a real other volume", volume_state(point, home, real)[0] == "verified", volume_state(point, home, real))
            expect(f"{point}: with another identity", volume_state(point, home, {**real, "id": "volume:0"})[0] == "wrong")
            expect(f"{point}: another part of it", volume_state(point, home, {**real, "root": "/other"})[0] == "wrong")
        NOTES.append(f"volume identity on {sys.platform}: the temporary folder has {seen}; {good} other mounts identified "
                     f"({part} of only a part of their filesystem), {blind} refused for want of an identifier, {unread} "
                     f"whose mount or folder could not be read, {passed} not a readable folder, hidden or this one" + (f", {agreed} agree with /dev/disk/by-uuid" if agreed else ""))
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            codes = main(["measure", r + "/nowhere"]), main(["measure", home])
        expect("a missing path is not 0 bytes on the command line", codes == (2, 0), codes)

        # Accounting: hard links and overlaps once, sparse files by allocation, unreadable unknown, missing is nothing.
        d = t / "d"
        d.mkdir()
        (d / "a").write_bytes(os.urandom(200_000))
        one = measure([d / "a"])
        os.link(d / "a", d / "b")
        both = measure([d])
        expect("hard link counted once", both["allocated"] < 2 * one["allocated"] and both["entries"] == 3, (one, both))
        expect("overlapping paths counted once", measure([d, d / "a", d])["allocated"] == both["allocated"])
        for x in ("in", "in/deep"):                                 # left out, by name and by identity; counted before, or not
            (d / x).mkdir()
            os.link(d / "a", d / x / "l")
        (d / "in" / "own").write_bytes(os.urandom(100_000))
        expect("what is excluded is not entered", measure([d], exclude=[d / "in"])["entries"] == 3 and measure([d / "in"], exclude=[d / "in"])["entries"] == 0)
        expect("what is excluded in it is", measure([d / "in"], exclude=[d / "in" / "deep"])["entries"] == 3)
        here_, real_lstat = os.lstat(d / "in"), os.lstat
        os.lstat = lambda p, *a, **k: here_ if os.fspath(p) == os.fspath(d / "in" / "deep") else real_lstat(p, *a, **k)
        try:
            expect("nor under another name", measure([d / "in" / "deep"], exclude=[d / "in"])["entries"] == 0)
        finally:
            os.lstat = real_lstat
        unknown("what cannot be excluded", lambda: measure([d], exclude=[d / "nowhere"]))
        also: set = set()
        first, then = measure([d / "a"], also=also), measure([d / "in"], also=also)
        expect("new, and counted before", first["new"] == first["allocated"] and then["allocated"] - then["new"] == one["allocated"] and "new" not in one, (first, then))
        for x in ("in/deep/l", "in/l", "in/own"):
            (d / x).unlink()
        (d / "in" / "deep").rmdir()
        (d / "in").rmdir()
        with open(d / "sparse", "wb") as f:
            f.truncate(50_000_000)
        m = measure([d / "sparse"])
        expect("sparse file: logical is not allocated", m["logical"] == 50_000_000 and m["allocated"] < 1_000_000, m)
        os.symlink(t, d / "loop")
        expect("symlinks are not followed", measure([d])["entries"] == 5, measure([d]))
        expect("a missing path occupies nothing", measure([t / "none"])["allocated"] == 0)
        shut = d / "shut"
        shut.mkdir()
        (shut / "f").write_bytes(b"x" * 1000)
        os.chmod(shut, 0)
        if not root_user:
            unknown("unreadable directory", lambda: measure([d]))
        os.chmod(shut, 0o700)
        expect("free space is positive", free_bytes(t / "not" / "yet") > 0)
        real_statvfs = os.statvfs

        def failing(_):
            raise OSError("simulated")
        os.statvfs = failing
        try:
            unknown("free space that cannot be read", lambda: free_bytes(t))
        finally:
            os.statvfs = real_statvfs

        # Counting: entries, paths, objects and digests differ, and are named.
        dig = hashlib.sha256(b"x").hexdigest()
        man = t / "m.txt"
        man.write_text(f"# entries: 4\n{dig}  a\n{dig}  ./a\n{dig}  b\n{dig}  gone\n")
        c = count(manifest_entries(man), d)
        expect("four kinds of count", (c["entries"], c["unique_paths"], c["unique_objects_present"],
                                       c["unique_digests_listed"], c["missing_paths"]) == (4, 3, 1, 1, 1), c)
        man.write_text(f"# entries: 5\n{dig}  a\n")
        unknown("incomplete enumeration", lambda: manifest_entries(man))
        man.write_text('{"entries": 1, "files": [{"sha256": "x"}]}')
        unknown("an entry without a path", lambda: manifest_entries(man))
        man.write_text("a\nb\n")
        short = t / "short.txt"
        short.write_text("# entries: 9\na\n")
        expect("complete manifests establish unreferenced",
               unreferenced(["a", "z"], [man])["status"] == {"a": "referenced", "z": "unreferenced"})
        expect("an incomplete manifest does not", unreferenced(["a", "z"], [man, short])["status"]["z"] == "unknown")
        expect("no manifest does not", unreferenced(["z"], [])["status"]["z"] == "unknown")

        # Absence: bounded, controlled, and unknown whenever the search could not have seen it.
        s = t / "s"
        s.mkdir()
        full = hashlib.sha256(b"cited").hexdigest()
        (s / "notes.md").write_text(f"uses `{full[:12]}` and out/kept.raw and CONTROL-1\n")
        other = hashlib.sha256(b"uncited").hexdigest()
        ctl = [(str(s / "notes.md"), "CONTROL-1")]
        r = references([full, other, "out/kept.raw", "out/gone.raw"], [s], ctl)
        expect("abbreviated digest found", r["status"] == {full: "referenced", other: "not-found",
               "out/kept.raw": "referenced", "out/gone.raw": "not-found"}, r)
        for text, rel, whole in (("in `ws/take-1/f`", "ws/take-1", False), ("ws/take-1.", "ws/take-1", False), ("**ws/take-1**", "ws/take-1", False), ("[x](./WS/Take-1)", "ws/take-1", False),
                                 ("at /private/tmp/p/ws/take-1", "ws/take-1", False), ("at /tmp/p/ws/take-1/f", "", False), ("~/p/ws/take-1", "", False), ("`build`", "build", False), ("build/x", "build", False),
                                 ("../w/f", "../w", False), ("cafe\u0301/x", "caf\u00e9", False), ("keep ws/.", "ws", True), ("`ws`", "ws", True), ("ws/*", "ws", True), ("/tmp/p/ws/take-1", "", True)):
            expect(f"a text names a path: {text}", names(text, rel, "/private/tmp/p/ws/take-1" if "~" not in text else "/home/x/p/ws/take-1", whole))
        for text, rel, whole in (("ws/take-10/f", "ws/take-1", False), ("ws/take-1.bak", "ws/take-1", False), ("ws/take-1-b", "ws/take-1", False), ("xws/take-1", "ws/take-1", False), ("the build", "build", False),
                                 ("see ./x and ..", ".", False), ("ws/take-1", "ws", True), ("ws/.x", "ws", True), ("ws", "ws", True), ("/tmp/p/ws/take-1/f", "", True)):
            expect(f"a text does not name a path: {text}", not names(text, rel, "/private/tmp/p/ws/take-1", whole))
        expect("no control, no absence", references([other], [s], [])["status"][other] == "unknown")
        expect("failed control, no absence",
               references([other], [s], [(str(s / "notes.md"), "CONTROL-2")])["status"][other] == "unknown")
        expect("missing root, no absence", references([other], [s, t / "nowhere"], ctl)["status"][other] == "unknown")
        (s / "old.gz").write_bytes(b"\x1f\x8b" + b"0" * 20)
        expect("uninspected contents, no absence", references([other], [s], ctl)["status"][other] == "unknown")
        expect("a match still counts", references([full], [s], ctl)["status"][full] == "referenced")
        py = sys.executable
        found, none = [py, "-c", "raise SystemExit(0)"], [py, "-c", "raise SystemExit(1)"]
        expect("search: absent", absence(none, found)[0] == "absent")
        expect("search: present", absence(found, found)[0] == "present")
        expect("search: unavailable command", absence(["/no/such/grep"], found)[0] == "unknown")
        expect("search: error exit", absence([py, "-c", "raise SystemExit(2)"], found)[0] == "unknown")
        expect("search: control failed", absence(none, none)[0] == "unknown")
        expect("search: control unavailable", absence(none, ["/no/such/grep"])[0] == "unknown")

        # The deletion path: identity, protection and use checked first; failures reported, never continued past.
        base = t / "scratch"
        base.mkdir()
        free = lambda p: (True, "CLEAR")  # noqa: E731

        def make(name: str, ident: str | None = None):
            p = base / name
            (p / "work" / "deep").mkdir(parents=True)
            (p / "work" / "deep" / "f").write_text("x")
            (p / MARKER).write_text(json.dumps({"id": ident or name}))
            st = os.lstat(p)
            return p, st.st_dev, st.st_ino

        p, dev, ino = make("w1")
        outside = t / "outside.txt"
        outside.write_text("keep")
        os.symlink(outside, p / "work" / "link")
        os.symlink(t / "d", p / "work" / "dirlink")
        for label, args in [("wrong id", (p, base, "w2", dev, ino)), ("wrong inode", (p, base, "w1", dev, ino + 1)),
                            ("wrong base", (p, t, "w1", dev, ino))]:
            got = remove_scratch(*args, use=free)
            expect(label + " refused", got["status"] == "refused" and p.exists(), got)
        got = remove_scratch(p, base, "w1", dev, ino, protect=[p / "work" / "deep" / "f"], use=free)
        expect("referenced artifact refused", got["status"] == "refused" and "references" in got["problems"][0], got)
        got = remove_scratch(p, base, "w1", dev, ino, use=lambda q: (False, "UNKNOWN"))
        expect("unknown use refused", got["status"] == "refused" and p.exists(), got)
        unmarked = base / "unmarked"
        unmarked.mkdir()
        st = os.lstat(unmarked)
        expect("unmarked directory refused", remove_scratch(unmarked, base, "unmarked", st.st_dev, st.st_ino,
               use=free)["status"] == "refused" and unmarked.exists())
        os.symlink(p, base / "alias")
        expect("symlinked directory refused", remove_scratch(base / "alias", base, "w1", dev, ino,
               use=free)["status"] == "refused" and p.exists())
        got = remove_scratch(p, base, "w1", dev, ino, use=free)
        expect("removed and verified", got["status"] == "removed" and not os.path.lexists(p), got)
        expect("symlink targets untouched", outside.read_text() == "keep" and (d / "a").exists())
        if not root_user:
            p, dev, ino = make("w3")
            os.chmod(p / "work" / "deep", 0o500)                         # a read-only directory: unlink must fail
            (p / "work" / "later").write_text("not reached")
            got = remove_scratch(p, base, "w3", dev, ino, use=free)
            expect("read-only directory fails safely", got["status"] == "partial" and
                   (p / "work" / "deep" / "f").exists() and (p / MARKER).exists() and got["problems"], got)
            expect("nothing after the failure was removed", (p / "work" / "later").exists())
            expect("no permission was changed", stat.S_IMODE(os.lstat(p / "work" / "deep").st_mode) == 0o500)
            os.chmod(p / "work" / "deep", 0o700)
            expect("an interrupted removal can be resumed", remove_scratch(p, base, "w3", dev, ino,
                   use=free)["status"] == "removed")
        p, dev, ino = make("w6")
        over = Volumes()                                            # something of this same device is mounted on it, or in it
        for at, state in ((p, "refused"), (p / "work" / "deep", "partial"), (None, "removed")):
            over.mount = lambda q, at=f"{at}/": ("2", at, "/") if f"{os.fspath(q)}/".startswith(at) else ("1", "/", "/")
            got = remove_scratch(p, base, "w6", dev, ino, use=free, volumes=over)
            expect(f"nothing under a mount is removed: {state}", got["status"] == state and (p / "work/deep/f").exists() == (at is not None), got)
        p, dev, ino = make("w4")
        real_rmdir = os.rmdir

        def stuck(target, *args, **kw):
            if os.fspath(target) == os.fspath(p):
                raise OSError("simulated interruption")
            return real_rmdir(target, *args, **kw)
        os.rmdir = stuck
        try:
            got = remove_scratch(p, base, "w4", dev, ino, use=free)
        finally:
            os.rmdir = real_rmdir
        expect("interrupted between the marker and the directory", got["status"] == "partial" and p.exists() and not os.listdir(p), got)
        again = lambda **kw: remove_scratch(p, base, "w4", kw.pop("dev", dev), kw.pop("ino", ino), use=free, **kw)["status"]  # noqa: E731
        (p / "new").write_text("appeared since")
        expect("an unmarked directory that holds something is refused", again(resuming=True) == "refused" and (p / "new").exists())
        (p / "new").unlink()
        expect("nor another directory", again(resuming=True, ino=ino + 1) == "refused" and p.exists())
        expect("nor without a recorded interruption", again() == "refused" and p.exists())
        expect("the recorded, emptied directory can be finished", again(resuming=True) == "removed")
        p, dev, ino = make("w5")
        expect("an encompassing reference is refused", remove_scratch(p, base, "w5", dev, ino, protect=[base], use=free)["status"] == "refused")
        clear, report = in_use(d) if (HERE / "path_in_use.py").exists() else (False, "UNKNOWN")
        expect("in-use check reports a verdict", "CLEAR" in report or "IN USE" in report or "UNKNOWN" in report, report)
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            codes = [main(["unreferenced", str(short), "--candidate", "z"]),
                     main(["unreferenced", str(man), "--candidate", "z"]),
                     main(["absence", "--control", "true", "--", "/no/such/grep"]), main(["count", str(short)])]
        expect("exit codes: unknown, established, unknown, unknown", codes == [2, 0, 2, 2], codes)
    return failures


if __name__ == "__main__":
    if sys.platform not in ("darwin", "linux"):
        print(f"NOTE: unsupported and untested on {sys.platform}", file=sys.stderr)
    sys.exit(main())
