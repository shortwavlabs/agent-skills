"""The reference interpreter with a status trace: what changes the status register and the accumulator's range.

refsim.py is one of the generators of the original frozen file and is not changed: its digest is part of that file's
provenance. This subclass records what refsim applies but never wrote down. For each frame it keeps the events of
statusfacts.py, and for each write of DAC the accumulator and the status register as they were just before it.

The trace is made by watching the interpreter, not by changing it: before and after every instruction the five bits
are compared, and an instruction after which a bit differs is the last one to have given that flag its value.
Standard library only.
"""
import refsim
import statusfacts

TOP, LOW, BIG, SMALL = refsim.TOP, refsim.LOW, refsim.BIG, refsim.SMALL


class Traced(refsim.Ref):
    """refsim.Ref, with `status` on every frame and `at_output` on the run."""

    def status(self):
        return self.sa | self.c << 1 | self.z << 2 | self.n << 3 | self.v << 4

    def run(self, inputs, params):
        self.pending, self.at_output = [], []
        self.setter, self.pc, self.recorded = {flag: -1 for flag in statusfacts.FLAGS}, None, False
        out = super().run(inputs, params)
        out["at_output"] = self.at_output
        return out

    def step(self, pc):
        # `recorded`: a rise of V in this instruction is already written down by another of its events (a limit, a
        # wrap, a SAT that changed A, a write of SR), so it is not also a ["V", pc].
        self.pc, self.recorded, was_v, was_a, before = pc, False, self.v, self.a, self.status()
        taken = super().step(pc)
        if self.parsed[pc][0] == "SAT":
            self.pending.append(["SAT", pc, int(self.a != was_a)])
            self.recorded = self.a != was_a
        after = self.status()
        for k, flag in enumerate(statusfacts.FLAGS):
            if after >> k & 1 != before >> k & 1:
                self.setter[flag] = pc
        if self.v and not was_v and not self.recorded:
            self.pending.append(["V", pc])
        return taken

    def set_a(self, value):
        limit = bool(self.sa) and (value > TOP or value < LOW)
        wrap = not self.sa and (value > BIG or value < SMALL)
        super().set_a(value)
        if limit or wrap:
            self.recorded = True
            self.pending.append(["LIMIT" if limit else "WRAP", self.pc])

    def read(self, op, update=True):
        if op == "SR":
            self.pending.append(["R SR", self.pc, [self.setter[flag] for flag in statusfacts.FLAGS]])
        return super().read(op, update)

    def write(self, op, value, flags=True):
        if op == "SR":
            self.pending.append(["W SR", self.pc, value & 31])
            self.recorded = True                 # V raised by this write is the write's doing, and it is written down
        return super().write(op, value, flags)

    def sfr_write(self, name, value):
        if name == "DAC":
            self.at_output.append([self.a, self.status()])
        super().sfr_write(name, value)
        if name == "DAC":
            self.bench.frames[-1]["status"] = self.pending
            self.pending = []


def self_test():
    """The trace on a made-up listing, each value from isa.md section 5."""

    class P:
        listing = [{"addr": 4, "words": [0x10FF09], "text": "NEG SR"},          # never runs: the entry is 5
                   {"addr": 5, "words": [0x024509], "text": "MOVE #1, SR"},    # SA = 1: the others are cleared
                   {"addr": 6, "words": [0x028004], "text": "MOVE ADC, R4"},
                   {"addr": 7, "words": [0x020408], "text": "MOVE R4, A"},
                   {"addr": 8, "words": [0x050400], "text": "ADD R4, A"},      # 2 x: limited to 1 - 2^-15 when x is 32767
                   {"addr": 9, "words": [0x020907], "text": "MOVE SR, R7"},    # reads what the limit set
                   {"addr": 10, "words": [0x020781], "text": "MOVE R7, DAC"},
                   {"addr": 11, "words": [0x40FFFF, 5], "text": "JMP 0x0005"}]
        n_p, n_d, entry, words_d = 13, 0, 5, []
    out = Traced(P()).run([32767, 1], [])
    first, second = out["frames"]
    # SA is set at 5; C, Z and N never leave their reset value, so nothing has given them one; V comes from the limit at 8
    if first["status"] != [["W SR", 5, 1], ["LIMIT", 8], ["R SR", 9, [5, -1, -1, -1, 8]]]:
        raise RuntimeError("a write, a limit and a read with the source of each flag: %r" % first["status"])
    # before the first output A is 2^31 - 1 with SA and V set (17); before the second, A = 2 with SA only
    if out["at_output"] != [[refsim.TOP, 17], [131072, 1]] or out["outputs"] != [17, 1]:
        raise RuntimeError("the accumulator and the status before each output: %r %r" % (out["at_output"], out["outputs"]))
    # the second write of SR is what clears V: the read then finds V last changed at 5
    if second["status"] != [["W SR", 5, 1], ["R SR", 9, [5, -1, -1, -1, 5]]] or out["status"] != "ok":
        raise RuntimeError("the second frame limits nothing, and its write clears V: %r" % second["status"])

    class Q:
        listing = [{"addr": 4, "words": [0x028004], "text": "MOVE ADC, R4"},
                   {"addr": 5, "words": [0x0EFF04], "text": "ASL R4"},         # sets V for x = 16384 and not for x = 1
                   {"addr": 6, "words": [0x020907], "text": "MOVE SR, R7"},
                   {"addr": 7, "words": [0x020781], "text": "MOVE R7, DAC"},
                   {"addr": 8, "words": [0x24FFFF, 4], "text": "JMP 0x0004"}]
        n_p, n_d, entry, words_d = 9, 0, 4, []
    out = Traced(Q()).run([16384, 1, 1], [])
    # 16384 is 0x4000: its bit 15 is 0, so N first changes at the ASL (5), which also sets V; the MOVE SR, R7 in
    # that frame writes 9 and changes N back, so later reads find N last changed at 6. SA, C and Z never leave reset.
    if [f["status"] for f in out["frames"]] != [[["V", 5], ["R SR", 6, [-1, -1, -1, 5, 5]]],
                                                 [["R SR", 6, [-1, -1, -1, 6, 5]]], [["R SR", 6, [-1, -1, -1, 6, 5]]]]:
        raise RuntimeError("V stays until it is written: %r" % [f["status"] for f in out["frames"]])
    # 16384 doubled is 0x8000: negative and a signed overflow, N and V (8 + 16); the carry stays 0. The MOVE SR, R7
    # that reads it then stores 24, whose bit 15 is 0, so N is 0 again before the output: 16 each time.
    if out["outputs"] != [24, 16, 16] or out["at_output"] != [[0, 16], [0, 16], [0, 16]]:
        raise RuntimeError("SR read and written to DAC: %r %r" % (out["outputs"], out["at_output"]))

    class W:
        listing = [{"addr": 4, "words": [0x024509], "text": "MOVE #16, SR"},     # raises V; the write says so itself
                   {"addr": 5, "words": [0x028004], "text": "MOVE ADC, R4"},
                   {"addr": 6, "words": [0x0EFF04], "text": "ASL R4"},           # overflows in frame 1, when V is already 1
                   {"addr": 7, "words": [0x020781], "text": "MOVE R4, DAC"},
                   {"addr": 8, "words": [0x40FFFF, 5], "text": "JMP 0x0005"}]     # back past the write: it runs once
        n_p, n_d, entry, words_d = 9, 0, 4, []
    out = Traced(W()).run([1, 16384, 1], [])
    # frame 0: the write raises V and is one event. Frame 1: 16384 doubled overflows, but V is already 1: nothing.
    # Before the outputs: V alone (16); then V with N, since 32768 is negative as 16 bits (24); then V alone again.
    if [f["status"] for f in out["frames"]] != [[["W SR", 4, 16]], [], []]:
        raise RuntimeError("a write of SR that raises V is not also a V event: %r" % [f["status"] for f in out["frames"]])
    if out["at_output"] != [[0, 16], [0, 24], [0, 16]]:
        raise RuntimeError("the status before each output with V written: %r" % out["at_output"])
    print("statusref: self-test passed")


if __name__ == "__main__":
    self_test()
