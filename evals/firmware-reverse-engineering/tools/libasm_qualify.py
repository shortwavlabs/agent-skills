"""Qualify libasm's assembler and disassembler on known-answer vectors worked out from a manufacturer's document.

    python3 -B evals/firmware-reverse-engineering/tools/libasm_qualify.py --self-test
    python3 -B evals/firmware-reverse-engineering/tools/libasm_qualify.py --libasm DIR [--keep DIR]

--self-test checks the tables and the parsers without libasm. --libasm runs the two command-line tools built at the
pinned revision: DIR is the extracted source tree, holding cli/asm and cli/dis. The tools are run on files written to
a temporary directory, removed afterwards unless --keep names a directory to copy them to. Nothing is installed.

The known answers come from Texas Instruments' TMS320C1x datasheet, SPRS009C (January 1987, revised July 1991),
Table 3, the instruction set summary, read from the PDF's text layer with its cell positions. Each row is a
16-character pattern over the bits 15 to 0, with a letter where the table shows a named field (Table 2). Every
expected word below is composed from those patterns; none was taken from libasm's own tests.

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
  K-7  Decoding, each word alone. Every one of the 65536 words, alone at address 0 with a zero word after it: a word
       the table covers is named with the table's mnemonic and assembles back to itself; a word no row covers is
       not named as an instruction of the table; a named word assembles back to itself.

What changed in this file between runs, and why. K-1 to K-6 are as first written.
  After the first run, at 03d1931, three faults of this file, not of the tool. The listing prints word addresses
  in hexadecimal and they were read as decimal. The whole opcode space was put in one image, which the device's 4096
  words of program memory cannot hold. One vector, MPYK 8191, was outside the signed range the assembler gives a
  13-bit immediate; it is MPYK 4095 now.
  After the second run, at 2fd1124: one vector, SST 100, was refused, and because one file held every vector, its
  refusal hid the rest. K-1 assembles each vector in a file of its own now, and K-2 takes each vector's file. LARP's
  row of the table, left out at a first reading, was read with its cell positions and is in the table and the
  vectors. K-3 failed because the disassembler writes a word it cannot decode as a comment, which assembles to
  nothing. Its criterion is unchanged; the report says what became of the words. K-7 was added after that was seen.
  A third run, at 2090f69, stopped on a fault of this file, a listing line's words read as one word, before any
  criterion was measured; it is fixed in `spread`. After the fourth run, at 85f5e0e, the report lines of K-3, K-6
  and K-7 were made to say what became of each word; no criterion moved.
The logs of all the runs are kept in the private record.

Standard library only. Exit status 0 when every criterion holds and 1 otherwise; a failure is a result and is printed.
"""

import itertools
import pathlib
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
    "LAR":  "0011100RMDDDDDDD", "LARK": "0111000RKKKKKKKK", "LARP": "011010001000000K",
    "LDP":  "01101111MDDDDDDD", "LDPK": "01101110000KKKKK", "MAR":  "01101000MDDDDDDD",
    "SAR":  "0011000RMDDDDDDD", "APAC": "0111111110001111", "LT":   "01101010MDDDDDDD",
    "LTA":  "01101100MDDDDDDD", "LTD":  "01101011MDDDDDDD", "MPY":  "01101101MDDDDDDD",
    "MPYK": "100KKKKKKKKKKKKK", "PAC":  "0111111110001110", "SPAC": "0111111110010000",
    "CALA": "0111111110001100", "RET":  "0111111110001101",
    "DINT": "0111111110000001", "EINT": "0111111110000010", "LST":  "01111011MDDDDDDD",
    "NOP":  "0111111110000000", "POP":  "0111111110011101", "PUSH": "0111111110011100",
    "ROVM": "0111111110001010", "SOVM": "0111111110001011", "SST":  "01111100MDDDDDDD",
    "DMOV": "01101001MDDDDDDD", "IN":   "01000PPPMDDDDDDD", "OUT":  "01001PPPMDDDDDDD",
    "TBLR": "01100111MDDDDDDD", "TBLW": "01111101MDDDDDDD",
}
# Two-word instructions: the first word as a pattern, the second word carrying the 12-bit branch address. The table
# lists one first word for each; LARP's two words are also MAR's indirect forms 6880 and 6881.
BRANCH = {"B": "1111100100000000", "BANZ": "1111010000000000", "BGEZ": "1111110100000000",
          "BGZ": "1111110000000000", "BIOZ": "1111011000000000", "BLEZ": "1111101100000000",
          "BLZ": "1111101000000000", "BNZ": "1111111000000000", "BV": "1111010100000000",
          "BZ": "1111111100000000", "CALL": "1111100000000000"}
SECOND = "0000AAAAAAAAAAAA"
WORDS = {"CALA": 1, "RET": 1, "TBLW": 1, "LARP": 1, **{name: 2 for name in BRANCH}}   # the table's "no. words" column
WIDTH = {"D": 7, "M": 1, "S": 4, "X": 3, "K": None, "R": 1, "P": 3, "A": 12}    # P spells the 3-bit port address PA
NAMES = {name.lower() for name in list(TABLE) + list(BRANCH)}

# The vectors: source text as the assembler takes it, and the fields that compose the expected words. The table
# gives each field a width and no range of values; where the assembler takes a field as signed, MPYK's, the vector's
# value is within what it accepts, so that one refusal does not hide the rest. SST 100 is as the table composes it.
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
    ("LARK", "LARK AR1,100", {"R": 1, "K": 100}), ("LARP", "LARP 0", {"K": 0}), ("LARP", "LARP 1", {"K": 1}),
    ("LDPK", "LDPK 0", {"K": 0}),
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
# Words outside every row of the table.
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


def owners():
    """Word to the mnemonics whose row of the table covers it as a first word. LARP and MAR share two words."""
    out = {}
    for name, pattern in list(TABLE.items()) + list(BRANCH.items()):
        letters = sorted(set(pattern) - set("01"))
        spans = [1 << (WIDTH[letter] if WIDTH[letter] is not None else pattern.count(letter)) for letter in letters]
        for counts in itertools.product(*(range(span) for span in spans)):
            out.setdefault(compose(pattern, dict(zip(letters, counts))), []).append(name)
    return out


def covered():
    """The set of 16-bit words that some row of the table covers, as a first word or as a second one."""
    out = set(owners())
    out.update(compose(SECOND, {"A": address}) for address in range(1 << WIDTH["A"]))
    return out


def indirect(name, word):
    """Whether a word has the M bit of its row set: the indirect form, where the row has one."""
    pattern = TABLE.get(name, "")
    return "M" in pattern and (word >> (15 - pattern.index("M"))) & 1 == 1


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
    """Word address to the words and the text of each listing line. A line with a word and no text is a word the
    disassembler could not decode."""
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


def spread(listing):
    """Word address to word, from the lines of a listing: a line's words fill its address and those after it."""
    return {where + i: word for where, (words, _) in listing.items() for i, word in enumerate(words)}


def tail(output, count=3):
    return " | ".join(line.strip() for line in output.strip().splitlines()[-count:])


def hexes(words):
    return " ".join("%04X" % word if word is not None else "--" for word in words)


def spans(words):
    """A list of words as its runs: 7C00-7C0F, 7C88."""
    out, rest = [], sorted(words)
    while rest:
        start = last = rest.pop(0)
        while rest and rest[0] == last + 1:
            last = rest.pop(0)
        out.append("%04X-%04X" % (start, last) if last > start else "%04X" % start)
    return ", ".join(out)


def alone(work, dis, word):
    """Disassemble one word at address 0 with a zero word after it, so that a two-word instruction is whole: the
    exit status, the listing's line for address 0 as (words, text), and the console's output."""
    (work / "one.s").write_text(srecord([word, 0]), encoding="utf-8")
    (work / "one.dlst").unlink(missing_ok=True)
    code, output = run(dis, ["-C", "TMS32010", "-l", "one.dlst", "-o", "one.dis", "one.s"], work)
    entry = parse_lines((work / "one.dlst").read_text()).get(0) if (work / "one.dlst").exists() else None
    return code, entry, output


def assemble(work, asm, source, stem):
    """Assemble a file: the exit status, the console's output, the S-record's bytes and the listing's lines."""
    record, listing_file = work / (stem + ".s"), work / (stem + ".lst")
    record.unlink(missing_ok=True)
    listing_file.unlink(missing_ok=True)
    code, output = run(asm, ["-C", "TMS32010", "-S", "-o", record.name, "-l", listing_file.name, source], work)
    memory = parse_srecord(record.read_text()) if record.exists() else {}
    listing = parse_lines(listing_file.read_text()) if listing_file.exists() else {}
    return code, output, memory, listing


def qualify(tree, keep=None):
    """Run the criteria against the tools built in `tree`. Returns the lines of the report and whether all hold."""
    asm, dis = tree / "cli" / "asm", tree / "cli" / "dis"
    hold, lines = [], []
    with tempfile.TemporaryDirectory() as folder:
        work = pathlib.Path(folder)

        # K-1 encoding and K-6 address units, each vector in a file of its own; K-2 takes each file's S-record apart
        # and back
        wrong, units, trips, built = [], [], [], 0
        for name, text, fields in VECTORS:
            want = words_of(name, fields)
            (work / "vector.asm").write_text("        %s\n" % text, encoding="utf-8")
            code, output, memory, listing = assemble(work, asm, "vector.asm", "vector")
            built += bool(memory)
            from_srecord = words_from(memory)
            have_l = [spread(listing).get(i) for i in range(len(want))]
            have_s = [from_srecord.get(i) for i in range(len(want))]
            if code != 0 or have_l != want or have_s != want:
                wrong.append("%s: expected %s; listing %s; S-record %s; exit %d%s" % (
                    text, hexes(want), hexes(have_l), hexes(have_s), code, "" if code == 0 else "; " + tail(output, 1)))
            if memory and (memory != {2 * i + b: word >> (8 * b) & 0xFF for i, word in enumerate(want) for b in range(2)}
                           or set(spread(listing)) != set(range(len(want)))):
                units.append(text)
            if (work / "vector.s").exists():
                (work / "vector.dis").unlink(missing_ok=True)
                code_dis, _ = run(dis, ["-C", "TMS32010", "-o", "vector.dis", "vector.s"], work)
                code2, _, again, _ = assemble(work, asm, "vector.dis", "again") if (work / "vector.dis").exists() else (None, "", {}, {})
                if code_dis != 0 or code2 != 0 or again != memory:
                    trips.append("%s: disassembler exit %s, assembler exit %s, the second S-record gives %s" % (
                        text, code_dis, code2, hexes(again.get(2 * i, -1) | again.get(2 * i + 1, -1) << 8
                                                     for i in range(len(want)))))
        k1 = not wrong
        hold.append(k1)
        lines.append("K-1 encoding: %s; %d of %d vectors give the table's words, each in a file of its own" % (
            "holds" if k1 else "FAILS", len(VECTORS) - len(wrong), len(VECTORS)))
        lines.extend("      " + item for item in wrong[:12])
        k6 = not units
        hold.append(k6)
        lines.append("K-6 address units and endianness: %s; %d of the %d vectors assembled place their words so: "
                     "each word is two bytes, least significant first, at twice its word address; the listing "
                     "numbers words" % ("holds" if k6 else "FAILS", built - len(units), built))
        k2 = not trips
        hold.append(k2)
        lines.append("K-2 round trip of the vectors, each alone: %s; %d of the %d assembled give their S-record again" % (
            "holds" if k2 else "FAILS", built - len(trips), built))
        lines.extend("      " + item for item in trips[:8])

        # K-3 round trip of the whole opcode space, linearly disassembled. The TMS32010 addresses 4096 words of
        # program memory, so the 65536 words are disassembled in chunks of 2048, each from address 0.
        chunk, diff, exits, kept, lost, reported, again_words = 2048, [], [], 0, 0, 0, 0
        for base in range(0, 65536, chunk):
            (work / "all.s").write_text(srecord(range(base, base + chunk)), encoding="utf-8")
            (work / "all.dlst").unlink(missing_ok=True)
            (work / "all.dis").unlink(missing_ok=True)
            code, output = run(dis, ["-C", "TMS32010", "-l", "all.dlst", "-o", "all.dis", "all.s"], work)
            code2, output2, memory, listing = assemble(work, asm, "all.dis", "again")
            exits.append((code, code2))
            rows = parse_lines((work / "all.dlst").read_text()) if (work / "all.dlst").exists() else {}
            kept += sum(1 for entry in rows.values() if entry[1])
            lost += sum(1 for entry in rows.values() if not entry[1])
            reported += output.count("error:")
            again = words_from(memory)
            again_words += len(again)
            diff.extend(base + where for where in range(chunk) if again.get(where) != base + where)
        k3 = all(a == 0 for a, _ in exits) and all(b == 0 for _, b in exits) and not diff
        hold.append(k3)
        lines.append("K-3 round trip of 65536 words, in %d chunks: %s; disassembler exits 0 in %d, assembler exits 0 in "
                     "%d; words that differ %d%s" % (
                         len(exits), "holds" if k3 else "FAILS", sum(a == 0 for a, _ in exits),
                         sum(b == 0 for _, b in exits), len(diff),
                         "" if not diff else " (first: %s)" % ", ".join("%04X" % w for w in diff[:16])))
        lines.append("      what became of the words: %d named as instructions and %d taken as their second words; %d "
                     "printed with their word and no mnemonic; the disassembler printed %d errors; the "
                     "reassembled images hold %d words, so %d named words were written as comments and assemble to "
                     "nothing" % (kept, 65536 - kept - lost, lost, reported, again_words, kept + 65536 - kept - lost - again_words))

        # K-4 words that no row covers: each one alone in memory, so that no other word can change its reading
        claims, exits4, console4 = [], [], 0
        for word in UNDEFINED:
            code, entry, output = alone(work, dis, word)
            exits4.append(code)
            console4 += "Unknown instruction" in output
            if entry is None:
                claims.append("%04X: no line; disassembler exit %d; %s" % (word, code, tail(output, 1)))
            elif entry[1] or entry[0] != [word]:
                claims.append("%04X: printed as %r with words %s, exit %d" % (word, entry[1], hexes(entry[0]), code))
        k4 = not claims
        hold.append(k4)
        lines.append("K-4 invalid instructions: %s; the table covers %d of the 65536 words; the %d listed undefined "
                     "words, each alone in memory, are printed with their word and no mnemonic; disassembler exit %s; "
                     "%d reported 'Unknown instruction' on the console" % (
                         "holds" if k4 else "FAILS", len(covered()), len(UNDEFINED),
                         ", ".join(sorted({str(c) for c in exits4})), console4))
        lines.extend("      " + item for item in claims[:12])

        # an observation: a two-word instruction with no second word
        (work / "cut.s").write_text(srecord([0xF900]), encoding="utf-8")
        (work / "cut.dis").unlink(missing_ok=True)
        code, output = run(dis, ["-C", "TMS32010", "-o", "cut.dis", "cut.s"], work)
        lines.append("      a lone branch word at the end of memory: disassembler exit %d; the disassembly %s; %s" % (
            code, "written" if (work / "cut.dis").exists() else "not written",
            " ".join((work / "cut.dis").read_text().split())[-80:] if (work / "cut.dis").exists() else tail(output)))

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

        # K-7 each word alone: named with the table's mnemonic, and assembling back to itself
        who = owners()
        named = unnamed = other_exits = console = 0
        agree, renamed, altered, outside, missing, named_words = 0, [], [], [], [], set()
        for word in range(65536):
            code, entry, output = alone(work, dis, word)
            other_exits += code != 0
            console += "Unknown instruction" in output
            text = entry[1] if entry else ""
            if not text:
                unnamed += 1
                if word in who:
                    missing.append(word)
                continue
            named += 1
            named_words.add(word)
            code2, _, memory, _ = assemble(work, asm, "one.dis", "again")
            got = [words_from(memory).get(i) for i in range(len(entry[0]))]
            if code2 != 0 or got != entry[0] or entry[0][0] != word:
                altered.append((word, text, got))
            if word not in who:
                outside.append((word, text))
            elif text.split()[0].lower() not in {name.lower() for name in who[word]}:
                renamed.append("%04X is %s's and is printed %r" % (word, " and ".join(who[word]), text))
            else:
                agree += 1
        by_row, codes = {}, set()
        for word in missing:
            key = (" or ".join(who[word]), "indirect" if any(indirect(name, word) for name in who[word]) else "other")
            by_row[key] = by_row.get(key, 0) + 1
        for word in named_words:
            if any(indirect(name, word) for name in who.get(word, []) if name in TABLE):
                codes.add(word & 0x7F)
        lost_texts = {}
        for word, text, got in altered:
            lost_texts.setdefault((text, hexes(got)), []).append(word)
        k7 = not missing and not renamed and not altered and not [item for item in outside if item[1].split()[0].lower() in NAMES]
        hold.append(k7)
        lines.append("K-7 each of the 65536 words alone: %s; named %d, not named %d; disassembler exit other than 0 "
                     "for %d; 'Unknown instruction' on the console for %d" % (
                         "holds" if k7 else "FAILS", named, unnamed, other_exits, console))
        lines.append("      of the %d words the table covers: named with the table's mnemonic %d, with another "
                     "mnemonic %d, not named %d; named words that assemble back to other words %d" % (
                         len(who), agree, len(renamed), len(missing), len(altered)))
        lines.append("      the words of the table not named, by instruction: %s" % (
            ", ".join("%s %d (%s)" % (row, count, form) for (row, form), count in sorted(by_row.items())) or "none"))
        lines.append("      the low seven bits named in an indirect form: %s" % (
            ", ".join("%02X" % code for code in sorted(codes)) or "none"))
        lines.append("      of the %d words no row covers: named %d%s" % (
            65536 - len(who), len(outside),
            "" if not outside else "; " + "; ".join("%04X %r" % item for item in outside[:6])))
        lines.extend("      " + item for item in renamed[:8])
        for (text, got), words in sorted(lost_texts.items())[:6]:
            lines.append("      %s: printed as %r, assembles to %s" % (spans(words), text, got))
        if keep:
            pathlib.Path(keep).mkdir(parents=True, exist_ok=True)
            for name in ("all.s", "all.dlst", "all.dis", "again.lst", "again.s", "cut.s", "cut.dis"):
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
            or compose(SECOND, {"A": 4095}) != 0x0FFF or compose(TABLE["LARP"], {"K": 1}) != 0x6881 \
            or compose(TABLE["MAR"], {"M": 1, "D": 1}) != 0x6881:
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
    who = owners()
    if len(TABLE) != 49 or len(BRANCH) != 11 or len(who) != 34105 or set(who[0x6881]) != {"LARP", "MAR"} \
            or who[0x7F88] != ["ABS"] or who[0xF900] != ["B"] or 0x6882 not in who or who[0x0082] != ["ADD"] \
            or any(word in who for word in UNDEFINED):
        raise RuntimeError("every word has the mnemonic of the row that covers it: %d words" % len(who))
    space = covered()
    if len(space) != 34105 or any(word in space for word in UNDEFINED) or 0x7F80 not in space or 0xA000 in space \
            or 0x4F09 not in space or 0x5100 in space or 0x0FFF not in space or not set(who) <= space:
        raise RuntimeError("the table covers its instructions and none of the listed undefined words: %d covered" % len(space))
    if not indirect("ADD", 0x0080) or indirect("ADD", 0x007F) or not indirect("SACH", 0x58FF) or indirect("NOP", 0x7F80) \
            or spans([0x7C11, 0x7C10, 0x7C12, 0x88, 0x7C7F]) != "0088, 7C10-7C12, 7C7F" or spans([]):
        raise RuntimeError("the M bit of a row's pattern, and the runs of a list of words")
    names = {name for name, _, _ in VECTORS}
    if names != set(TABLE) | set(BRANCH) or len(names) != len(set(names)):
        raise RuntimeError("every instruction of the table has its vectors, and only they")
    text = srecord([0x7F88, 0xF900, 0x0FFF])
    if parse_srecord(text) == {} or words_from(parse_srecord(text)) != {0: 0x7F88, 1: 0xF900, 2: 0x0FFF} \
            or srecord(range(40)) != srecord(range(40)) or len(srecord(range(65536)).splitlines()) != 4098:
        raise RuntimeError("an S-record of little-endian words parses back to the words")
    if parse_listing("          0 : 7F88                       ABS\n          3 : F800 0005                  CALL    5\n") \
            != {0: [0x7F88], 3: [0xF800, 0x0005]} or parse_listing("        1:17: error: x\n") != {} \
            or parse_listing("          A : 7F9C                       PUSH\n") != {10: [0x7F9C]} \
            or parse_lines("      82 : 0082\n").get(0x82) != ([0x82], "") \
            or spread({0: ([0x7F88], "ABS"), 3: ([0xF800, 0x0005], "CALL 5")}) != {0: 0x7F88, 3: 0xF800, 4: 0x0005}:
        raise RuntimeError("a listing gives each word address, in hexadecimal, its words and text or none")
    print("libasm qualification: self-test passed (%d patterns, %d vectors, %d words covered by the table, %d as first words)" % (
        len(TABLE) + len(BRANCH) + 1, len(VECTORS), len(space), len(who)))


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
