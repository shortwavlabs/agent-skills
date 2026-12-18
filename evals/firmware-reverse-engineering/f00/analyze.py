"""FX16 analyst: container, decoder, emulator and analysis, written from isa.md alone.

It imports nothing of the grader. What it is given is a ROM file and the manual; everything below is derived from
the bytes, as a first analysis of an unfamiliar processor would be: intake, hypotheses about the container, a
memory map, a listing of what is reachable, an emulator built from the instruction definitions, stimuli, and
statements labelled as measured, inferred or unresolved. tracefacts.py, which reads a trace, is shared with the
grader on purpose.

MUTATION holds defects that qualify.py switches on one at a time, to show that the grader notices them. With it
empty, this file behaves as its method says. Standard library only.
"""
import argparse
import hashlib
import json
import pathlib
import sys
from collections import Counter
from fractions import Fraction

import tracefacts

LIMIT = 500000
MUTATION = set()
SFR = ["ADC", "DAC", "FRAME", "PARAM", "PARAMSEL", "PFLAG", "X", "Y", "B0", "B1", "B2", "B3", "M0", "M1", "M2", "M3"]
NAME = {0x01: "MOVE", 0x02: "ADD", 0x03: "SUB", 0x04: "AND", 0x05: "OR", 0x06: "LSR", 0x07: "ASL", 0x08: "NEG",
        0x09: "CMP", 0x0A: "MAC", 0x0B: "MPY", 0x0C: "MACP", 0x10: "STR", 0x11: "STA", 0x12: "SAT", 0x13: "CLR",
        0x14: "RND", 0x20: "JMP", 0x21: "JSR", 0x22: "RTS", 0x24: "BEQ", 0x25: "BNE", 0x26: "BLT", 0x27: "BGE",
        0x28: "BVS", 0x29: "BVC", 0x2A: "BCS", 0x2B: "BCC"}
BARE = {0x12, 0x13, 0x14, 0x22}
JUMPS = {0x20, 0x21}
BRANCHES = {0x24, 0x25, 0x26, 0x27, 0x28, 0x29, 0x2A, 0x2B}
UNARY = {0x06, 0x07, 0x08, 0x10, 0x11}
READS_TWO = {0x09, 0x0A, 0x0B}
ON_A = {0x02, 0x03}
PAD = 0xFFFFFF
TOP, LOW = (1 << 31) - 1, -(1 << 31)
BIG, SMALL = (1 << 39) - 1, -(1 << 39)


class Bad(Exception):
    """A word that is not an instruction: kind is 'invalid' or 'truncated'."""

    def __init__(self, kind, why):
        Exception.__init__(self, why)
        self.kind, self.why = kind, why


class Fault(Exception):
    """The machine cannot go on: the analysis stops here and says why."""


def s16(v):
    v &= 0xFFFF
    return v - 0x10000 if v & 0x8000 else v


# ---- the container ----------------------------------------------------------------------------------------------
def words(data, slot, little):
    out, pads = [], 0
    for k in range(len(data) // slot):
        b = data[slot * k: slot * k + slot]
        pads += int(slot == 4 and b[3] != 0)
        out.append(int.from_bytes(b[:3], "little" if little else "big"))
    return out, pads


def hypotheses(data):
    """Every way the file could be a headered image, and whether the header agrees with the file's length."""
    out = []
    orders = (False,) if "assume_big_endian" in MUTATION else (False, True)
    for slot in (3, 4):
        for little in orders:
            if len(data) < 4 * slot:
                continue
            ws, pads = words(data, slot, little)
            entry, n_p, n_d, reserved = ws[:4]
            size = slot * n_p + 2 * n_d
            fits = size == len(data) and slot * n_p <= len(data) and pads == 0
            if "assume_header" in MUTATION:
                fits = slot * n_p <= len(data) and pads == 0
            out.append({"slot": slot, "little": little, "entry": entry, "n_p": n_p, "n_d": n_d, "reserved": reserved,
                        "consistent": reserved == 0 and 4 <= entry < n_p and fits, "excess": len(data) - size})
    return out


def boundary(data, slot, little):
    """Without a header: the smallest program space through which every reachable word decodes, the rest data ROM."""
    for count in range(1, len(data) // slot + 1):
        rest = len(data) - slot * count
        if rest % 2:
            continue
        ws, pads = words(data[:slot * count], slot, little)
        if pads:
            continue
        code, ext, errors = disasm(ws, 0, count)
        if errors:
            continue
        spare = [a for a in range(count) if a not in code and a not in ext]
        if all(ws[a] == PAD for a in spare):
            return {"slot": slot, "little": little, "entry": 0, "n_p": count, "n_d": rest // 2, "reserved": None,
                    "consistent": True, "headered": False, "spare": spare}
    return None


def container(data):
    """Chooses a container by evidence. Returns (map or None, problem or None, candidates)."""
    cands = hypotheses(data)
    ranked = []
    for c in (c for c in cands if c["consistent"]):
        ws, _ = words(data[:c["slot"] * c["n_p"]], c["slot"], c["little"])
        code, ext, errors = disasm(ws, c["entry"], c["n_p"])
        ranked.append((len(errors), -len(code), c, code, ext, errors))
    ranked.sort(key=lambda r: (r[0], r[1]))
    if ranked:
        _, _, c, code, ext, errors = ranked[0]
        c = dict(c, headered=True, spare=sorted(set(range(4, c["n_p"])) - set(code) - set(ext)))
        return c, None, cands
    for slot in (3, 4):
        for little in ((False,) if "assume_big_endian" in MUTATION else (False, True)):
            found = boundary(data, slot, little)
            if found:
                return found, None, cands
    if not cands:
        return None, "unrecognised image", cands
    nearest = min(cands, key=lambda c: (abs(c["excess"]), c["slot"]))
    for c in cands:                        # what would make the header agree with the file: said, not assumed
        c["header_fix"] = [fix for fix in (-2, -1, 1, 2) if c["slot"] * (c["n_p"] + fix) + 2 * c["n_d"] == len(data)]
    excess = nearest["excess"]            # what the file has beyond the header's two regions
    if excess < 0:
        why = "the file is %d byte%s shorter than program space and data ROM as the header states them" % (-excess, "s" if excess != -1 else "")
        return None, "truncated image: " + why, cands
    why = "the file is %d byte%s longer than program space and data ROM as the header states them" % (excess, "s" if excess != 1 else "")
    return None, "inconsistent header: " + why, cands


# ---- the decoder ------------------------------------------------------------------------------------------------
def check(code, role, has_ext):
    """Is this operand field valid where it stands? Raises Bad."""
    top, low = code >> 6, code & 63
    if top == 0:
        mode, reg = code >> 4 & 3, code & 15
        if reg > 9:
            raise Bad("invalid", "register code %d is not defined" % reg)
        if mode and reg > 3:
            raise Bad("invalid", "an addressing mode on a register that does not address memory")
    elif top == 1:
        if role == "write":
            raise Bad("invalid", "an immediate where something must be written")
    elif top == 2:
        if low > 15:
            raise Bad("invalid", "special register %d is not defined" % low)
    elif low == 63:
        raise Bad("invalid", "no operand where one is needed")
    elif low == 62:
        if role == "write":
            raise Bad("invalid", "a long immediate where something must be written")
        if not has_ext:
            raise Bad("truncated", "the long immediate is the last word of program space")
    else:
        raise Bad("invalid", "operand code 0x%02X is not defined" % code)


def operand_text(code, ext):
    top = code >> 6
    if top == 0:
        mode, reg = code >> 4 & 3, code & 15
        if reg < 8:
            return ["R%d" % reg, "(R%d)+" % reg, "(R%d)-" % reg, "(R%d)" % reg][mode]
        return "A" if reg == 8 else "SR"
    if top == 1:
        return "#%d" % (code & 63)
    if top == 2:
        return SFR[code & 63]
    return "#0x%04X" % ext


def show(ins):
    name = NAME[ins[0]]
    if ins[0] in BARE:
        return name
    if ins[0] in JUMPS or ins[0] in BRANCHES:
        return "%s 0x%04X" % (name, ins[4])
    if ins[0] in UNARY:
        return "%s %s" % (name, operand_text(ins[3], ins[4]))
    if ins[0] in ON_A and ins[1]:                 # the accumulator forms: the destination field is 0x00, not R0
        return "%s %s, A" % (name, operand_text(ins[2], ins[4]))
    return "%s %s, %s" % (name, operand_text(ins[2], ins[4]), operand_text(ins[3], ins[4]))


def decode(ws, at, n_p):
    """One instruction from word `at`: (opcode, a, x, d, extension, words). Raises Bad."""
    if at >= n_p:
        raise Bad("truncated", "word 0x%04X is beyond program space" % at)
    w = ws[at]
    op, a, x, d = w >> 17, w >> 16 & 1, w >> 8 & 0xFF, w & 0xFF
    if "opcode_swap" in MUTATION:
        op = {0x0A: 0x0B, 0x0B: 0x0A}.get(op, op)     # a wrong table entry: MAC and MPY exchanged
    if op not in NAME:
        raise Bad("invalid", "opcode 0x%02X is not an instruction" % op)
    if a and op not in ON_A:
        raise Bad("invalid", "a = 1 with %s" % NAME[op])
    if a and d != 0:
        raise Bad("invalid", "a = 1 with a destination field other than 0")
    ext, needs = None, False
    if op in BARE:
        if x != 0xFF or d != 0xFF:
            raise Bad("invalid", "%s takes no operand" % NAME[op])
    elif op in JUMPS or op in BRANCHES:
        if x != 0xFF or d != 0xFF:
            raise Bad("invalid", "%s takes only an address" % NAME[op])
        needs = True
    elif op == 0x0C:
        for code in (x, d):
            if code >> 6 != 0 or code >> 4 & 3 or code & 15 > 3:
                raise Bad("invalid", "MACP takes R0..R3 in mode 00")
    elif op in UNARY:
        if x != 0xFF:
            raise Bad("invalid", "%s takes one operand" % NAME[op])
        check(d, "write", False)
        if d in (8, 9):
            raise Bad("invalid", "%s writes neither A nor SR" % NAME[op])
    else:
        if x == 0xFF:
            raise Bad("invalid", "%s needs a source" % NAME[op])
        needs = x == 0xFE
        check(x, "read", needs)
        check(d, "read" if op in READS_TWO else "write", False)
        if op in READS_TWO and d == 0xFE:
            raise Bad("invalid", "a long immediate is not a second source")
        if op not in READS_TWO and d in (8, 9) and op != 0x01:
            raise Bad("invalid", "%s writes neither A nor SR" % NAME[op])
    if needs:
        if at + 1 >= n_p:
            raise Bad("truncated", "the extension word of the instruction at 0x%04X is beyond program space" % at)
        ext = ws[at + 1]
        if ext > 0xFFFF:
            raise Bad("invalid", "the extension word at 0x%04X has bits above 15 set" % (at + 1))
    return op, a, x, d, ext, 2 if needs else 1


def disasm(ws, entry, n_p):
    """What the programme can reach from its entry: instructions, extension words, words that do not decode."""
    code, ext, bad, outside, errors, work = {}, set(), set(), set(), [], [entry]
    if "linear_sweep" in MUTATION:                    # assume everything after the header is code, in order
        at = 4 if entry >= 4 else 0
        while at < n_p:
            try:
                ins = decode(ws, at, n_p)
            except Bad as bad:
                errors.append([at, bad.kind, bad.why])
                at += 1
                continue
            code[at] = ins
            at += ins[5]
        return code, ext, errors
    while work:
        at = work.pop()
        if at in code or at in ext or at in bad:
            continue                              # every word is settled once
        if not 0 <= at < n_p:                     # said once: the code it would run is not in the image
            if at not in outside:
                outside.add(at)
                errors.append([at, "truncated", "control goes to word %d, outside program space" % at])
            continue
        try:
            ins = decode(ws, at, n_p)
        except Bad as fault:
            bad.add(at)
            errors.append([at, fault.kind, fault.why])
            work.append(at + 1)                  # the word after it is listed too; whether it runs is not known
            continue
        code[at] = ins
        if ins[5] == 2:
            ext.add(at + 1)
        if ins[0] == 0x20:
            work.append(ins[4])
        elif ins[0] == 0x22:
            pass
        elif ins[0] in JUMPS or ins[0] in BRANCHES:
            work += [ins[4], at + ins[5]]
        else:
            work.append(at + ins[5])
    return code, ext, errors


# ---- the emulator -----------------------------------------------------------------------------------------------
class Machine:
    """Executes decoded field codes; it never looks at a mnemonic's text."""

    def __init__(self, ws, n_p, n_d, drom, entry):
        self.ws, self.n_p, self.entry = ws, n_p, entry
        self.code, self.ext, self.errors = disasm(ws, entry, n_p)
        self.rom_base = 0x10000 - n_d
        self.drom = [None] * (n_d - len(drom)) + list(drom)       # a short data ROM leaves its top words missing

    def fresh(self, inputs, params):
        self.mem = [0] * 0x10000
        for k, w in enumerate(self.drom):
            self.mem[self.rom_base + k] = w
        self.r, self.b, self.m = [0] * 8, [0] * 4, [0] * 4
        self.a, self.x, self.y, self.sel, self.stack = 0, 0, 0, 0, []
        self.sa = self.c = self.z = self.n = self.v = 0
        self.inputs, self.outputs, self.frames = list(inputs), [], []
        self.count, self.events, self.pcs = 0, [], []
        self.pending, self.sample = True, self.inputs[0] if self.inputs else 0
        self.mailbox, self.flag = {}, False
        self.writes = {}
        for frame, sel, value in params:
            self.writes.setdefault(frame, []).append((sel, value))
        self.mail(0)

    def mail(self, frame):
        for sel, value in self.writes.get(frame, []):
            self.mailbox[sel] = value & 0xFFFF
            self.flag = True

    def memory(self, addr):
        value = self.mem[addr]
        if value is None:
            raise Fault("data address 0x%04X is not in the image" % addr)
        return value

    def advance(self, reg, mode):
        if mode == 1:
            if "linear_addressing" not in MUTATION and self.m[reg] and ((self.r[reg] + 1) & 0xFFFF) >= self.b[reg] + self.m[reg]:
                self.r[reg] = self.b[reg]
            else:
                self.r[reg] = (self.r[reg] + 1) & 0xFFFF
        elif mode == 2:
            if "linear_addressing" not in MUTATION and self.m[reg] and ((self.r[reg] - 1) & 0xFFFF) < self.b[reg]:
                self.r[reg] = self.b[reg] + self.m[reg] - 1
            else:
                self.r[reg] = (self.r[reg] - 1) & 0xFFFF

    def read(self, code, ext, update=True):
        top = code >> 6
        if top == 0:
            mode, reg = code >> 4 & 3, code & 15
            if reg < 8:
                if mode == 0:
                    return self.r[reg]
                value = self.memory(self.r[reg])
                self.events.append(["R", self.r[reg]])
                if update:
                    self.advance(reg, mode)
                return value
            return (self.a >> 16) & 0xFFFF if reg == 8 else self.sa | self.c << 1 | self.z << 2 | self.n << 3 | self.v << 4
        if top == 1:
            return code & 63
        if top == 2:
            return self.special(code & 63, "R")
        return ext & 0xFFFF

    def write(self, code, ext, value, flags=True):
        value &= 0xFFFF
        top = code >> 6
        if top == 0:
            mode, reg = code >> 4 & 3, code & 15
            if reg < 8:
                if mode == 0:
                    self.r[reg] = value
                else:
                    self.events.append(["W", self.r[reg]])
                    self.mem[self.r[reg]] = value
                    self.advance(reg, mode)
            elif reg == 8:
                self.accumulate(s16(value) << 16)
                return
            else:
                self.sa, self.c, self.z, self.n, self.v = [(value >> k) & 1 for k in range(5)]
                return
        elif top == 2:
            self.special(code & 63, "W", value)
            return
        if flags:
            self.z, self.n = int(value == 0), value >> 15 & 1

    def special(self, index, kind, value=0):
        name = SFR[index]
        self.events.append([kind, name])
        if kind == "R":
            if name == "ADC":
                self.pending = False
                return self.sample
            if name == "FRAME":
                return int(self.pending)
            if name == "PARAM":
                return self.mailbox.get(self.sel, 0)
            if name == "PARAMSEL":
                return self.sel
            if name == "PFLAG":
                seen, self.flag = int(self.flag), False
                return seen
            if name == "DAC":
                return 0
        elif name == "DAC":
            self.outputs.append(value)
            self.frames.append({"count": self.count, "events": self.events, "pcs": self.pcs})
            self.count, self.events, self.pcs = 0, [], []
            if len(self.outputs) < len(self.inputs):
                self.sample, self.pending = self.inputs[len(self.outputs)], True
                self.mail(len(self.outputs))
            else:
                self.pending = False
        elif name == "PARAM":
            self.mailbox[self.sel] = value
        elif name == "PARAMSEL":
            self.sel = value
        index8 = {"X": 0, "Y": 1}
        if name in index8:
            if kind == "W":
                if name == "X":
                    self.x = value
                else:
                    self.y = value
            return self.x if name == "X" else self.y
        if name[0] in "BM" and name[1].isdigit():
            bank, k = (self.b if name[0] == "B" else self.m), int(name[1])
            if kind == "W":
                bank[k] = value
            return bank[k]
        return 0

    def accumulate(self, value):
        if self.sa and "no_saturation" not in MUTATION:
            if value > TOP:
                value, self.v = TOP, 1
            elif value < LOW:
                value, self.v = LOW, 1
        else:
            if value > BIG or value < SMALL:
                self.v = 1
            value = ((value + (1 << 39)) % (1 << 40)) - (1 << 39)
        self.a = value
        self.z, self.n = int(value == 0), value >> 39 & 1

    def run(self, inputs, params):
        self.fresh(inputs, params)
        pc, steps = self.entry, 0
        try:
            while len(self.outputs) < len(self.inputs) and steps < LIMIT:
                ins = self.code.get(pc)
                if ins is None:
                    if pc in self.ext:
                        raise Fault("the programme counter is on the extension word at 0x%04X" % pc)
                    if self.errors:
                        at, kind, why = self.errors[0]
                        raise Fault("%s instruction at 0x%04X: %s" % (kind, at, why))
                    raise Fault("no instruction at word 0x%04X" % pc)
                if "short_stimulus" in MUTATION and len(self.outputs) >= 6:
                    break
                pc = self.step(pc, ins)
                steps += 1
        except Fault as fault:
            return {"status": "error", "problem": str(fault), "outputs": [s16(v) for v in self.outputs],
                    "frames": self.frames + [{"count": self.count, "events": self.events, "pcs": self.pcs}]}
        done = len(self.outputs) == len(self.inputs)
        return {"status": "ok" if done else "budget exhausted", "problem": None,
                "outputs": [s16(v) for v in self.outputs], "frames": self.frames}

    def step(self, pc, ins):
        op, a, x, d, ext, size = ins
        self.count += 1
        self.pcs.append(pc)
        taken = pc + size
        if op == 0x01:
            self.write(d, ext, self.read(x, ext))
        elif op in (0x02, 0x03, 0x04, 0x05, 0x09):
            source = self.read(x, ext)
            dest = self.read(d, ext, update=False)
            if a:
                self.accumulate(self.a + (s16(source) << 16) * (1 if op == 0x02 else -1))
            elif op == 0x02:
                result = dest + source
                self.c, self.z, self.n = int(result > 0xFFFF), 0, 0
                if s16(dest) + s16(source) != s16(result):
                    self.v = 1
                self.write(d, ext, result)
            elif op == 0x03:
                result = dest - source
                self.c = int(dest < source)
                if s16(dest) - s16(source) != s16(result):
                    self.v = 1
                self.write(d, ext, result)
            elif op == 0x04:
                self.write(d, ext, dest & source)
            elif op == 0x05:
                self.write(d, ext, dest | source)
            else:
                self.z, self.n, self.c = int(dest == source), int(s16(dest) < s16(source)), int(dest < source)
        elif op in (0x0A, 0x0B):
            product = 2 * s16(self.read(x, ext)) * s16(self.read(d, ext))
            self.accumulate(product + (self.a if op == 0x0A else 0))
        elif op == 0x0C:
            n, m = x & 15, d & 15
            left, right = self.memory(self.r[n]), self.memory(self.r[m])
            self.events += [["R", self.r[n]], ["R", self.r[m]]]
            self.accumulate(self.a + 2 * s16(left) * s16(right))
            self.advance(n, 1)
            self.advance(m, 1)
        elif op in (0x10, 0x11):
            truncate = op == 0x11 or "round_like_truncate" in MUTATION
            self.write(d, ext, (self.a >> 16) if truncate else (self.a + 0x8000) >> 16, flags=False)
        elif op == 0x06:
            value = self.read(d, ext)
            self.c, self.z, self.n = value & 1, int(value >> 1 == 0), 0
            self.write(d, ext, value >> 1)
        elif op == 0x07:
            value = self.read(d, ext)
            result = value << 1
            self.c = value >> 15 & 1
            if s16(value) * 2 != s16(result):
                self.v = 1
            self.write(d, ext, result)
        elif op == 0x08:
            value = self.read(d, ext)
            if -s16(value) != s16(-value):
                self.v = 1
            self.write(d, ext, -value)
        elif op == 0x12:
            if self.a > TOP or self.a < LOW:
                self.v = 1
            self.a = max(LOW, min(TOP, self.a))
            self.z, self.n = int(self.a == 0), self.a >> 39 & 1
        elif op == 0x13:
            self.accumulate(0)
        elif op == 0x14:
            self.accumulate((self.a + 0x8000) & ~0xFFFF)
        elif op in JUMPS or op in BRANCHES:
            cond = {0x20: 1, 0x21: 1, 0x24: self.z, 0x25: 1 - self.z, 0x26: self.n, 0x27: 1 - self.n,
                    0x28: self.v, 0x29: 1 - self.v, 0x2A: self.c, 0x2B: 1 - self.c}[op]
            if op == 0x21:
                self.stack.append(pc + 2)
            if cond:
                taken = ext
        elif op == 0x22:
            if not self.stack:
                raise Fault("RTS with nothing on the return stack")
            taken = self.stack.pop()
        else:
            raise Fault("instruction 0x%02X at 0x%04X is not implemented" % (op, pc))
        return taken


# ---- statements about the programme -----------------------------------------------------------------------------
def kernel(machine):
    """The instructions of one steady frame, between the poll of FRAME and the write of DAC."""
    frames = machine.frames
    if len(frames) < 3:
        return []
    pcs = frames[-2]["pcs"]
    starts = [i for i, pc in enumerate(pcs) if machine.code.get(pc) and machine.code[pc][2] == 0x82]
    begin = starts[0] if starts else 0
    return [show(machine.code[pc]) for pc in pcs[begin:] if pc in machine.code]


def impulse_shape(outputs, amp):
    h = [Fraction(y, amp) for y in outputs]
    while len(h) > 1 and h[-1] == 0:
        h.pop()
    return h


def span(addresses):
    return "0x%04X" % addresses[0] if len(addresses) == 1 else "0x%04X-0x%04X" % (min(addresses), max(addresses)) if addresses else "no address"


def fed_back(texts):
    """In one frame: memory is read into the accumulator and the register that holds the stored result is then
    written back to memory. Returns that register, or None. This is the instruction-level sign of a feedback loop."""
    stored, fed = None, False
    for t in texts:
        parts = t.replace(",", "").split()
        name, ops = parts[0], parts[1:]
        if name in ("STR", "STA") and len(ops) == 1:
            stored = (ops[0], fed)        # a memory read has fed the accumulator since the last store
        elif name == "MOVE" and len(ops) == 2:
            if ops[0].startswith("(") and ops[1] != "DAC":
                fed = True
            if stored and stored[0] == ops[0] and ops[1].startswith("(") and stored[1]:
                return ops[0]
            if ops[1].startswith("("):
                stored = None             # something else is written to memory: the chain is broken
        elif name == "MACP" or (name in ("MAC", "MPY", "ADD", "SUB") and any(o.startswith("(") for o in ops)):
            fed = True
    return None


def classify(stimuli, facts_by_stimulus, outputs_by_stimulus, kernel_texts, rom_reads):
    """One label, the evidence it rests on, and what remains open. Measured facts first; the label is an inference."""
    source = next((st for st in stimuli if st["name"] == "impulse" and st["inputs"]), None)
    amp = source["inputs"][0] if source else 1
    imp = outputs_by_stimulus.get("impulse")
    if imp is None or not any(f["frames"] for f in facts_by_stimulus.values()):
        return {"label": "no_audio_path", "evidence": ["no write of DAC in the instruction budget"], "parameters": {}}
    impf = facts_by_stimulus.get("impulse", {})
    every = Counter()
    for f in facts_by_stimulus.values():
        every.update({k: v for k, v in f["io"].items()})
    h = impulse_shape(imp, amp)
    state, delays, gaps = impf.get("state", []), impf.get("delays", []), impf.get("rewrite_gaps", {})
    shared = [a for a in impf.get("memory_read", []) if a in impf.get("memory_write", [])]
    control = every.get("R PFLAG", 0)
    runs = impf.get("count_runs", {})
    periods = sorted({g for v in runs.values() for g in v[2]})
    parameters, evidence = {}, []
    if control:
        parameters["control_period_frames"] = max(periods) if periods else "unknown"
        evidence.append("PFLAG read %d times; a longer frame comes every %s frames" % (control, parameters["control_period_frames"]))
    if len(h) <= 1:
        if h:
            parameters["gain"] = str(h[0])
        evidence.append("the response to an impulse is one sample long: the output does not depend on earlier inputs")
        ratios = {st["name"]: Fraction(out[-1], st["inputs"][-1]) for st in stimuli
                  for out in [outputs_by_stimulus.get(st["name"])] if out and len(out) == len(st["inputs"]) and st["inputs"][-1]}
        parameters["gain_by_stimulus"] = {k: str(v) for k, v in ratios.items()}
        if state:
            evidence.append("a coefficient at %s is read and written every frame" % ", ".join("0x%04X" % a for a in state))
            return {"label": "smoothed_gain", "evidence": evidence, "parameters": parameters}
        if control:
            evidence.append("no coefficient is recomputed between the control ticks")
            return {"label": "stepped_gain", "evidence": evidence, "parameters": parameters}
        spread = (max(ratios.values()) - min(ratios.values())) if len(ratios) > 1 else Fraction(0)
        evidence.append("the ratio of the last output to the last input differs by %s at most between stimuli" % spread)
        if h and h[0] == 1:
            return {"label": "pass_through", "evidence": evidence, "parameters": parameters}
        if rom_reads:
            evidence.append("one data-ROM word read in every frame, 0x%04X" % rom_reads[0])
        if spread > Fraction(4, amp):
            evidence.append("that is more than rounding explains: the output is not a constant times the input")
            return {"label": "unresolved(a gain that differs between stimuli)", "evidence": evidence, "parameters": parameters}
        return {"label": "gain", "evidence": evidence, "parameters": parameters}
    taps = [k for k, v in enumerate(h) if v]
    # from here the output depends on earlier inputs
    if state:
        evidence.append("one word at %s is read and then written back in every frame" % ", ".join("0x%04X" % a for a in state))
        ratios = [h[k + 1] / h[k] for k in range(1, min(len(h), 12) - 1) if h[k]]
        parameters["tail_ratio"] = str(ratios[0]) if ratios else "unknown"
        if len(state) == 1 and ratios and max(ratios) - min(ratios) <= abs(ratios[0]) / 50:
            parameters["form"] = "direct" if len(rom_reads) > 1 or not any(t.startswith("SUB") for t in kernel_texts) else "increment"
            evidence.append("the impulse response decays by a constant factor: %s" % ", ".join(str(r) for r in ratios[:3]))
            evidence.append("%d data-ROM word%s read; %s in the per-frame kernel" % (
                len(rom_reads), "s are" if len(rom_reads) != 1 else " is", "a 16-bit SUB" if parameters["form"] == "increment" else "no 16-bit SUB"))
            return {"label": "one_pole", "evidence": evidence, "parameters": parameters}
        evidence.append("the decay is not that of one pole: %s" % ", ".join(str(r) for r in ratios[:4]))
        return {"label": "recursive_filter", "evidence": evidence, "parameters": parameters}
    ring = [a for a in shared if a in gaps]             # rewritten as it goes round: a delay line
    table = [a for a in shared if a not in gaps]        # written once, then only read: a table
    tap_delays = sorted({d for a, d in delays if a in ring})
    loop = fed_back(kernel_texts)
    if tap_delays and loop and all(k % tap_delays[0] == 0 for k in taps):
        d = tap_delays[0]
        parameters.update(delay=d, loop_gain=str(h[d] / h[0]) if len(taps) >= 3 and h[0] else "unknown")
        evidence.append("%d memory words at %s are each read and written in the same frame, every %s frames: a %d-frame recirculation"
                        % (len(ring), span(ring), sorted({g for a, gs in gaps.items() if a in ring for g in gs}), d))
        evidence.append("in the kernel, %s holds the stored accumulator and is written both to memory and onwards: the output feeds back" % loop)
        evidence.append("the impulse response is an echo train at frames %s" % taps[:8])
        return {"label": "feedback_comb", "evidence": evidence, "parameters": parameters}
    parameters["taps"] = [[k, str(v)] for k, v in enumerate(h) if v]
    evidence.append("a tap reads a word at %s, written %s frames earlier" % (span(ring), sorted({d for a, d in delays if a in ring})))
    if table:
        evidence.append("%d words at %s are read in every frame and written once: a table, by their use coefficients" % (len(table), span(table)))
    evidence.append("after an impulse the output is exactly zero from frame %d on" % len(h))
    if loop:
        evidence.append("the kernel writes the stored result back to memory (%s), which the taps do not show: not understood" % loop)
    return {"label": "fir", "evidence": evidence, "parameters": parameters}


# ---- the whole analysis -----------------------------------------------------------------------------------------
SINE = [0, 12539, 23170, 30273, 32768, 30273, 23170, 12539, 0, -12539, -23170, -30273, -32768, -30273, -23170, -12539]
STANDARD = [{"name": "impulse", "inputs": [8000] + [0] * 63, "params": []},
            {"name": "step", "inputs": [8000] * 64, "params": []},
            {"name": "sine", "inputs": [SINE[k % 16] for k in range(64)], "params": []},
            {"name": "control", "inputs": [8000] * 160, "params": [[8, 0, 32767], [96, 0, 0]]}]


def describe(error):
    at, kind, why = error
    return "%s at 0x%04X: %s" % ("invalid instruction" if kind == "invalid" else "truncated program", at, why)


def analyse(data, stimuli=STANDARD, keep_frames=False):
    """The whole analysis of one image. keep_frames adds each run's trace to the report, for a grader that wants it."""
    report = {"file": {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
                       "word_width_remainders": {str(w): len(data) % w for w in (1, 2, 3, 4, 5, 6, 8)}},
              "mutated": sorted(MUTATION)}
    layout, problem, cands = container(data)
    report["container"] = {"candidates": cands, "problem": problem}
    chosen = list(stimuli) + [st for st in STANDARD if st["name"] not in {s["name"] for s in stimuli}]
    if layout is None:                      # the container is not established: nothing is decoded or run
        report["runs"] = {st["name"]: {"status": "error", "problem": problem, "outputs": []} for st in chosen}
        report["classification"] = {"label": "unresolved(" + problem + ")", "evidence": [problem], "parameters": {}}
        return report
    report["container"].update({k: layout[k] for k in ("slot", "little", "entry", "n_p", "n_d")})
    if layout.get("headered"):
        report["container"]["header_consistent"] = layout["consistent"]
    ws, _ = words(data[:layout["slot"] * layout["n_p"]], layout["slot"], layout["little"])
    start = layout["slot"] * layout["n_p"]
    drom = [int.from_bytes(data[start + 2 * k: start + 2 * k + 2], "little" if layout["little"] else "big")
            for k in range((len(data) - start) // 2)]
    machine = Machine(ws, layout["n_p"], layout["n_d"], drom, layout["entry"])
    listing = [[at, show(ins)] for at, ins in sorted(machine.code.items())]
    spare = sorted(set(range(4 if layout.get("headered") else 0, layout["n_p"])) - set(machine.code) - set(machine.ext))
    unreachable = []
    for at in spare:
        try:
            unreachable.append([at, show(decode(ws, at, layout["n_p"]))])
        except Bad as bad:
            unreachable.append([at, bad.kind])
    problem = None if not machine.errors else describe(machine.errors[0])
    report["disassembly"] = {"errors": machine.errors, "listing": listing, "unreachable": unreachable, "problem": problem}
    if machine.errors:                       # a word the programme can reach does not decode: nothing runs
        report["runs"] = {st["name"]: {"status": "error", "problem": problem, "outputs": []} for st in chosen}
        report["classification"] = {"label": "unresolved(" + problem + ")", "evidence": [problem], "parameters": {}}
        return report
    runs, facts = {}, {}
    for st in chosen:
        run = machine.run(st["inputs"], st["params"])
        runs[st["name"]] = {"status": run["status"], "problem": run.get("problem"), "outputs": run["outputs"]}
        if keep_frames:
            runs[st["name"]]["frames"] = [[f["count"], f["events"]] for f in run["frames"]]
        facts[st["name"]] = tracefacts.facts(run["frames"], layout["n_d"])
    report["runs"], report["facts"] = runs, facts
    rom_reads = sorted({a for f in facts.values() for a in f["rom_read"]})
    report["kernel"] = kernel(machine)
    report["rom_values"] = {str(a): s16(machine.mem[a]) for a in rom_reads if machine.mem[a] is not None}
    report["classification"] = classify(chosen, facts, {k: v["outputs"] for k, v in runs.items()}, report["kernel"], rom_reads)
    return report


def self_test():
    """The decoder against words made up here, and the rules that refuse what does not decode or does not fit."""
    if show(decode([0x028004], 0, 1)) != "MOVE ADC, R4":
        raise RuntimeError("decode a MOVE")
    # found by the first qualification run: the outputs agreed while the listing said R0 for the accumulator form
    if show(decode([0x050400], 0, 1)) != "ADD R4, A" or show(decode([0x040400], 0, 1)) != "ADD R4, R0" \
            or show(decode([0x070400], 0, 1)) != "SUB R4, A":
        raise RuntimeError("the a bit decides between the accumulator and R0")
    if show(decode([0x40FFFF, 0x21], 0, 2)) != "JMP 0x0021" or decode([0x40FFFF, 0x21], 0, 2)[5] != 2:
        raise RuntimeError("decode a JMP and count its extension word")
    for ws, why in (([0x000000], "blank"), ([0x7F0000], "bit 6 set"), ([0x084108], "AND to A"), ([0x02FE00], "cut long immediate"),
                    ([0x021404], "mode on R4"), ([0x14FF05], "MAC without a source"), ([0x180401], "MACP with R4")):
        try:
            decode(ws, 0, len(ws))
            raise RuntimeError("accepted a word that is not an instruction: %s" % why)
        except Bad as bad:
            if ws == [0x02FE00] and bad.kind != "truncated":
                raise RuntimeError("a long immediate as the last word is truncated, not invalid")
    # a headered image: entry 4, eight program words (the header and four of padding), one data word
    data = bytes([0, 0, 4, 0, 0, 8, 0, 0, 1, 0, 0, 0]) + bytes([0xFF] * 12) + bytes(2)
    layout, problem, _ = container(data)
    if layout is None or (layout["entry"], layout["n_p"], layout["n_d"]) != (4, 8, 1):
        raise RuntimeError("a consistent header gives the map: %r %r" % (layout, problem))
    if "truncated" not in (container(data[:-1])[1] or ""):
        raise RuntimeError("a byte short is a truncated image")
    if "inconsistent header" not in (container(data + bytes(3))[1] or ""):
        raise RuntimeError("three bytes long is an inconsistent header")
    text = analyse(data)
    if text["classification"]["label"] != "unresolved(invalid instruction at 0x0004: opcode 0x7F is not an instruction)":
        raise RuntimeError("a reachable word that does not decode is unresolved: %r" % text["classification"])
    # found the hard way: the first version of this loop never ended on code that runs off the end
    code, ext, errors = disasm([0x028004, 0x7F0000, 0x20FF81, 0x40FFFF, 0x0000], 0, 5)
    if sorted(code) != [0, 2, 3] or ext != {4} or [e[:2] for e in errors] != [[1, "invalid"]]:
        raise RuntimeError("a word that does not decode is reported once, and the words after it are listed: %r %r" % (sorted(code), errors))
    code, ext, errors = disasm([0x028004, 0x20FF81], 0, 2)
    if sorted(code) != [0, 1] or [e[:2] for e in errors] != [[2, "truncated"]]:
        raise RuntimeError("code that runs off the end of program space is a truncation, said once: %r" % errors)
    # no header: the programme is three words, a jump back and its extension word, then one data word
    plain = bytes.fromhex("024500" + "021005" + "020581" + "40ffff" + "000000" + "1234")
    found = container(plain)[0]
    if not found or (found["n_p"], found["n_d"], found.get("headered")) != (5, 1, False):
        raise RuntimeError("a headerless image is mapped by where its code closes: %r" % (found,))
    loop = bytes.fromhex("000004" "000008" "000001" "000000" "028004" "020481" "40ffff" "000004" "1234")
    if "truncated" not in (container(loop[:-1])[1] or ""):
        raise RuntimeError("a headered image one byte short is truncated, not read as headerless: %r" % (container(loop[:-1]),))
    # the same trace facts for a feedback comb and a feed-forward echo: only the kernel's data flow tells them apart
    loop_kernel = ["MOVE FRAME, R4", "AND #1, R4", "BEQ 0x000C", "MOVE ADC, R4", "MOVE (R2), R5", "MOVE R4, A", "MAC R6, R5",
                   "STR R7", "MOVE R7, (R2)+", "MOVE R7, DAC"]
    echo_kernel = loop_kernel[:8] + ["MOVE R4, (R2)+", "MOVE R7, DAC"]
    copy_kernel = ["MOVE (R1)+, R7", "MOVE R7, (R2)+", "STR DAC"]
    if fed_back(loop_kernel) != "R7" or fed_back(echo_kernel) is not None or fed_back(copy_kernel) is not None:
        raise RuntimeError("the instruction-level sign of feedback")
    facts = {"impulse": {"frames": 64, "io": {"R ADC": 64, "W DAC": 64}, "memory_read": list(range(768, 773)),
                         "memory_write": list(range(768, 773)), "state": [], "delays": [[a, 5] for a in range(768, 773)],
                         "rewrite_gaps": {a: [5] for a in range(768, 773)}, "count_runs": {}, "rom_read": [65535]}}
    echo_train = [8000] + [0] * 4 + [6000] + [0] * 4 + [4500] + [0] * 4 + [3375] + [0] * 48
    one = [{"name": "impulse", "inputs": [8000] + [0] * 63}]
    found = classify(one, facts, {"impulse": echo_train}, loop_kernel, [65535])
    if found["label"] != "feedback_comb" or found["parameters"] != {"delay": 5, "loop_gain": "3/4"}:
        raise RuntimeError("a recirculation the kernel shows is a feedback comb: %r" % found)
    unproven = classify(one, facts, {"impulse": echo_train}, echo_kernel, [65535])
    if unproven["label"] != "fir":
        raise RuntimeError("the same response without feedback in the kernel is not called feedback: %r" % unproven)
    two = dict(facts, impulse=dict(facts["impulse"], state=[256, 257], delays=[[256, 0], [257, 0]]))
    decay = [2399, 1679, 1175, 822] + [0] * 60
    if classify(one, two, {"impulse": decay}, loop_kernel, [])["label"] != "recursive_filter":
        raise RuntimeError("two words of state are not one pole")
    print("analyze: self-test passed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Analyse one FX16 ROM image from its bytes alone.")
    parser.add_argument("image", nargs="?")
    parser.add_argument("--stimuli", help="a JSON list of stimuli; the standard set is used without it")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test and not args.image:
        self_test()
    elif args.image and not args.self_test:
        chosen = json.loads(pathlib.Path(args.stimuli).read_text()) if args.stimuli else STANDARD
        print(json.dumps(analyse(pathlib.Path(args.image).read_bytes(), chosen), indent=1, default=str))
    else:
        parser.error("give an image or --self-test")
