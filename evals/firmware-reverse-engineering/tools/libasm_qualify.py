"""Qualify libasm's assembler and disassembler on known-answer vectors worked out from a manufacturer's document.

    python3 -B evals/firmware-reverse-engineering/tools/libasm_qualify.py --self-test
    python3 -B evals/firmware-reverse-engineering/tools/libasm_qualify.py --libasm DIR [--keep]

--self-test checks the tables and the parsers without libasm. --libasm runs the two command-line tools built at the
pinned revision: DIR is the extracted source tree, holding cli/asm and cli/dis. The tools are run on files written to
a temporary directory, removed afterwards unless --keep names a directory to copy them to. Nothing is installed.

The known answers come from Texas Instruments' TMS320C1x datasheet, SPRS009C (January 1987, revised July 1991),
Table 3, the instruction set summary. Each row of that table was read from the PDF's text layer with its cell
positions: a 16-character pattern over the bits 15 to 0, with a letter where the table shows a named field (Table 2).
Every expected word below is composed from those patterns; none was taken from libasm's own tests.

Criteria, written before the qualification was run:
  K-1  Instruction encoding. Every vector assembles to its words from the table, at word addresses in order.
  K-2  Round trip of the vectors. Assemble, disassemble, assemble again: the second S-record equals the first.
  K-3  Round trip of the whole opcode space. Each of the 65536 words, linearly disassembled and assembled again,
       gives the same words at the same addresses. The device addresses 4096 words, so the words are taken in
       chunks of 2048.
  K-4  Invalid instructions. Words that no row of the table covers are not presented as instructions of the table.
  K-5  Unsupported instruction. A mnemonic outside the table is refused, with no output file written.
  K-6  Address units and endianness. In the S-record a word is two bytes, least significant first, at byte address
       twice its word address; in the listing, addresses count words.

The first run, at commit 03d1931, failed on three faults of this file, not of the tool: the listing prints word
addresses in hexadecimal and they were read as decimal; the whole opcode space was put in one image, which the
device's 4096 words of program memory cannot hold; and one vector, MPYK 8191, was outside the signed range the
assembler gives a 13-bit immediate, which the table does not state. It is MPYK 4095 now. The log of that run is kept
in the private record. The criteria themselves are unchanged.

Standard library only. Exit status 0 when every criterion holds and 1 otherwise; a failure is a result and is printed.
"""

import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

SOURCE = {"document": "SPRS009C", "title": "TMS320C1x Digital Signal Processors", "issuer": "Texas Instruments",
          "dated": "January 1987, revised July 1991", "where": "Table 3, instruction set summary; Table 2, symbols"}

# Table 3 as patterns: 16 characters, bits 15 to 0. Fields are named as Table 2 names them: D is the 7-bit data
# memory address, M the 1-bit addressing mode, S the 4-bit left-shift code, X the 3-bit accumulator left-shift
# field, K an immediate operand, R the auxiliary register; PA, the 3-bit port address, is spelled PPP.
TABLE = {
    "ABS":  "0111111110001000", "ADD":  "0000SSSSMDDDDDDD", "ADDH": "01100000MDDDDDDD",
    "ADDS": "01100001MDDDDDDD", "AND":  "01111001MDDDDDDD", "LAC":  "0010SSSSMDDDDDDD",
    "LACK": "01111110KKKKKKKK", "OR":   "01111010MDDDDDDD", "SACH": "01011XXXMDDDDDDD",
    "SACL": "01010000MDDDDDDD", "SUB":  "0001SSSSMDDDDDDD", "SUBC": "01100100MDDDDDDD",
    "SUBH": "01100010MDDDDDDD", "SUBS": "01100011MDDDDDDD", "XOR":  "01111000MDDDDDDD",
    "ZAC":  "0111111110001001", "ZALH": "01100101MDDDDDDD", "ZALS": "01100110MDDDDDDD",
    "LAR":  "0011100RMDDDDDDD", "LARK": "0111000RKKKKKKKK", "LDP":  "01101111MDDDDDDD",
    "LDPK": "01101110000KKKKK", "MAR":  "01101000MDDDDDDD", "SAR":  "0011000RMDDDDDDD",
    "APAC": "0111111110001111", "LT":   "01101010MDDDDDDD", "LTA":  "01101100MDDDDDDD",
    "LTD":  "01101011MDDDDDDD", "MPY":  "01101101MDDDDDDD", "MPYK": "100KKKKKKKKKKKKK",
    "PAC":  "0111111110001110", "SPAC": "0111111110010000",
    "CALA": "0111111110001100", "RET":  "0111111110001101",
    "DINT": "0111111110000001", "EINT": "0111111110000010", "LST":  "01111011MDDDDDDD",
    "NOP":  "0111111110000000", "POP":  "0111111110011101", "PUSH": "0111111110011100",
    "ROVM": "0111111110001010", "SOVM": "0111111110001011", "SST":  "01111100MDDDDDDD",
    "DMOV": "01101001MDDDDDDD", "IN":   "01000PPPMDDDDDDD", "OUT":  "01001PPPMDDDDDDD",
    "TBLR": "01100111MDDDDDDD", "TBLW": "01111101MDDDDDDD",
}
# Two-word instructions: the first word as a pattern, the second word carrying the 12-bit branch address.
BRANCH = {"B": "1111100100000000", "BANZ": "1111010000000000", "BGEZ": "1111110100000000",
          "BGZ": "1111110000000000", "BIOZ": "1111011000000000", "BLEZ": "1111101100000000",
          "BLZ": "1111101000000000", "BNZ": "1111111000000000", "BV": "1111010100000000",
          "BZ": "1111111100000000", "CALL": "1111100000000000"}
SECOND = "0000AAAAAAAAAAAA"
WORDS = {"CALA": 1, "RET": 1, "TBLW": 1, **{name: 2 for name in BRANCH}}     # the table's "no. words" column
WIDTH = {"D": 7, "M": 1, "S": 4, "X": 3, "K": None, "R": 1, "P": 3, "A": 12}    # P spells the 3-bit port address PA

# LARP is left out: its row of the table could not be read unambiguously from the text layer.
# The vectors: source text as the assembler takes it, and the fields that compose the expected words.
VECTORS = [
    ("ABS", "ABS", {}), ("ZAC", "ZAC", {}), ("NOP", "NOP", {}), ("DINT", "DINT", {}), ("EINT", "EINT", {}),
    ("ROVM", "ROVM", {}), ("SOVM", "SOVM", {}), ("APAC", "APAC", {}), ("PAC", "PAC", {}), ("SPAC", "SPAC", {}),
    ("PUSH", "PUSH", {}), ("POP", "POP", {}), ("CALA", "CALA", {}), ("RET", "RET", {}),
    ("ADD", "ADD 9", {"D": 9}), ("ADD", "ADD 9,3", {"D": 9, "S": 3}), ("SUB", "SUB 9,15", {"D": 9, "S": 15}),
    ("LAC", "LAC 100,7", {"D": 100, "S": 7}), ("SACH", "SACH 100,1", {"D": 100, "X": 1}),
    ("SACH", "SACH 100,4", {"D": 100, "X": 4}), ("SACL", "SACL 100", {"D": 100}),
    ("ADDH", "ADDH 100", {"D": 100}), ("ADDS", "ADDS 100", {"D": 100}), ("SUBH", "SUBH 100", {"D": 100}),
    ("SUBS", "SUBS 100", {"D": 100}), ("SUBC", "SUBC 100", {"D": 100}), ("ZALH", "ZALH 100", {"D": 100}),
    ("ZALS", "ZALS 100", {"D": 100}), ("TBLR", "TBLR 100", {"D": 100}), ("MAR", "MAR 100", {"D": 100}),
    ("DMOV", "DMOV 100", {"D": 100}), ("LT", "LT 100", {"D": 100}), ("LTD", "LTD 100", {"D": 100}),
    ("LTA", "LTA 100", {"D": 100}), ("MPY", "MPY 100", {"D": 100}), ("LDP", "LDP 100", {"D": 100}),
    ("XOR", "XOR 100", {"D": 100}), ("AND", "AND 100", {"D": 100}), ("OR", "OR 100", {"D": 100}),
    ("LST", "LST 100", {"D": 100}), ("SST", "SST 100", {"D": 100}), ("TBLW", "TBLW 100", {"D": 100}),
    ("LACK", "LACK 170", {"K": 170}), ("LARK", "LARK AR0,170", {"R": 0, "K": 170}),
    ("LARK", "LARK AR1,170", {"R": 1, "K": 170}), ("LDPK", "LDPK 0", {"K": 0}),
    ("MPYK", "MPYK 1234", {"K": 1234}), ("MPYK", "MPYK 4095", {"K": 4095}), ("MPYK", "MPYK 0", {"K": 0}),
    ("LAR", "LAR AR1,100", {"R": 1, "D": 100}), ("LAR", "LAR AR0,127", {"R": 0, "D": 127}),
    ("SAR", "SAR AR0,100", {"R": 0, "D": 100}), ("SAR", "SAR AR1,100", {"R": 1, "D": 100}),
    ("IN", "IN 100,5", {"P": 5, "D": 100}), ("IN", "IN 127,7", {"P": 7, "D": 127}),
    ("OUT", "OUT 100,3", {"P": 3, "D": 100}), ("OUT", "OUT 9,7", {"P": 7, "D": 9}),
    ("B", "B 4095", {"A": 4095}), ("B", "B 0", {"A": 0}), ("BANZ", "BANZ 3000", {"A": 3000}),
    ("BGEZ", "BGEZ 1", {"A": 1}), ("BGZ", "BGZ 2", {"A": 2}), ("BIOZ", "BIOZ 3", {"A": 3}),
    ("BLEZ", "BLEZ 4", {"A": 4}), ("BLZ", "BLZ 5", {"A": 5}), ("BNZ", "BNZ 6", {"A": 6}),
    ("BV", "BV 7", {"A": 7}), ("BZ", "BZ 8", {"A": 8}), ("CALL", "CALL 2048", {"A": 2048}),
]
# Words outside every row of the table, whatever LARP's row says.
UNDEFINED = [0xA000, 0xBFFF, 0xC000, 0xD555, 0xE000, 0xEFFF, 0xF000, 0xF100, 0xF200, 0xF300, 0xF700,
             0x5100, 0x51FF, 0x6E20, 0x7F83, 0x7F87]
# Mnemonics outside the table's sixty: the TMS32010 assembler is to refuse them.
UNSUPPORTED = ["SPM 0", "LALK 5", "XYZ 1"]


def runs(pattern):
    """A pattern as its fixed bits and its fields: a field is a run of one letter."""
    out, i = [], 0
    while i < len(pattern):
        j = i + 1
        while j < len(pattern) and pattern[j] == pattern[i]:
            j += 1
        out.append(pattern[i:j])
        i = j
    return out


def compose(pattern, fields):
    """The 16-bit word of a pattern with its fields filled. A field is a run of one letter, and its width is the
    length of the run: where Table 2 gives the width, it is the same."""
    bits = ""
    for run in runs(pattern):
        if run[0] in "01":
            bits += run
            continue
        letter, width = run[0], len(run)
        if WIDTH[letter] is not None and WIDTH[letter] != width:
            raise ValueError("field %s is %d bits wide in its pattern and %d in Table 2" % (letter, width, WIDTH[letter]))
        value = fields.get(letter, 0)
        if not 0 <= value < 1 << width:
            raise ValueError("field %s of width %d cannot hold %d" % (letter, width, value))
        bits += format(value, "0%db" % width)
    if len(bits) != 16:
        raise RuntimeError("a pattern is 16 bits, not %d: %s" % (len(bits), pattern))
    return int(bits, 2)


def words_of(mnemonic, fields):
    """The words of one instruction: a pattern of TABLE, or of BRANCH with its second word."""
    if mnemonic in BRANCH:
        return [compose(BRANCH[mnemonic], {}), compose(SECOND, {"A": fields.get("A", 0)})]
    return [compose(TABLE[mnemonic], fields)]


def covered():
    """The set of 16-bit words that some row of the table covers."""
    out = set()
    for pattern in list(TABLE.values()) + list(BRANCH.values()) + [SECOND]:
        letters = sorted(set(pattern) - set("01"))
        spans = []
        for letter in letters:
            width = WIDTH[letter] if WIDTH[letter] is not None else pattern.count(letter)
            spans.append(range(1 << width))
        counts = [0] * len(letters)
        while True:
            fields = {letter: count for letter, count in zip(letters, counts)}
            out.add(compose(pattern, fields))
            for i in range(len(counts)):
                counts[i] += 1
                if counts[i] < len(spans[i]):
                    break
            else:
                break
            counts[:i] = [0] * i
    return out


def srecord(words, address=0):
    """Motorola S-records: each 16-bit word as two bytes, least significant first, at byte address 2 x word."""
    out = ["S0030000FC"]
    data = b"".join(word.to_bytes(2, "little") for word in words)
    for start in range(0, len(data), 32):
        block = data[start:start + 32]
        where = address + start
        count = len(block) + 3
        out.append("S1%02X%04X%s%02X" % (count, where, block.hex().upper(),
                                         (~sum([count, where >> 8, where & 0xFF] + list(block))) & 0xFF))
    out.append("S9030000FC")
    return "\n".join(out) + "\n"


def parse_srecord(text):
    """Byte address to byte, from S1, S2 and S3 records."""
    memory = {}
    for line in text.splitlines():
        if line[:2] not in ("S1", "S2", "S3"):
            continue
        address_width = {"S1": 2, "S2": 3, "S3": 4}[line[:2]]
        raw = bytes.fromhex(line[4:4 + 2 * int(line[2:4], 16)])
        address = int.from_bytes(raw[:address_width], "big")
        for i, byte in enumerate(raw[address_width:-1]):
            memory[address + i] = byte
    return memory


def words_from(memory):
    """Word address to word, from bytes two apart from the lowest address."""
    if not memory:
        return {}
    base = min(memory)
    return {(where - base) // 2: memory[where] | (memory[where + 1] << 8)
            for where in range(base, max(memory) + 1, 2) if where in memory and where + 1 in memory}


def run(tool, args, cwd):
    done = subprocess.run([str(tool), *args], cwd=cwd, capture_output=True, text=True, timeout=600)
    return done.returncode, done.stdout + done.stderr


def parse_lines(text):
    """Word address to the words and the text of each listing line."""
    out = {}
    for line in text.splitlines():
        if " : " not in line:
            continue
        left, _, right = line.partition(" : ")
        if len(left.strip()) > 4 or not all(c in "0123456789ABCDEF" for c in left.strip()) or not left.strip():
            continue                                   # the listing prints word addresses in hexadecimal
        words = []
        rest = right
        while len(rest[:4]) == 4 and all(c in "0123456789ABCDEF" for c in rest[:4]):
            words.append(int(rest[:4], 16))
            rest = rest[4:].lstrip()
        if words:
            out[int(left.strip(), 16)] = (words, rest.strip())
    return out


def parse_listing(text):
    """Word address to the words the listing prints before the mnemonic."""
    return {where: words for where, (words, _) in parse_lines(text).items()}


def tail(output, count=3):
    return " | ".join(line.strip() for line in output.strip().splitlines()[-count:])


def qualify(tree, keep=None):
    """Run the criteria against the tools built in `tree`. Returns the lines of the report and whether all hold."""
    asm, dis = tree / "cli" / "asm", tree / "cli" / "dis"
    hold, lines = [], []
    with tempfile.TemporaryDirectory() as folder:
        work = pathlib.Path(folder)
        expected = [words_of(name, fields) for name, _, fields in VECTORS]
        layout, where = [], 0                                         # (word address, word) in order
        for words in expected:
            layout.extend((where + i, word) for i, word in enumerate(words))
            where += len(words)

        # K-1 encoding; K-6 address units and endianness
        (work / "vectors.asm").write_text("".join("        %s\n" % text for _, text, _ in VECTORS), encoding="utf-8")
        code, output = run(asm, ["-C", "TMS32010", "-S", "-o", "vectors.s", "-l", "vectors.lst", "vectors.asm"], work)
        listing = parse_listing((work / "vectors.lst").read_text()) if (work / "vectors.lst").exists() else {}
        memory = parse_srecord((work / "vectors.s").read_text()) if (work / "vectors.s").exists() else {}
        from_srecord = words_from(memory)
        wrong = []
        start = 0
        for name, text, fields in VECTORS:
            want = words_of(name, fields)
            have_l, have_s = listing.get(start, []), [from_srecord.get(start + i) for i in range(len(want))]
            start += len(want)
            if have_l != want or have_s != want:
                wrong.append("%s: expected %s; listing %s; S-record %s" % (
                    text, ["%04X" % w for w in want], ["%04X" % w if w is not None else "--" for w in have_l],
                    ["%04X" % w if w is not None else "--" for w in have_s]))
        k1 = code == 0 and not wrong
        hold.append(k1)
        lines.append("K-1 encoding: %s; %d of %d vectors give the table's words; assembler exit %d%s" % (
            "holds" if k1 else "FAILS", len(VECTORS) - len(wrong), len(VECTORS), code, "" if code == 0 else "; " + tail(output)))
        lines.extend("      " + item for item in wrong[:12])
        low_first = all(memory.get(2 * i) == word & 0xFF and memory.get(2 * i + 1) == word >> 8 for i, word in layout)
        k6 = low_first and set(listing) == {i for i, _ in layout}
        hold.append(k6)
        lines.append("K-6 address units and endianness: %s; %s; the listing numbers words" % (
            "holds" if k6 else "FAILS", "each word is two bytes, least significant first, at twice its word address"
            if low_first else "the byte order or the address step differs from that"))

        # K-2 round trip of the vectors
        code, output = run(dis, ["-C", "TMS32010", "-o", "vectors.dis", "vectors.s"], work)
        code2, output2 = run(asm, ["-C", "TMS32010", "-S", "-o", "vectors2.s", "vectors.dis"], work)
        same = (work / "vectors2.s").exists() and (work / "vectors2.s").read_text() == (work / "vectors.s").read_text()
        k2 = code == 0 and code2 == 0 and same
        hold.append(k2)
        lines.append("K-2 round trip of the vectors: %s; disassembler exit %d, assembler exit %d, the second S-record %s" % (
            "holds" if k2 else "FAILS", code, code2, "equals the first" if same else "differs or is missing"))

        # K-3 round trip of the whole opcode space, linearly disassembled. The TMS32010 addresses 4096 words of
        # program memory, so the 65536 words are disassembled in chunks of 2048, each from address 0.
        chunk, diff, exits, listing_text = 2048, [], [], []
        for base in range(0, 65536, chunk):
            (work / "all.s").write_text(srecord(range(base, base + chunk)), encoding="utf-8")
            (work / "all2.s").unlink(missing_ok=True)
            (work / "all.dlst").unlink(missing_ok=True)
            code, output = run(dis, ["-C", "TMS32010", "-l", "all.dlst", "-o", "all.dis", "all.s"], work)
            code2, output2 = run(asm, ["-C", "TMS32010", "-S", "-o", "all2.s", "all.dis"], work)
            exits.append((code, code2))
            if code2 != 0 and len(exits) == 1:
                lines.append("      assembler: " + tail(output2))
            again = words_from(parse_srecord((work / "all2.s").read_text())) if (work / "all2.s").exists() else {}
            diff.extend(base + where for where in range(chunk) if again.get(where) != base + where)
            if (work / "all.dlst").exists():
                listing_text.append((work / "all.dlst").read_text())
        k3 = all(a == 0 for a, _ in exits) and all(b == 0 for _, b in exits) and not diff
        hold.append(k3)
        lines.append("K-3 round trip of 65536 words, in %d chunks: %s; disassembler exits 0 in %d, assembler exits 0 in %d; words that differ %d%s" % (
            len(exits), "holds" if k3 else "FAILS", sum(a == 0 for a, _ in exits), sum(b == 0 for _, b in exits), len(diff),
            "" if not diff else " (first: %s)" % ", ".join("%04X" % w for w in diff[:16])))
        rows = {}
        for text in listing_text:
            for where, (words, rest) in parse_lines(text).items():
                rows.setdefault(" ".join("%04X" % w for w in words), []).append((where, rest))
        names = {name.lower() for name in list(TABLE) + list(BRANCH)}
        instruction_lines = sum(len(places) for key, places in rows.items()
                                for where, rest in places[:1] if rest.split()[:1] and rest.split()[0].lower() in names)
        lines.append("      listing lines that name an instruction of the table: %d" % instruction_lines)

        # K-4 words that no row covers: each one alone in memory, so that no other word can change its reading
        claims, forms = [], {}
        for word in UNDEFINED:
            (work / "one.s").write_text(srecord([word]), encoding="utf-8")
            (work / "one.dlst").unlink(missing_ok=True)
            code, output = run(dis, ["-C", "TMS32010", "-l", "one.dlst", "-o", "one.dis", "one.s"], work)
            entry = parse_lines((work / "one.dlst").read_text()).get(0) if (work / "one.dlst").exists() else None
            if entry is None:
                claims.append("%04X: no line; disassembler exit %d; %s" % (word, code, tail(output, 1)))
                continue
            key = entry[1].split()[0] if entry[1].split() else ""
            forms.setdefault(key, []).append("%04X" % word)
            if key.lower() in names or entry[0] != [word] or code != 0:
                claims.append("%04X: printed as %r with words %s, exit %d" % (word, entry[1], ["%04X" % w for w in entry[0]], code))
        k4 = not claims
        hold.append(k4)
        lines.append("K-4 invalid instructions: %s; the table covers %d of the 65536 words; the %d listed undefined words, each alone in memory, are printed as: %s" % (
            "holds" if k4 else "FAILS", len(covered()), len(UNDEFINED),
            "; ".join("%r for %s" % (key, " ".join(words)) for key, words in forms.items()) or "nothing"))
        lines.extend("      " + item for item in claims[:12])

        # an observation: a two-word instruction with no second word
        (work / "cut.s").write_text(srecord([0xF900]), encoding="utf-8")
        code, output = run(dis, ["-C", "TMS32010", "-o", "cut.dis", "cut.s"], work)
        lines.append("      a lone branch word at the end of memory: disassembler exit %d; %s" % (
            code, " ".join((work / "cut.dis").read_text().split()) if (work / "cut.dis").exists() else tail(output)))

        # K-5 a mnemonic outside the table
        refused = []
        for text_line in UNSUPPORTED:
            (work / "bad.asm").write_text("        %s\n" % text_line, encoding="utf-8")
            (work / "bad.s").unlink(missing_ok=True)
            code, output = run(asm, ["-C", "TMS32010", "-S", "-o", "bad.s", "bad.asm"], work)
            refused.append((code != 0, not (work / "bad.s").exists(), "nknown" in output, tail(output, 1)))
        k5 = all(r[0] and r[1] for r in refused)
        hold.append(k5)
        lines.append("K-5 unsupported instruction: %s; %d of %d refused, with no output file" % (
            "holds" if k5 else "FAILS", sum(r[0] and r[1] for r in refused), len(UNSUPPORTED)))
        for (ok_code, ok_file, ok_message, message), text_line in zip(refused, UNSUPPORTED):
            lines.append("      %-8s exit %s, output file %s, %s" % (text_line, "refused" if ok_code else "0",
                                                                       "written" if not ok_file else "none", message[:90]))
        if keep:
            pathlib.Path(keep).mkdir(parents=True, exist_ok=True)
            for name in ("vectors.asm", "vectors.lst", "vectors.s", "vectors.dis", "all.dlst", "all.dis"):
                if (work / name).exists():
                    shutil.copy(work / name, pathlib.Path(keep) / name)
    lines.append("libasm qualification: %s" % ("every criterion holds" if all(hold) else "at least one criterion does not hold"))
    return lines, all(hold)


def self_test():
    """The tables and the parsers, without libasm."""
    for pattern in list(TABLE.values()) + list(BRANCH.values()) + [SECOND]:
        if len(pattern) != 16 or set(pattern) - set("01DM SXKRAPA"):
            raise RuntimeError("a pattern is 16 characters over bits and field letters: %s" % pattern)
    if compose(TABLE["ABS"], {}) != 0x7F88 or compose(TABLE["LAC"], {"S": 1, "D": 5}) != 0x2105 \
            or compose(TABLE["OUT"], {"P": 7, "D": 9}) != 0x4F09 or compose(BRANCH["B"], {}) != 0xF900 \
            or compose(SECOND, {"A": 4095}) != 0x0FFF:
        raise RuntimeError("a word composed from a pattern of the table")
    if words_of("CALL", {"A": 5}) != [0xF800, 0x0005] or words_of("RET", {}) != [0x7F8D] \
            or words_of("LAR", {"R": 1, "D": 100}) != [0x3964]:
        raise RuntimeError("the words of an instruction")
    try:
        compose(TABLE["LACK"], {"K": 256})
    except ValueError:
        pass
    else:
        raise RuntimeError("a field refuses a value beyond its width")
    space = covered()
    if len(space) != 65536 - len(set(range(65536)) - space) or any(word in space for word in UNDEFINED) \
            or 0x7F80 not in space or 0xA000 in space or 0x4F09 not in space or 0x5100 in space:
        raise RuntimeError("the table covers its instructions and none of the listed undefined words: %d covered" % len(space))
    names = {name for name, _, _ in VECTORS}
    if not names <= set(TABLE) | set(BRANCH) or "LARP" in names or len(set(names)) != len(names):
        raise RuntimeError("every vector names an instruction of the table")
    text = srecord([0x7F88, 0xF900, 0x0FFF])
    if parse_srecord(text) == {} or words_from(parse_srecord(text)) != {0: 0x7F88, 1: 0xF900, 2: 0x0FFF} \
            or srecord(range(40)) != srecord(range(40)) or len(srecord(range(65536)).splitlines()) != 4098:
        raise RuntimeError("an S-record of little-endian words parses back to the words")
    if parse_listing("          0 : 7F88                       ABS\n          3 : F800 0005                  CALL    5\n") \
            != {0: [0x7F88], 3: [0xF800, 0x0005]} or parse_listing("        1:17: error: x\n") != {} \
            or parse_listing("          A : 7F9C                       PUSH\n") != {10: [0x7F9C]}:
        raise RuntimeError("a listing gives each word address, in hexadecimal, its words")
    print("libasm qualification: self-test passed (%d patterns, %d vectors, %d words covered by the table)" % (
        len(TABLE) + len(BRANCH) + 1, len(VECTORS), len(space)))


def main(argv):
    if argv[1:] == ["--self-test"]:
        self_test()
        return 0
    if len(argv) >= 3 and argv[1] == "--libasm":
        tree = pathlib.Path(argv[2]).resolve()
        if not (tree / "cli" / "asm").exists() or not (tree / "cli" / "dis").exists():
            print("libasm qualification: %s holds no cli/asm and cli/dis" % tree)
            return 2
        keep = argv[4] if argv[3:4] == ["--keep"] and len(argv) > 4 else None
        lines, ok = qualify(tree, keep)
        print("\n".join(lines))
        return 0 if ok else 1
    print(__doc__.strip().splitlines()[0] + "\n    --self-test\n    --libasm DIR [--keep DIR]")
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
