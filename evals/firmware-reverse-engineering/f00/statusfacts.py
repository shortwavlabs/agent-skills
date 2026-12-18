"""Facts about the status register and the accumulator's range, from a status trace alone.

Both sides use this: freeze_b.py on the reference interpreter's trace, analyze.py on the emulator's. A frame may
carry a status trace, a list of events [kind, pc, ...]:

  ["W SR", pc, value]   an instruction whose destination is the status register wrote the five bits `value`
  ["R SR", pc, [sa, c, z, n, v]]   an instruction read the status register; each entry is the address of the last
                                   instruction after which that flag had a different value, or -1 from reset
  ["LIMIT", pc]         an accumulation was limited to +-(1 - 2^-15) because SA is 1; V was set
  ["WRAP", pc]          an accumulation was reduced modulo 2^40 because SA is 0; V was set
  ["SAT", pc, 1|0]      the SAT instruction ran; 1 when it changed the accumulator (and set V)
  ["V", pc]             V went from 0 to 1 in any other way: a 16-bit ADD, SUB, ASL or NEG

`at_output` is [accumulator, status] as they were just before each write of DAC. A frame without a status trace
(for one frozen before status was recorded) contributes nothing. Which machine produced a trace is not its concern.
Standard library only.
"""
from collections import Counter

FLAGS = ("SA", "C", "Z", "N", "V")
KINDS = ("W SR", "R SR", "LIMIT", "WRAP", "SAT", "V")


def facts(frames, at_output=()):
    writes, reads, limits, wraps, sats, vs, sources = Counter(), Counter(), Counter(), Counter(), Counter(), Counter(), {}
    written = []
    for i, frame in enumerate(frames):
        here = False
        for event in frame.get("status", []):
            kind, pc = event[0], event[1]
            if kind == "W SR":
                writes[(pc, event[2] & 31)] += 1
                here = True
            elif kind == "R SR":
                reads[pc] += 1
                sources.setdefault(pc, set()).add(tuple(event[2]))
            elif kind == "LIMIT":
                limits[pc] += 1
            elif kind == "WRAP":
                wraps[pc] += 1
            elif kind == "SAT":
                sats[(pc, int(bool(event[2])))] += 1
            elif kind == "V":
                vs[pc] += 1
        if here:
            written.append(i)
    at = Counter(pair[1] for pair in at_output)
    return {
        "sr_writes": [[pc, value, n] for (pc, value), n in sorted(writes.items())],
        "sr_reads": [[pc, n] for pc, n in sorted(reads.items())],
        "flag_sources": [[pc, sorted(sources[pc])] for pc in sorted(sources)],
        "limits": [[pc, n] for pc, n in sorted(limits.items())],
        "wraps": [[pc, n] for pc, n in sorted(wraps.items())],
        "sat": [[pc, changed, n] for (pc, changed), n in sorted(sats.items())],
        "v_set": [[pc, n] for pc, n in sorted(vs.items())],
        "sr_write_frames": written[:12],
        "sr_write_count": len(written),
        "sr_write_gaps": sorted({b - a for a, b in zip(written, written[1:])}),
        "status_at_output": [[value, n] for value, n in sorted(at.items())],
    }


def self_test():
    def frame(*events):
        return {"count": 3, "events": [], "status": [list(e) for e in events]}

    trace = [frame()] * 2 + [frame(["W SR", 18, 1], ["LIMIT", 26], ["R SR", 30, [-1, 18, -1, -1, 26]])] + [frame(["V", 22])] * 3
    trace += [frame(["W SR", 18, 0], ["R SR", 30, [18, -1, -1, -1, -1]])] + [frame(["WRAP", 26], ["SAT", 31, 1], ["SAT", 31, 0])] * 2
    f = facts(trace, [[0, 0], [1, 8], [2, 16], [3, 8], [3, 8], [4, 16], [5, 0], [5, 0]])
    # frames 0,1: no status trace events; frame 2: a write, a limit, a read; 3-5: V; 6: a write and a read; 7,8: wrap and SAT
    if f["sr_writes"] != [[18, 0, 1], [18, 1, 1]] or f["limits"] != [[26, 1]] or f["wraps"] != [[26, 2]]:
        raise RuntimeError("writes, limits and wraps are counted by address and value: %r" % f)
    if f["sr_reads"] != [[30, 2]] or f["flag_sources"] != [[30, [(-1, 18, -1, -1, 26), (18, -1, -1, -1, -1)]]]:
        raise RuntimeError("a read keeps the source of each flag it saw: %r" % f["flag_sources"])
    if f["v_set"] != [[22, 3]] or f["sat"] != [[31, 0, 2], [31, 1, 2]]:
        raise RuntimeError("V set by a 16-bit operation, and SAT with and without effect")
    if f["sr_write_frames"] != [2, 6] or f["sr_write_count"] != 2 or f["sr_write_gaps"] != [4]:
        raise RuntimeError("the frames with a write of the status register, and their gaps")
    if f["status_at_output"] != [[0, 3], [8, 3], [16, 2]]:
        raise RuntimeError("the status before each output, by value and count: %r" % f["status_at_output"])
    if facts([{"count": 1, "events": []}]) != {"sr_writes": [], "sr_reads": [], "flag_sources": [], "limits": [], "wraps": [], "sat": [],
                                             "v_set": [], "sr_write_frames": [], "sr_write_count": 0, "sr_write_gaps": [], "status_at_output": []}:
        raise RuntimeError("a trace without status is a set of empty facts")
    print("statusfacts: self-test passed")


if __name__ == "__main__":
    self_test()
