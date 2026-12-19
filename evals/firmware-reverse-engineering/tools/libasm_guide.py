"""Check libasm's TMS32010 assembler and disassembler against the User's Guide of the processor, SPRU013.

    python3 -B evals/firmware-reverse-engineering/tools/libasm_guide.py --self-test
    python3 -B evals/firmware-reverse-engineering/tools/libasm_guide.py --libasm DIR

Texas Instruments' First-Generation TMS320 User's Guide, SPRU013, states what the datasheet's table leaves open:
the seven indirect control bits, on page 4-4, with five examples on page 4-5; and each instruction's operand range in
its own description, Section 4.3. This check takes its known answers from that guide and from nothing else.

Criteria, written before this check was first run, after libasm_qualify.py's five runs:
  G-1  The five examples of page 4-5 assemble to the guide's words.
  G-2  Each of those words, alone in memory, disassembles to text that assembles back to the same word.
  G-3  The tool accepts nothing the guide does not admit. In each range examined, every word the disassembler writes
       as source that assembles back to itself is a word the guide admits for the TMS32010. The words the guide admits
       and the tool does not accept are counted, not judged.

The five examples were tried by hand before this file was written, to learn the tool's syntax; they gave the guide's
words. This program exists so that the comparison is a program's and can be run again. The self-test's first draft
named two sample words wrongly (5920 is a SACH the guide admits; 59C9 holds a reserved bit): corrected before the
first run. The rule table and the criteria were not changed.

DIR is the extracted source tree with cli/asm and cli/dis built. Standard library only. Exit status 0 when G-1 to G-3
hold and 1 otherwise; what is counted is printed either way.
"""

import pathlib
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import libasm_qualify as base                                   # noqa: E402

SOURCE = {"document": "SPRU013", "title": "First-Generation TMS320 User's Guide", "issuer": "Texas Instruments",
          "where": "page 4-4 and page 4-5, indirect addressing; Section 4.3, each instruction's operands"}

# Page 4-5: the instruction as the guide writes it, and the opcode the guide prints.
EXAMPLES = [("ADD *+,8", 0x08A8), ("ADD *,8", 0x0888), ("ADD *-,8", 0x0898), ("ADD *+,8,1", 0x08A1),
            ("ADD *+,8,0", 0x08A0)]
# Page 4-4: of the seven control bits, bit 6, bit 2 and bit 1 are "reserved and should always be programmed to 0";
# bit 5 increments and bit 4 decrements; bit 3 holds the pointer register or lets bit 0 load it.
INDIRECT = [code for code in range(128)
            if not code & 0b01000110 and code & 0b00110000 != 0b00110000]


def admitted():
    """Word to whether the guide admits it as a TMS32010 instruction, in the ranges examined."""
    out = {}
    for word in range(0x0800, 0x0900):                          # ADD with a shift of 8: the examples' instruction
        out[word] = word < 0x0880 or word & 0x7F in INDIRECT
    for word in range(0x5800, 0x6000):                          # SACH: "shift = 0, 1, or 4"
        out[word] = (word >> 8) & 0x07 in (0, 1, 4) and (not word & 0x80 or word & 0x7F in INDIRECT)
    for word in range(0x6E00, 0x6E20):                          # LDPK: a one-bit constant
        out[word] = word < 0x6E02
    for word in range(0x7C00, 0x7D00):                          # SST: page 1 always; 0 to 15 on the TMS32010
        out[word] = word < 0x7C10 or bool(word & 0x80) and word & 0x7F in INDIRECT
    for word in range(0x7E00, 0x7F00):                          # LACK: an eight-bit constant
        out[word] = True
    return out


def accepted(work, asm, dis, word):
    """Whether the tool writes the word as source that assembles back to it."""
    _, entry, _ = base.alone(work, dis, word)
    if not entry or not entry[1]:
        return False
    code, _, memory, _ = base.assemble(work, asm, "one.dis", "again")
    return code == 0 and base.words_from(memory).get(0) == word


def ranges_of(words):
    """The runs of a list of words, as a readable list."""
    return base.spans(words) or "none"


def check(tree):
    """Run G-1 to G-3 against the tools in `tree`. Returns the report's lines and whether all three hold."""
    asm, dis = tree / "cli" / "asm", tree / "cli" / "dis"
    hold, lines = [], []
    with tempfile.TemporaryDirectory() as folder:
        work = pathlib.Path(folder)
        wrong = []
        for text, want in EXAMPLES:
            (work / "v.asm").write_text("        %s\n" % text, encoding="utf-8")
            code, output, memory, _ = base.assemble(work, asm, "v.asm", "v")
            if code != 0 or base.words_from(memory).get(0) != want:
                wrong.append("%s: expected %04X, got %s" % (text, want, base.hexes([base.words_from(memory).get(0)])))
        hold.append(not wrong)
        lines.append("G-1 the guide's five examples: %s; %d of %d assemble to the guide's words" % (
            "holds" if not wrong else "FAILS", len(EXAMPLES) - len(wrong), len(EXAMPLES)))
        lines.extend("      " + item for item in wrong)

        wrong = [base.hexes([word]) for _, word in EXAMPLES if not accepted(work, asm, dis, word)]
        hold.append(not wrong)
        lines.append("G-2 the same five words, disassembled and assembled again: %s; %d of %d give themselves" % (
            "holds" if not wrong else "FAILS", len(EXAMPLES) - len(wrong), len(EXAMPLES)))

        guide = admitted()
        taken = {word for word in guide if accepted(work, asm, dis, word)}
        outside = sorted(word for word in taken if not guide[word])
        hold.append(not outside)
        lines.append("G-3 nothing accepted that the guide does not admit: %s; %d words examined, %d admitted by the "
                     "guide, %d accepted by the tool%s" % (
                         "holds" if not outside else "FAILS", len(guide), sum(guide.values()), len(taken),
                         "" if not outside else "; accepted outside the guide: " + ranges_of(outside)))
        for name, low, high in (("ADD, shift 8", 0x0800, 0x0900), ("SACH, every shift code", 0x5800, 0x6000),
                                ("LDPK", 0x6E00, 0x6E20), ("SST", 0x7C00, 0x7D00), ("LACK", 0x7E00, 0x7F00)):
            words = [word for word in range(low, high) if guide[word]]
            missed = [word for word in words if word not in taken]
            lines.append("      %-24s admitted %4d, accepted %4d; admitted and not accepted: %s" % (
                name, len(words), len(words) - len(missed), ranges_of(missed)))
    lines.append("libasm against SPRU013: %s" % ("every criterion holds" if all(hold) else "at least one criterion does not hold"))
    return lines, all(hold)


def self_test():
    """The guide's rules as coded, against the guide's own examples."""
    if INDIRECT != [0x00, 0x01, 0x08, 0x09, 0x10, 0x11, 0x18, 0x19, 0x20, 0x21, 0x28, 0x29]:
        raise RuntimeError("twelve indirect codes: three modifications, the pointer held or loaded, reserved bits zero")
    if [word & 0x7F for _, word in EXAMPLES] != [0x28, 0x08, 0x18, 0x21, 0x20] or any(word & 0xFF00 != 0x0800 for _, word in EXAMPLES):
        raise RuntimeError("the five examples lie in the guide's twelve codes")
    guide = admitted()
    totals = [sum(guide[w] for w in range(low, high)) for low, high in ((0x0800, 0x0900), (0x5800, 0x6000), (0x6E00, 0x6E20),
                                                                        (0x7C00, 0x7D00), (0x7E00, 0x7F00))]
    refused, allowed = (0x0882, 0x5A20, 0x59C9, 0x6E02, 0x7C10), (0x0899, 0x5C89, 0x6E01, 0x7C09, 0x7EFF)
    if totals != [140, 420, 2, 28, 256] or any(guide[w] for w in refused) or not all(guide[w] for w in allowed):
        raise RuntimeError("what the guide admits in each range: %r" % totals)
    print("libasm against SPRU013: self-test passed (12 indirect codes, 5 examples, 846 admitted words in the ranges)")


def main(argv):
    if argv[1:] == ["--self-test"]:
        self_test()
        return 0
    if len(argv) == 3 and argv[1] == "--libasm":
        tree = pathlib.Path(argv[2]).resolve()
        if not (tree / "cli" / "asm").exists() or not (tree / "cli" / "dis").exists():
            print("libasm against SPRU013: %s holds no cli/asm and cli/dis" % tree)
            return 2
        lines, ok = check(tree)
        print("\n".join(lines))
        return 0 if ok else 1
    print(__doc__.strip().splitlines()[0] + "\n    --self-test\n    --libasm DIR")
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
