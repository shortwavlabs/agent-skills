"""FX16 reference interpreter: the grader's model of what a fixture does.

It executes an assembler **listing** (mnemonics and operand texts), not encoded words. The analyst's emulator in
analyze.py executes encoded words and shares no code with this file. The two are checked against each other and
against oracles.py before anything is frozen. Standard library only.
"""
import re

SFRS = "ADC DAC FRAME PARAM PARAMSEL PFLAG X Y B0 B1 B2 B3 M0 M1 M2 M3".split()
LIMIT = 500000
TOP, LOW = (1 << 31) - 1, -(1 << 31)          # the data range in A
BIG, SMALL = (1 << 39) - 1, -(1 << 39)        # the whole accumulator


def s16(v):
    v &= 0xFFFF
    return v - 0x10000 if v & 0x8000 else v


class Fault(Exception):
    pass


class Bench:
    """Input samples, the parameter mailbox and the output, as isa.md section 9 defines them."""

    def __init__(self, inputs, params):
        self.inputs, self.index, self.outputs, self.frames = list(inputs), 0, [], []
        self.count, self.events = 0, []
        self.writes = {}
        for frame, sel, value in params:
            self.writes.setdefault(frame, []).append((sel, value))
        self.mailbox, self.pflag, self.pending = {}, False, True
        self.adc = self.inputs[0]
        self.mail(0)

    def mail(self, frame):
        for sel, value in self.writes.get(frame, []):
            self.mailbox[sel] = value & 0xFFFF
            self.pflag = True

    def take(self):
        self.pending = False
        return self.adc

    def emit(self, value):
        self.outputs.append(value & 0xFFFF)
        self.frames.append({"count": self.count, "events": self.events})
        self.count, self.events = 0, []
        if len(self.outputs) < len(self.inputs):
            self.adc = self.inputs[len(self.outputs)]
            self.pending = True
            self.mail(len(self.outputs))
        else:
            self.pending = False


class Ref:
    """One programme, run on a fresh machine for each stimulus."""

    def __init__(self, program):
        self.by_addr = {item["addr"]: item for item in program.listing}
        self.n_p, self.n_d, self.entry = program.n_p, program.n_d, program.entry
        self.dwords = list(program.words_d)
        self.parsed = {}

    def run(self, inputs, params):
        mem = [0] * 0x10000
        for k, w in enumerate(self.dwords):
            mem[0x10000 - self.n_d + k] = w
        self.mem, self.r, self.b, self.m = mem, [0] * 8, [0] * 4, [0] * 4
        self.a, self.x, self.y, self.sel, self.stack = 0, 0, 0, 0, []
        self.sa = self.c = self.z = self.n = self.v = 0
        self.bench = Bench(inputs, params)
        pc, steps = self.entry, 0
        while len(self.bench.outputs) < len(self.bench.inputs) and steps < LIMIT:
            pc = self.step(pc)
            steps += 1
        done = len(self.bench.outputs) == len(self.bench.inputs)
        return {"status": "ok" if done else "budget exhausted",
                "outputs": [s16(v) for v in self.bench.outputs],
                "frames": self.bench.frames, "steps": steps}

    # -- operands -------------------------------------------------------------------------------
    def bump(self, n, mode):
        if mode == "+":
            self.r[n] = (self.r[n] + 1) & 0xFFFF
            if self.m[n] and self.r[n] >= self.b[n] + self.m[n]:
                self.r[n] = self.b[n]
        elif mode == "-":
            self.r[n] = (self.r[n] - 1) & 0xFFFF
            if self.m[n] and self.r[n] < self.b[n]:
                self.r[n] = self.b[n] + self.m[n] - 1

    def read(self, op, update=True):
        """A source operand. update is False for the one access of an instruction that writes the place back."""
        m = re.fullmatch(r"\(R([0-3])\)([+-])?", op)
        if m:
            n, value = int(m.group(1)), self.mem[self.r[int(m.group(1))]]
            self.bench.events.append(("R", self.r[n]))
            if update:
                self.bump(n, m.group(2))
            return value
        if op == "A":
            return (self.a >> 16) & 0xFFFF
        if op == "SR":
            return self.sa | self.c << 1 | self.z << 2 | self.n << 3 | self.v << 4
        if re.fullmatch(r"R[0-7]", op):
            return self.r[int(op[1])]
        if op in SFRS:
            self.bench.events.append(("R", op))
            return self.sfr_read(op)
        if op.startswith("#"):
            return int(op[1:], 16) if op.startswith("#0x") else int(op[1:])
        raise Fault("not a source operand: " + op)

    def write(self, op, value, flags=True):
        value &= 0xFFFF
        m = re.fullmatch(r"\(R([0-3])\)([+-])?", op)
        if m:
            n = int(m.group(1))
            self.mem[self.r[n]] = value
            self.bench.events.append(("W", self.r[n]))
            self.bump(n, m.group(2))
        elif op == "A":
            self.set_a(s16(value) << 16)
        elif op == "SR":
            self.sa, self.c, self.z, self.n, self.v = value & 1, value >> 1 & 1, value >> 2 & 1, value >> 3 & 1, value >> 4 & 1
            return
        elif re.fullmatch(r"R[0-7]", op):
            self.r[int(op[1])] = value
        elif op in SFRS:
            self.bench.events.append(("W", op))
            self.sfr_write(op, value)
        else:
            raise Fault("not a destination operand: " + op)
        if flags:
            self.z, self.n = int(value == 0), value >> 15

    def sfr_read(self, name):
        if name == "ADC":
            return self.bench.take()
        if name == "FRAME":
            return int(self.bench.pending)
        if name == "PARAM":
            return self.bench.mailbox.get(self.sel, 0)
        if name == "PARAMSEL":
            return self.sel
        if name == "PFLAG":
            seen = int(self.bench.pflag)
            self.bench.pflag = False
            return seen
        if name == "DAC":
            return 0
        return self.scratch(name)

    def sfr_write(self, name, value):
        if name == "DAC":
            self.bench.emit(value)
        elif name in ("ADC", "FRAME", "PFLAG"):
            pass
        elif name == "PARAM":
            self.bench.mailbox[self.sel] = value
        elif name == "PARAMSEL":
            self.sel = value
        else:
            self.put_scratch(name, value)

    def scratch(self, name):
        if name == "X":
            return self.x
        if name == "Y":
            return self.y
        if re.fullmatch(r"[BM][0-3]", name):
            return (self.b if name[0] == "B" else self.m)[int(name[1])]
        raise Fault("not a register: " + name)

    def put_scratch(self, name, value):
        if name == "X":
            self.x = value
        elif name == "Y":
            self.y = value
        elif re.fullmatch(r"[BM][0-3]", name):
            (self.b if name[0] == "B" else self.m)[int(name[1])] = value
        else:
            raise Fault("not a register: " + name)

    # -- arithmetic -----------------------------------------------------------------------------
    def set_a(self, value):
        limited = False
        if self.sa:
            if value > TOP:
                value, limited = TOP, True
            elif value < LOW:
                value, limited = LOW, True
        else:
            if value > BIG or value < SMALL:
                self.v = 1
            value = ((value + (1 << 39)) % (1 << 40)) - (1 << 39)
        if limited:
            self.v = 1
        self.a = value
        self.z, self.n = int(value == 0), value >> 39 & 1

    def flags16(self, old, res, carry=None, signed=None):
        if carry is not None:
            self.c = int(carry)
        if signed:
            self.v = 1
        self.z, self.n = int(res == 0), res >> 15

    def step(self, pc):
        item = self.by_addr.get(pc)
        if item is None:
            raise Fault("no instruction at word 0x%04X" % pc)
        if pc not in self.parsed:
            parts = item["text"].split(None, 1)
            self.parsed[pc] = (parts[0], [o.strip() for o in parts[1].split(",")] if len(parts) > 1 else [])
        mnem, ops = self.parsed[pc]
        if self.sa:
            pass
        self.bench.count += 1
        taken = pc + len(item["words"])
        if mnem == "MOVE":
            self.write(ops[1], self.read(ops[0]))
        elif mnem in ("ADD", "SUB", "AND", "OR", "CMP"):
            x, d = self.read(ops[0]), self.read(ops[1], update=False)
            if ops[1] == "A" and mnem in ("ADD", "SUB"):
                self.set_a(self.a + (s16(x) << 16) * (1 if mnem == "ADD" else -1))
            elif mnem == "ADD":
                self.flags16(d, (d + x) & 0xFFFF, d + x >= 0x10000, s16(d) + s16(x) != s16(d + x))
                self.write(ops[1], d + x)
            elif mnem == "SUB":
                self.flags16(d, (d - x) & 0xFFFF, d < x, s16(d) - s16(x) != s16(d - x))
                self.write(ops[1], d - x)
            elif mnem == "AND":
                self.write(ops[1], d & x)
            elif mnem == "OR":
                self.write(ops[1], d | x)
            else:
                self.z, self.n, self.c = int(d == x), int(s16(d) < s16(x)), int(d < x)
        elif mnem == "MAC" or mnem == "MPY":
            x, y = self.read(ops[0]), self.read(ops[1])
            self.set_a(2 * s16(x) * s16(y) + (self.a if mnem == "MAC" else 0))
        elif mnem == "MACP":
            n, m = int(ops[0][1]), int(ops[1][1])
            x, y = self.mem[self.r[n]], self.mem[self.r[m]]
            self.bench.events += [("R", self.r[n]), ("R", self.r[m])]
            self.set_a(self.a + 2 * s16(x) * s16(y))
            self.bump(n, "+")
            self.bump(m, "+")
        elif mnem in ("STR", "STA"):
            self.write(ops[0], (self.a + 0x8000) >> 16 if mnem == "STR" else self.a >> 16, flags=False)
        elif mnem == "LSR":
            d = self.read(ops[0])
            self.flags16(d, d >> 1, d & 1)
            self.write(ops[0], d >> 1)
        elif mnem == "ASL":
            d = self.read(ops[0])
            self.flags16(d, (d << 1) & 0xFFFF, d >> 15, s16(d) * 2 != s16(d << 1))
            self.write(ops[0], d << 1)
        elif mnem == "NEG":
            d = self.read(ops[0])
            self.flags16(d, -d & 0xFFFF, None, -s16(d) != s16(-d))
            self.write(ops[0], -d)
        elif mnem == "SAT":
            if self.a > TOP or self.a < LOW:
                self.v = 1
            self.a = max(LOW, min(TOP, self.a))
            self.z, self.n = int(self.a == 0), self.a >> 39 & 1
        elif mnem == "CLR":
            self.set_a(0)
        elif mnem == "RND":
            self.set_a((self.a + 0x8000) & ~0xFFFF)
        elif mnem in ("JMP", "JSR"):
            taken = item["words"][1]
            if mnem == "JSR":
                self.stack.append(pc + 2)
        elif mnem == "RTS":
            if not self.stack:
                raise Fault("RTS with an empty stack")
            taken = self.stack.pop()
        else:
            cond = {"BEQ": self.z, "BNE": 1 - self.z, "BLT": self.n, "BGE": 1 - self.n, "BVS": self.v,
                    "BVC": 1 - self.v, "BCS": self.c, "BCC": 1 - self.c}[mnem]
            if cond:
                taken = item["words"][1]
        return taken


def self_test():
    """Small checks of the bench and the arithmetic rules on made-up listings."""
    class P:
        listing = [{"addr": 4, "words": [0x028004], "text": "MOVE ADC, R4"},
                   {"addr": 5, "words": [0x02FE00, 0], "text": "MOVE #0x0000, R5"},
                   {"addr": 7, "words": [0x028105], "text": "MOVE R4, DAC"},
                   {"addr": 8, "words": [0x40FFFF, 4], "text": "JMP 0x0004"}]
        n_p, n_d, entry, words_d = 10, 0, 4, []
    ref = Ref(P())
    out = ref.run([-7, 3, 0], [])
    # the first frame is three instructions; each later one adds the jump back
    if out["outputs"] != [-7, 3, 0] or out["status"] != "ok" or [f["count"] for f in out["frames"]] != [3, 4, 4]:
        raise RuntimeError("bench: pass three samples through")
    ref = Ref(P())
    ref.run([0], [])
    ref.sa, ref.a = 1, (1 << 32)
    ref.set_a(ref.a)
    if ref.a != TOP or ref.v != 1:
        raise RuntimeError("saturation limits A and sets V")
    ref.sa, ref.a, ref.v = 0, 0, 0
    ref.set_a(1 << 39)
    if ref.a != SMALL or ref.v != 1:
        raise RuntimeError("without saturation A wraps and V is set")
    ref.b[0], ref.m[0], ref.r[0] = 0x0200, 8, 0x0207
    ref.bump(0, "+")
    if ref.r[0] != 0x0200:
        raise RuntimeError("circular increment wraps to the base")
    ref.r[0] = 0x0200
    ref.bump(0, "-")
    if ref.r[0] != 0x0207:
        raise RuntimeError("circular decrement wraps to the end")
    print("refsim: self-test passed")


if __name__ == "__main__":
    self_test()
