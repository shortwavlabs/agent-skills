"""FX16 assembler and ROM-image builder: the grader's side of the F00 qualification.

It turns the fixture sources into program words and ROM files, exactly as isa.md defines them. Nothing here decodes
a file: decoding is the analyst's job and lives in analyze.py, which does not import this module.
Standard library only.
"""
import hashlib
import re

OPCODES = {"MOVE": 0x01, "ADD": 0x02, "SUB": 0x03, "AND": 0x04, "OR": 0x05, "LSR": 0x06, "ASL": 0x07, "NEG": 0x08,
           "CMP": 0x09, "MAC": 0x0A, "MPY": 0x0B, "MACP": 0x0C, "STR": 0x10, "STA": 0x11, "SAT": 0x12, "CLR": 0x13,
           "RND": 0x14, "JMP": 0x20, "JSR": 0x21, "RTS": 0x22, "BEQ": 0x24, "BNE": 0x25, "BLT": 0x26, "BGE": 0x27,
           "BVS": 0x28, "BVC": 0x29, "BCS": 0x2A, "BCC": 0x2B}
SFRS = "ADC DAC FRAME PARAM PARAMSEL PFLAG X Y B0 B1 B2 B3 M0 M1 M2 M3".split()
UNARY = {"LSR", "ASL", "NEG", "STR", "STA"}            # one operand, in the destination field
BARE = {"SAT", "CLR", "RND", "RTS"}                     # no operand
JUMPS = {"JMP", "JSR", "BEQ", "BNE", "BLT", "BGE", "BVS", "BVC", "BCS", "BCC"}
ON_A = {"ADD", "SUB"}                                   # may have a = 1
TWO_SOURCES = {"MAC", "MPY"}
NONE, LONG = 0xFF, 0xFE
PAD = 0xFFFFFF                                          # unused program words


class AsmError(Exception):
    pass


def number(text):
    if re.fullmatch(r"0x[0-9A-Fa-f]+", text):
        return int(text, 16)
    if re.fullmatch(r"\d+", text):
        return int(text)
    return None


def is_long(text):
    return text.startswith("#0x") or (text.startswith("#") and number(text[1:]) is None)


def operand(text, symbols, role):
    """One operand: (field byte, extension words, canonical text). role: src, dst or address."""
    m = re.fullmatch(r"\(R([0-3])\)([+-])?", text)
    if m:
        mode = {"+": 1, "-": 2, None: 3}[m.group(2)]
        return (mode << 4) | int(m.group(1)), [], text
    if re.fullmatch(r"R[0-7]", text):
        return int(text[1]), [], text
    if text == "A":
        return 8, [], text
    if text == "SR":
        return 9, [], text
    m = re.fullmatch(r"#(0x[0-9A-Fa-f]{1,4}|\d+)", text)
    if m:
        value = number(m.group(1))
        if m.group(1).startswith("0x"):
            return LONG, [value], "#0x%04X" % value
        if value > 63:
            raise AsmError("an immediate above 63 is written in hexadecimal: " + text)
        return 0x40 | value, [], "#%d" % value
    m = re.fullmatch(r"#([A-Za-z_][A-Za-z0-9_]*)", text)
    if m:
        if m.group(1) not in symbols:
            raise AsmError("unknown symbol: " + text)
        value = symbols[m.group(1)]
        return LONG, [value], "#0x%04X" % value
    if text in SFRS:
        return 0x80 | SFRS.index(text), [], text
    if role == "address" and re.fullmatch(r"(0x[0-9A-Fa-f]+|[A-Za-z_][A-Za-z0-9_]*)", text):
        value = symbols[text] if text in symbols else number(text)
        if value is None or value > 0xFFFF:
            raise AsmError("unknown address: " + text)
        return None, [value], "0x%04X" % value
    raise AsmError("not an operand: " + text)


def writable(code):
    return code is not None and not (code == LONG or 0x40 <= code <= 0x7F)


def encode(mnemonic, operands, symbols):
    """One instruction: (words, canonical text)."""
    op, a, ext = OPCODES[mnemonic], 0, []
    if mnemonic in BARE:
        if operands:
            raise AsmError(mnemonic + " takes no operand")
        x, d, text = NONE, NONE, mnemonic
    elif mnemonic in JUMPS:
        if len(operands) != 1:
            raise AsmError(mnemonic + " takes one address")
        _, ext, shown = operand(operands[0], symbols, "address")
        x, d, text = NONE, NONE, mnemonic + " " + shown
    elif mnemonic == "MACP":
        if len(operands) != 2 or any(not re.fullmatch(r"R[0-3]", o) for o in operands):
            raise AsmError("MACP takes R0..R3, R0..R3")
        x, d, text = int(operands[0][1]), int(operands[1][1]), "MACP %s, %s" % tuple(operands)
    elif mnemonic in UNARY:
        if len(operands) != 1:
            raise AsmError(mnemonic + " takes one operand")
        d, ext, shown = operand(operands[0], symbols, "dst")
        if not writable(d) or d in (8, 9) and mnemonic != "MOVE":
            raise AsmError("an immediate, A or SR is not this destination")
        x, text = NONE, mnemonic + " " + shown
    else:
        if len(operands) != 2:
            raise AsmError(mnemonic + " takes two operands")
        x, ext, sx = operand(operands[0], symbols, "src")
        d, ext2, sd = operand(operands[1], symbols, "src" if mnemonic in TWO_SOURCES else "dst")
        ext = ext + ext2
        if mnemonic in TWO_SOURCES:
            if not writable(d) and d is not None or d is None or 0x40 <= d <= 0x7F:
                pass                                   # a short immediate is a second source; a long one is not
            if d in (LONG, NONE) or d is None:
                raise AsmError("second source: register, memory, special register or short immediate")
        elif not writable(d):
            raise AsmError("an immediate is not a destination")
        if operands[1] == "A" and mnemonic in ON_A:
            a, d, sd = 1, 0x00, "A"
        elif operands[1] in ("A", "SR") and mnemonic not in ("MOVE", "CMP"):
            raise AsmError(mnemonic + " writes neither A nor SR")
        text = "%s %s, %s" % (mnemonic, sx, sd)
    return [(op << 17) | (a << 16) | (x << 8) | d] + ext, text


class Program:
    """A placed and encoded fixture source."""

    def __init__(self, entry, n_p, n_d, words_p, words_d, listing, symbols, headered):
        self.entry, self.n_p, self.n_d = entry, n_p, n_d
        self.words_p, self.words_d, self.listing, self.symbols = words_p, words_d, listing, symbols
        self.headered = headered

    def image(self, slot=3, little=False):
        """ROM bytes: program words in slots of `slot` bytes (zero-padded), then the data ROM words."""
        out = bytearray()
        for w in self.words_p:
            out += word_bytes(w, 3, little) + bytes(slot - 3)
        for w in self.words_d:
            out += word_bytes(w, 2, little)
        return bytes(out)


def word_bytes(w, width, little=False):
    b = bytes([(w >> (8 * (width - 1 - k))) & 0xFF for k in range(width)])
    return b[::-1] if little else b


def assemble(text, headered=True):
    """Two passes: place, then encode. Without a header the source is moved down by the header's four words."""
    items, drom, labels, section, org = [], [], [], "p", (4 if headered else 0)
    for raw in text.splitlines():
        line = raw.split(";", 1)[0].strip()
        while line:
            m = re.match(r"^([A-Za-z_][A-Za-z0-9_]*):\s*(.*)$", line)
            if not m:
                break
            if any(l[0] == m.group(1) for l in labels):
                raise AsmError("label defined twice: " + m.group(1))
            labels.append((m.group(1), len(items), len(drom), section))
            line = m.group(2).strip()
        if not line:
            continue
        parts = line.split(None, 1)
        head, rest = parts[0].upper(), (parts[1].strip() if len(parts) > 1 else "")
        if head == ".ORG":
            value = number(rest)
            if value is None or value < (4 if headered else 4):
                raise AsmError("a programme starts at word 4 or later")
            org = value - (0 if headered else 4)
            continue
        if head == ".DROM":
            if section != "p":
                raise AsmError(".drom appears twice")
            section = "d"
            continue
        if head == ".DW":
            values = [v.strip() for v in rest.split(",")]
            if section == "p":
                items.append(["data", org, values])
                org += len(values)
            else:
                drom.extend(values)
            continue
        if head.startswith("."):
            raise AsmError("unknown directive " + head)
        if head not in OPCODES:
            raise AsmError("unknown instruction " + head)
        if section != "p":
            raise AsmError("an instruction after .drom: " + line)
        operands = [o.strip() for o in rest.split(",")] if rest else []
        size = 1 + sum(1 for o in operands if is_long(o)) + (1 if head in JUMPS and head != "RTS" else 0)
        items.append(["code", org, head, operands])
        org += size
    n_d = len(drom)
    symbols = {}
    for name, index, dindex, where in labels:
        if where == "d":
            if dindex >= n_d:
                raise AsmError("a data label must name a data word: " + name)
            symbols[name] = 0x10000 - n_d + dindex
        else:
            if index >= len(items):
                raise AsmError("a label must be followed by an instruction or a word: " + name)
            symbols[name] = items[index][1]
    words_p, listing = {}, []
    for item in items:
        if item[0] == "code":
            ws, shown = encode(item[2], item[3], symbols)
            listing.append({"addr": item[1], "words": ws, "text": shown})
            for k, w in enumerate(ws):
                words_p[item[1] + k] = w
        else:
            for k, v in enumerate(item[2]):
                w = symbols[v] if v in symbols else number(v)
                if w is None or not 0 <= w <= 0xFFFFFF:
                    raise AsmError("bad data word " + v)
                words_p[item[1] + k] = w
                listing.append({"addr": item[1] + k, "words": [w], "text": ".dw 0x%06X" % w})
    n_p = max(words_p) + 1
    for gap in range(n_p):
        words_p.setdefault(gap, PAD)
    words_d = []
    for v in drom:
        w = symbols[v] if v in symbols else number(v)
        if w is None or not 0 <= w <= 0xFFFF:
            raise AsmError("bad data ROM word " + v)
        words_d.append(w)
    if "start" not in symbols:
        raise AsmError("no start label")
    if headered:
        if any(a < 4 for a in words_p if words_p[a] != PAD):
            raise AsmError("a headered programme starts at word 4")
        words_p[0], words_p[1], words_p[2], words_p[3] = symbols["start"], n_p, n_d, 0
    return Program(symbols["start"], n_p, n_d, [words_p[a] for a in range(n_p)], words_d, listing, symbols, headered)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def self_test():
    """The assembler's own small fixtures; raises on the first fault."""
    # each value below is worked out by hand from the bit layout of isa.md, section 2
    if encode("MOVE", ["ADC", "R4"], {}) != ([0x028004], "MOVE ADC, R4"):
        raise RuntimeError("encode MOVE ADC, R4")
    if encode("JMP", ["loop"], {"loop": 0x21}) != ([0x40FFFF, 0x21], "JMP 0x0021"):
        raise RuntimeError("encode JMP")
    if encode("ADD", ["#0x1234", "A"], {})[0] != [0x05FE00, 0x1234]:
        raise RuntimeError("encode ADD with a long immediate")
    text = ("start:  MOVE #0x0200, R0\nloop:   MOVE ADC, R4\n        MAC (R1)+, R5\n        STR DAC\n"
            "        JMP loop\n        .drom\nc:     .dw 1, 2\n")
    p = assemble(text)
    if (p.entry, p.n_p, p.n_d, p.symbols["c"]) != (4, 11, 2, 0xFFFE):
        raise RuntimeError("place a small programme: %r" % ((p.entry, p.n_p, p.n_d, p.symbols["c"]),))
    if len(p.image()) != 3 * p.n_p + 2 * p.n_d or p.words_p[0] != 4 or p.words_p[2] != 2:
        raise RuntimeError("header and packing")
    q = assemble(text, headered=False)
    if (q.entry, q.n_p, q.n_d, len(q.image())) != (0, 7, 2, 25) or q.words_p[0] != 0x02FE00:
        raise RuntimeError("headerless programme")
    for bad in (lambda: encode("AND", ["#1", "A"], {}), lambda: encode("AND", ["#1", "SR"], {}),
                lambda: encode("ADD", ["#1", "SR"], {}), lambda: encode("STR", ["A"], {}),
                lambda: encode("MOVE", ["#64", "R1"], {}),
                lambda: encode("STR", ["#1"], {}), lambda: encode("MACP", ["R4", "R1"], {}),
                lambda: encode("RTS", ["x"], {}), lambda: encode("MAC", ["R1", "#0x1000"], {})):
        try:
            bad()
        except AsmError:
            continue
        raise RuntimeError("an invalid form was accepted")
    print("fx16: self-test passed")


if __name__ == "__main__":
    self_test()
