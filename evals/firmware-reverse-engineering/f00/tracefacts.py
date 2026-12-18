"""Facts about one run, from its trace alone.

Both sides use this: freeze.py on the reference interpreter's trace, analyze.py on the emulator's. It sees frames
(the instructions between two writes of DAC) and their events, ("R" | "W", address or special-register name); which
machine produced them is not its concern. Standard library only.
"""
from collections import Counter

WARM = 8                        # the first frames are left out of the steady-state facts


def facts(frames, n_d):
    counts = [f["count"] for f in frames]
    n = len(frames)
    warm = min(WARM, n)
    io = Counter()
    reads, writes = {}, {}
    for i, f in enumerate(frames):
        for kind, where in f["events"]:
            if isinstance(where, str):
                io[kind + " " + where] += 1
            else:
                (reads if kind == "R" else writes).setdefault(where, []).append(i)
    state = []
    for addr in sorted(set(reads) & set(writes)):
        both = 0
        for i in range(warm, n):
            ev = [tuple(e) for e in frames[i]["events"]]
            r = ev.index(("R", addr)) if ("R", addr) in ev else -1
            w = ev.index(("W", addr)) if ("W", addr) in ev else -1
            if 0 <= r < w:
                both += 1
        if n > warm and both == n - warm:
            state.append(addr)
    delays, last = set(), {}
    for i, f in enumerate(frames):
        for kind, where in f["events"]:
            if not isinstance(where, int):
                continue
            if kind == "W":
                last[where] = i
            elif i >= warm and where in last:
                delays.add((where, i - last[where]))
    rewrite = {}
    for addr, seen in sorted(writes.items()):
        gaps = sorted(set(b - a for a, b in zip(seen, seen[1:]) if b >= warm))
        if gaps:
            rewrite[addr] = gaps
    patterns = Counter(tuple(kind + " " + (where if isinstance(where, str) else "mem")
                             for kind, where in f["events"]) for f in frames[warm:])
    rom = 0x10000 - n_d
    return {
        "frames": n,
        "first_count": counts[:1],
        "steady_counts": sorted(set(counts[warm:])),
        "count_runs": runs(counts, warm),
        "io": dict(sorted(io.items())),
        "memory_read": sorted(reads),
        "memory_write": sorted(writes),
        "rom_read": [a for a in sorted(reads) if a >= rom],
        "state": state,
        "delays": sorted(delays),
        "rewrite_gaps": rewrite,
        "steady_patterns": [[list(p), c] for p, c in patterns.most_common(4)],
    }


def runs(counts, warm):
    """For each instruction count: how many frames have it, the first such frame, and its distinct gaps."""
    out = {}
    for value in sorted(set(counts)):
        places = [i for i, c in enumerate(counts) if c == value]
        out[str(value)] = [len(places), places[0], sorted(set(b - a for a, b in zip(places, places[1:]) if b >= warm))]
    return out


def self_test():
    def frame(count, *events):
        return {"count": count, "events": [list(e) for e in events]}

    trace = [frame(10, ("R", "FRAME"), ("R", 256), ("W", 256), ("W", "DAC")) for _ in range(12)]
    f = facts(trace, 0)
    if f["state"] != [256] or f["steady_counts"] != [10] or f["io"] != {"R FRAME": 12, "W DAC": 12}:
        raise RuntimeError("a state word read then written")
    # an eight-word ring: each frame reads the place four frames back, which no frame of its own writes
    trace = [frame(9, ("R", 512 + (i + 4) % 8), ("W", 512 + i % 8), ("W", "DAC")) for i in range(24)]
    f = facts(trace, 0)
    if f["state"] != [] or f["delays"] != [(a, 4) for a in range(512, 520)] or any(g != [8] for g in f["rewrite_gaps"].values()):
        raise RuntimeError("a tap four frames behind a circular write")
    # with one word of data ROM only 0xFFFF is ROM; with none, nothing is
    if facts([frame(5, ("R", 65535))] * 3, 1)["rom_read"] != [65535] or facts([frame(5, ("R", 65535))] * 3, 0)["rom_read"] != []:
        raise RuntimeError("what counts as data ROM depends on its size")
    print("tracefacts: self-test passed")


if __name__ == "__main__":
    self_test()
