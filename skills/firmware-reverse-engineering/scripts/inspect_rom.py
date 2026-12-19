"""Read-only metadata for one authorized regular file; not a format detector."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import tempfile

DEFAULT_CAP = 25_000_000


def inspect(path, max_bytes=DEFAULT_CAP):
    if max_bytes <= 0:
        raise ValueError("byte cap must be positive")
    path = Path(path)
    if not stat.S_ISREG(path.lstat().st_mode):
        raise ValueError("input must be a regular file, not a link or directory")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    fd = os.open(path, flags)
    with os.fdopen(fd, "rb") as stream:
        original = os.fstat(stream.fileno())
        if not stat.S_ISREG(original.st_mode):
            raise ValueError("input must be a regular file")
        if original.st_size > max_bytes:
            raise ValueError("file exceeds byte cap")
        digest = hashlib.sha256()
        count = 0
        while True:
            block = stream.read(min(65536, max_bytes - count + 1))
            if not block:
                break
            count += len(block)
            if count > max_bytes:
                raise ValueError("file grew past byte cap")
            digest.update(block)
        final = os.fstat(stream.fileno())
        if count != original.st_size or (final.st_size, final.st_mtime_ns, final.st_ctime_ns) != (
            original.st_size, original.st_mtime_ns, original.st_ctime_ns
        ):
            raise ValueError("input changed while reading")
    return {
        "bytes": count,
        "sha256": digest.hexdigest(),
        "word_width_remainders": {str(width): count % width for width in (1, 2, 3, 4, 5, 6, 8)},
    }


def self_test():
    def require(condition, message):
        if not condition:
            raise RuntimeError(message)

    def rejected(path, cap):
        try:
            inspect(path, cap)
        except (OSError, ValueError):
            return True
        return False

    with tempfile.TemporaryDirectory(prefix="rom-metadata-test-") as temp:
        path = Path(temp) / "original-fixture.bin"
        raw = bytes(range(31))
        path.write_bytes(raw)
        expected = hashlib.sha256(raw).hexdigest()
        got = inspect(path, 31)
        require(got["bytes"] == 31 and got["sha256"] == expected, "digest or size")
        require(got["word_width_remainders"]["3"] == 1, "packing remainder")
        require(rejected(path, 30), "cap must reject")
        require(rejected(path, 0), "zero cap must reject")
        require(rejected(Path(temp), 31), "directory must reject")
        require(rejected(Path(temp) / "absent.bin", 31), "missing file must reject")
        link = Path(temp) / "alias.bin"
        try:
            link.symlink_to(path)
        except (OSError, NotImplementedError):
            print("symlink fixture unavailable on this platform")
        else:
            require(rejected(link, 31), "symlink must reject")
        require(path.read_bytes() == raw, "source changed")
        empty = Path(temp) / "empty.bin"
        empty.touch()
        require(inspect(empty, 1)["bytes"] == 0, "empty input")
    print("self-test: passed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", nargs="?")
    parser.add_argument("--max-bytes", type=int, default=DEFAULT_CAP)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test and not args.file:
        self_test()
        return 0
    if not args.file or args.self_test:
        parser.error("choose a local file or --self-test")
    try:
        print(json.dumps(inspect(args.file, args.max_bytes), indent=2))
    except (OSError, ValueError) as exc:
        print(f"inspection refused: {type(exc).__name__}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
