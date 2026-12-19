#!/usr/bin/env python3
"""Compare a model's output with a reference, sample for sample.

    python3 scripts/grade.py reference.wav model.wav                  equal in every sample, or exit 1
    python3 scripts/grade.py reference.txt model.txt --tolerance 1    every sample within 1
    python3 scripts/grade.py --self-test

A WAV file is read with the standard library: PCM of 8, 16, 24 or 32 bits, any number of channels, compared as
integers. Any other file is text: whitespace-separated numbers, each column a channel, every line holding the same
number of them. A tolerance is an absolute difference per sample, fixed before the comparison is run and written down
with its reason; without one the comparison is sample-exact. Align the two files before grading, and record how.
Exit status 0 when the files agree, 1 when they differ, 2 on a usage error. Standard library only.
"""
import argparse
import array
import math
import sys
import wave


def read_wav(path):
    """A list of channels, each a list of integer samples, from a PCM WAV file."""
    with wave.open(path, "rb") as stream:
        if stream.getcomptype() != "NONE":
            raise ValueError("%s: a compressed WAV file is not read" % path)
        channels, width, frames = stream.getnchannels(), stream.getsampwidth(), stream.getnframes()
        data = stream.readframes(frames)
    if width not in (1, 2, 3, 4):
        raise ValueError("%s: %d bytes per sample is not read" % (path, width))
    if width in (2, 4) and array.array("h" if width == 2 else "i").itemsize == width:
        # whole frames only, in the native byte order; WAV is little-endian
        whole = len(data) // (width * channels) * width * channels
        block = array.array("h" if width == 2 else "i", data[:whole])
        if sys.byteorder == "big":
            block.byteswap()
        return [list(block[c::channels]) for c in range(channels)]
    out = [[] for _ in range(channels)]
    for frame in range(len(data) // (width * channels)):
        for c in range(channels):
            start = (frame * channels + c) * width
            if width == 1:
                out[c].append(data[start] - 128)             # 8-bit PCM is unsigned, centred on 128
            else:
                out[c].append(int.from_bytes(data[start:start + width], "little", signed=True))
    return out


def read_text(path):
    """A list of channels from a text file: each column a channel, of integers or of decimals."""
    with open(path, encoding="utf-8") as handle:
        rows = [line.split() for line in handle if line.strip()]
    if not rows:
        raise ValueError("%s: no samples" % path)
    if any(len(row) != len(rows[0]) for row in rows):
        raise ValueError("%s: every line must hold the same number of samples" % path)
    out = []
    for column in zip(*rows):
        try:
            out.append([int(token) for token in column])
        except ValueError:
            try:
                out.append([float(token) for token in column])
            except ValueError:
                raise ValueError("%s: a sample is an integer or a decimal number" % path) from None
    return out


def load(path):
    """A WAV file by its first four bytes, and any other file as text."""
    with open(path, "rb") as handle:
        riff = handle.read(4) == b"RIFF"
    return read_wav(path) if riff else read_text(path)


def grade(reference, model, tolerance=0):
    """What differs between two lists of channels. `ok` is True only when samples were compared, every one agrees
    within the tolerance, and the two have the same length in every channel. The first difference is the earliest
    sample, and in it the lowest channel."""
    if len(reference) != len(model):
        raise ValueError("%d channels in the reference and %d in the model" % (len(reference), len(model)))
    if not reference:
        raise ValueError("no channels to compare")
    if tolerance < 0:
        raise ValueError("a tolerance is 0 or more")
    channels = len(reference)
    common = min(len(c) for c in reference + model)
    out = {"ok": False, "channels": channels, "compared": common * channels, "differing": 0, "tolerance": tolerance,
           "lengths": [(len(r), len(m)) for r, m in zip(reference, model)], "first": None, "largest": 0.0,
           "largest_at": None, "absolute": 0.0, "error_energy": 0.0, "reference_energy": 0.0}
    for i in range(common):
        for c in range(channels):
            expected, got = reference[c][i], model[c][i]
            gap = expected - got
            apart = abs(gap)
            out["absolute"] += apart
            out["error_energy"] += float(gap) * float(gap)
            out["reference_energy"] += float(expected) * float(expected)
            if not apart <= tolerance:                 # a value that is not a number is a difference
                out["differing"] += 1
                if out["first"] is None:
                    out["first"] = (c, i, expected, got)
            if apart > out["largest"]:
                out["largest"], out["largest_at"] = apart, (c, i)
    same_length = all(len(r) == len(m) for r, m in zip(reference, model))
    out["ok"] = out["compared"] > 0 and out["differing"] == 0 and same_length
    return out


def describe(out):
    """The report of one grade, one line at a time; the last line is PASS or FAIL."""
    lengths = ", ".join("%d against %d" % pair for pair in out["lengths"])
    lines = ["channels %d; samples compared %d; length of the reference against the model, per channel: %s"
             % (out["channels"], out["compared"], lengths),
             "differing samples %d of %d; tolerance %g" % (out["differing"], out["compared"], out["tolerance"])]
    if out["compared"]:
        if not out["reference_energy"]:
            level = "undefined, the reference is silent"
        elif not out["error_energy"]:
            level = "none: the compared samples are equal"
        else:
            level = "%.1f dB" % (10 * math.log10(out["error_energy"] / out["reference_energy"]))
        lines.append("mean absolute error %g; error against the reference's level %s"
                     % (out["absolute"] / out["compared"], level))
    for c, (r, m) in enumerate(out["lengths"]):
        if r != m:
            lines.append("lengths differ: channel %d has %d samples in the reference and %d in the model" % (c, r, m))
            break
    if out["first"] is not None:
        c, i, expected, got = out["first"]
        lines.append("first difference: channel %d, sample %d: reference %s, model %s" % (c, i, expected, got))
        lines.append("largest absolute difference %g at channel %d, sample %d"
                     % (out["largest"], out["largest_at"][0], out["largest_at"][1]))
    lines.append("PASS" if out["ok"] else "FAIL")
    return lines


def refuses(action):
    """True when action raises ValueError, which is what a malformed input must do."""
    try:
        action()
    except ValueError:
        return True
    return False


def self_test():
    """The comparison against cases worked out by hand. Files are written to a temporary directory."""
    import contextlib
    import io
    import os
    import tempfile

    same = [[1, -2, 3], [4, 5, -6]]
    if not grade(same, [[1, -2, 3], [4, 5, -6]])["ok"]:
        raise RuntimeError("equal channels pass")
    out = grade(same, [[1, -2, 3], [4, 5, -32768]])
    if out["ok"] or out["differing"] != 1 or out["first"] != (1, 2, -6, -32768) \
            or out["largest"] != 32762 or out["largest_at"] != (1, 2):
        raise RuntimeError("one differing sample is found, with its place and size")
    if grade(same, [[1, 0, 3], [4, 0, -6]])["first"] != (0, 1, -2, 0):
        raise RuntimeError("the first difference is the earliest sample, and in it the lowest channel")
    # a tolerance of 1 passes a difference of 1 and fails one of 2; none passes only equality
    target = [[10, 10], [10, 10]]
    if not grade([[10, 9], [11, 10]], target, 1)["ok"] or grade([[10, 8], [11, 10]], target, 1)["ok"] \
            or grade([[10, 9], [11, 10]], target)["ok"]:
        raise RuntimeError("a tolerance admits a difference within it and nothing more")
    if not grade([[10.0]], [[10.25]], 0.5)["ok"] or grade([[10.0]], [[10.75]], 0.5)["ok"]:
        raise RuntimeError("a fractional tolerance is compared as given")
    # a difference in length fails where every compared sample agrees
    out = grade(same, [[1, -2], [4, 5, -6]])
    if out["ok"] or out["differing"] != 0 or out["compared"] != 4 or out["lengths"][0] != (3, 2):
        raise RuntimeError("a model shorter than its reference fails")
    if grade([[]], [[]])["ok"] or not refuses(lambda: grade(same, [[1, 2, 3]])) \
            or not refuses(lambda: grade(same, same, -1)) or not refuses(lambda: grade([], [])):
        raise RuntimeError("nothing compared, unequal channel counts and a negative tolerance do not pass")
    # a value that is not a number is a difference, on either side
    if grade([[0.0]], [[float("nan")]])["ok"] or grade([[float("nan")]], [[0.0]])["ok"]:
        raise RuntimeError("a value that is not a number is a difference")
    # the report
    report = describe(out)
    if report[-1] != "FAIL" or not any(line.startswith("lengths differ: channel 0 has 3 samples") for line in report):
        raise RuntimeError("the report names a difference in length")
    report = describe(grade(same, [[1, -2, 3], [4, 5, -32768]]))
    if report[-1] != "FAIL" or "reference -6, model -32768" not in report[3] or "32762 at channel 1, sample 2" not in report[4]:
        raise RuntimeError("the report names the first and the largest difference")
    report = describe(grade(same, same))
    if report[-1] != "PASS" or any("difference" in line for line in report):
        raise RuntimeError("a passing report states no difference")
    if not any("undefined" in line for line in describe(grade([[0, 0]], [[1, -1]]))):
        raise RuntimeError("the level of an error against a silent reference is undefined")
    if "0.0 dB" not in describe(grade([[1.0, -1.0]], [[0.0, 0.0]]))[2]:
        raise RuntimeError("an error equal to the reference is 0 dB")

    def wav_bytes(channels, width, frames, rate=48000):
        buffer = io.BytesIO()
        with wave.open(buffer, "wb") as stream:
            stream.setnchannels(channels)
            stream.setsampwidth(width)
            stream.setframerate(rate)
            stream.writeframes(frames)
        return buffer.getvalue()

    with tempfile.TemporaryDirectory() as folder:
        def write(name, data):
            path = os.path.join(folder, name)
            with open(path, "wb") as handle:
                handle.write(data)
            return path

        numbers = write("a.txt", b"1 2\n3 4\n5 -6\n")
        if load(numbers) != [[1, 3, 5], [2, 4, -6]]:
            raise RuntimeError("each column of a text file is a channel")
        decimals = write("b.txt", b"0.5\n-1.25\n")
        mixed = write("m.txt", b"1 2.5\n3 -4\n")
        if load(decimals) != [[0.5, -1.25]] or load(write("c.txt", b"7\n")) != [[7]] or mixed and load(mixed) != [[1, 3], [2.5, -4.0]]:
            raise RuntimeError("a text file holds integers or decimals, by column, one sample to a line")
        for data in (b"1 2\n3\n", b"1 x\n", b"\n \n"):
            if not refuses(lambda data=data: load(write("bad.txt", data))):
                raise RuntimeError("a ragged, a non-numeric and an empty text file are refused: %r" % data)
        # a WAV file is known by its first bytes, not by its name
        if load(write("t.wav", b"1 2 3\n")) != [[1], [2], [3]]:
            raise RuntimeError("a file that is not RIFF is text, whatever its name")
        stereo = wav_bytes(2, 2, array.array("h", [-32768, 2, 1, -2, 32767, 0]).tobytes())
        if load(write("s.wav", stereo)) != [[-32768, 1, 32767], [2, -2, 0]]:
            raise RuntimeError("16-bit stereo: alternating channels, negative values signed")
        narrow = wav_bytes(1, 1, bytes((200, 0, 255)))
        if load(write("n.wav", narrow)) != [[72, -128, 127]]:
            raise RuntimeError("8-bit PCM is unsigned")
        wide = wav_bytes(1, 3, b"\xff\xff\xff\xff\xff\x7f\x00\x00\x80")
        if load(write("w.wav", wide)) != [[-1, 8388607, -8388608]]:
            raise RuntimeError("24-bit PCM, three bytes little-endian, signed")
        deepest = wav_bytes(1, 4, (-5).to_bytes(4, "little", signed=True) + (7).to_bytes(4, "little", signed=True))
        if load(write("d.wav", deepest)) != [[-5, 7]]:
            raise RuntimeError("32-bit PCM")
        # the command: 0 when the files agree, 1 when they differ, 2 when a file cannot be read or the use is wrong
        one = write("c.txt", b"8\n")
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            codes = [main([numbers, numbers]), main([one, decimals]), main([numbers, write("gone.txt", b"1\n") + "x"]),
                     main([numbers, write("h.wav", b"RIFF....WAVEjunk")]), main([numbers, numbers, "--tolerance", "-1"]),
                     main([numbers, one])]
            try:
                main([numbers])
            except SystemExit as stop:
                codes.append(stop.code)
            else:
                codes.append(None)
        if codes != [0, 1, 2, 2, 2, 2, 2]:
            raise RuntimeError("exit statuses 0, 1 and 2 as documented: %r" % codes)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="grade.py", allow_abbrev=False,
                                     description="Compare a model's output with a reference, sample for sample.")
    parser.add_argument("reference", nargs="?")
    parser.add_argument("model", nargs="?")
    parser.add_argument("--tolerance", type=float, default=0.0,
                        help="an absolute difference per sample that does not count as a difference; fix it first")
    parser.add_argument("--self-test", action="store_true", help="check the comparison and exit")
    args = parser.parse_args(argv)
    if args.self_test:
        self_test()
        print("grade: self-test passed")
        return 0
    if not args.reference or not args.model:
        parser.error("name the reference file and the model's file, or choose --self-test")
    try:
        report = grade(load(args.reference), load(args.model), args.tolerance)
    except (ValueError, OSError, EOFError, wave.Error) as problem:
        print("grade: %s" % problem)
        return 2
    for line in describe(report):
        print(line)
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
