"""The analyst's symbolic pass over the instructions of one frame.

Every register is sixteen bits, and every bit is a small expression in what the frame read: the input sample, a
mailbox word, the flags as read from the status register, and the flags as they were on entry to the frame. The
pass follows the frame's own instruction addresses, so it describes the path that was taken, through the decoder's
field codes and never through a mnemonic's text.

An expression can be evaluated against the emulator's own values (value, word), so that a statement made from one
is checked on every frame before it is reported as fact (Pass.run counts them). An expression the pass cannot build
is None, and nothing is claimed for it. The accumulator is not followed: an instruction that writes it makes Z, N
and V unknown from there on.

A bit is one of: 0 or 1; ("x", k, j) bit k of the sample read at step j; ("p", sel, k, j) bit k of mailbox word sel
read at step j; ("f", i, j) flag i as read from SR at step j; ("f0", i) flag i on entry to the frame; ("r0", r, k)
bit k of register r as it was on entry to the frame (R0..R7, then X and Y);
("w", k, op, a, b) bit k of the 16-bit word op(a, b) with op add, sub or neg; ("m", k, op, a, mask) bit k of the word
a ANDed or ORed with the constant mask, which needs that one bit of a only; ("b", k, op, x, y) bit k of two words
ANDed or ORed where neither is a constant and no bit of either is a constant that decides; ("z", v) whether the word v is zero;
("or", a, b); ("ors", (a, b, ...)) any of a list, which is how a flag that only ever gets set is kept; ("not", a);
a carry, an overflow or a comparison: ("c+", d, x), ("c-", d, x), ("v+", d, x), ("v-", d, x), ("v<<", a),
("v~", a), ("n<", d, x); or None. Standard library only.
"""
from functools import lru_cache

NAMES = ("SA", "C", "Z", "N", "V")
UNKNOWN = (None,) * 16
OPS = {0x01: "MOVE", 0x02: "ADD", 0x03: "SUB", 0x04: "AND", 0x05: "OR", 0x06: "LSR", 0x07: "ASL", 0x08: "NEG",
       0x09: "CMP", 0x0A: "MAC", 0x0B: "MPY", 0x0C: "MACP", 0x10: "STR", 0x11: "STA", 0x12: "SAT", 0x13: "CLR",
       0x14: "RND", 0x20: "JMP", 0x21: "JSR", 0x22: "RTS"}
BRANCH_FLAG = {0x24: 2, 0x25: 2, 0x26: 3, 0x27: 3, 0x28: 4, 0x29: 4, 0x2A: 1, 0x2B: 1}
FLAG_OF = {"c+": ("C", "ADD"), "v+": ("V", "ADD"), "c-": ("C", "SUB"), "v-": ("V", "SUB"), "n<": ("N", "CMP"),
           "v<<": ("V", "ASL"), "v~": ("V", "NEG")}
MAX_TERMS = 48                         # beyond this many alternatives a flag is not followed
MAX_DEPTH, MAX_SIZE = 40, 4096         # and beyond this deep or this large an expression is not followed


class Unknown(Exception):
    """An expression with something unknown in it was evaluated."""


def s16(v):
    v &= 0xFFFF
    return v - 0x10000 if v & 0x8000 else v


def const(v):
    return tuple(v >> k & 1 for k in range(16))


def children(bit):
    """The bits one expression is built from: an expression that takes a whole word is built from its sixteen bits."""
    kind = bit[0]
    if kind == "w":
        return list(bit[3]) + ([] if bit[4] is None else list(bit[4]))
    if kind == "m":
        return [bit[3][bit[1]]]
    if kind == "b":
        return [bit[3], bit[4]]
    if kind == "ors":
        return list(bit[1])
    if kind in ("z", "v<<", "v~"):
        return list(bit[1])
    if kind == "not":
        return [bit[1]]
    return [bit[1], bit[2]]                          # or, c+, c-, v+, v-, n<


@lru_cache(maxsize=None)
def unknown_inside(bit):
    """Does something the pass does not follow lie anywhere in this expression?"""
    if bit is None:
        return True
    if isinstance(bit, int):
        return False
    if bit[0] in ("x", "p", "f", "f0", "r0"):
        return False
    return any(unknown_inside(child) for child in children(bit))


@lru_cache(maxsize=None)
def free(bit):
    """Does this expression depend on something the frame read, or hold something unknown? Such an expression is
    never folded to a constant."""
    if bit is None:
        return True
    if isinstance(bit, int):
        return False
    if bit[0] in ("x", "p", "f", "f0", "r0"):
        return True
    return any(free(child) for child in children(bit))


@lru_cache(maxsize=None)
def depth(bit):
    """How deeply an expression is nested."""
    if not isinstance(bit, tuple):
        return 0
    if bit[0] in ("x", "p", "f", "f0", "r0"):
        return 0
    return 1 + max(depth(child) for child in children(bit))


def size(bit):
    """How many nodes an expression, or a vector of sixteen, has."""
    if isinstance(bit, tuple) and bit and not isinstance(bit[0], str):
        return sum(_size(part) for part in bit)
    return _size(bit)


@lru_cache(maxsize=None)
def _size(bit):
    """How many nodes an expression has."""
    if not isinstance(bit, tuple):
        return 1
    if bit[0] in ("x", "p", "f", "f0", "r0"):
        return 1
    return 1 + sum(_size(child) for child in children(bit))


def bounded(result):
    """A vector that grew too deep or too large to be followed with confidence is not followed."""
    if size(result) > MAX_SIZE or max((depth(bit) for bit in result if isinstance(bit, tuple)), default=0) > MAX_DEPTH:
        return UNKNOWN
    return result


def complete(bit):
    """Is nothing unknown anywhere in this expression?"""
    return not unknown_inside(bit)


def stated(vec):
    return all(complete(bit) for bit in vec)


def _word(vec, env):
    return sum(value(bit, env) << k for k, bit in enumerate(vec))


def word(vec, env):
    """The 16-bit word of a vector. Unknown when anything in it is not known."""
    if not stated(vec):
        raise Unknown()
    return _word(vec, env)


def value(bit, env):
    """A bit in one frame. env: x the sample; p {(sel, step): word}; f {step: status read}; f0 the status on entry."""
    if bit is None:
        raise Unknown()
    if isinstance(bit, int):
        return bit
    kind = bit[0]
    if kind == "r0":
        return env["r0"][bit[1]] >> bit[2] & 1
    if kind == "x":
        return env["x"] >> bit[1] & 1
    if kind == "p":
        return env["p"][(bit[1], bit[3])] >> bit[2] & 1
    if kind == "f":
        return env["f"][bit[2]] >> bit[1] & 1
    if kind == "f0":
        return env["f0"] >> bit[1] & 1
    if kind == "w":
        left = _word(bit[3], env)
        if bit[2] == "neg":
            made = -left
        elif bit[2] == "add":
            made = left + _word(bit[4], env)
        else:
            made = left - _word(bit[4], env)
        return (made & 0xFFFF) >> bit[1] & 1
    if kind == "m":
        own, other = value(bit[3][bit[1]], env), bit[4] >> bit[1] & 1
        return own & other if bit[2] == "and" else own | other
    if kind == "b":
        own, other = value(bit[3], env), value(bit[4], env)
        return own & other if bit[2] == "and" else own | other
    if kind == "z":
        return int(_word(bit[1], env) == 0)
    if kind == "or":
        return value(bit[1], env) | value(bit[2], env)
    if kind == "ors":
        return int(any(value(term, env) for term in bit[1]))
    if kind == "not":
        return 1 - value(bit[1], env)
    if kind in ("v<<", "v~"):
        left = _word(bit[1], env)
        return int(s16(left) * 2 != s16(left << 1)) if kind == "v<<" else int(-s16(left) != s16(-left))
    left, right = _word(bit[1], env), _word(bit[2], env)
    if kind == "c+":
        return int(left + right >= 0x10000)
    if kind == "c-":
        return int(left < right)
    if kind == "n<":
        return int(s16(left) < s16(right))
    total = left + right if kind == "v+" else left - right
    same = s16(left) + s16(right) if kind == "v+" else s16(left) - s16(right)
    return int(same != s16(total))


def fold(bit):
    """An expression that depends on nothing the frame read is a constant: make it one."""
    if bit is None or isinstance(bit, int):
        return bit
    return value(bit, {}) if not free(bit) else bit


# ---- building expressions ------------------------------------------------------------------------------------------
def or_flag(old, overflow):
    """V after an operation that may set it: the V there was, or the new overflow. The alternatives are kept as a
    list without repeats, so that a loop adds none; the same list is what a later read of V shows."""
    overflow = fold(overflow)
    if overflow is None or old is None:
        return None
    if not isinstance(overflow, int) and (_size(overflow) > MAX_SIZE or depth(overflow) > MAX_DEPTH):
        return None
    if overflow == 0:
        return old
    if overflow == 1:
        return 1
    terms = set(old[1]) if isinstance(old, tuple) and old[0] == "ors" else {old}
    terms.add(overflow)
    terms.discard(0)                                  # a V that was clear adds nothing
    if len(terms) == 1:
        return next(iter(terms))
    if len(terms) > MAX_TERMS:
        return None
    return ("ors", tuple(sorted(terms, key=repr)))


def z(vec):
    """Whether a word is zero: a constant, the negation of its one unknown bit, or an expression."""
    if not stated(vec):
        return None
    rest = [bit for bit in vec if not isinstance(bit, int)]
    if not rest:
        return int(not any(vec))
    if len(rest) == 1 and not any(bit for bit in vec if isinstance(bit, int)):
        return ("not", rest[0])
    return fold(("z", vec)) if size(vec) + 1 <= MAX_SIZE and depth(vec) + 1 <= MAX_DEPTH else None


def add(a, b):
    if stated(a) and stated(b) and all(isinstance(bit, int) for bit in a + b):
        return const(_word(a, {}) + _word(b, {}))
    if all(bit == 0 for bit in b):
        return a
    return bounded(tuple(("w", k, "add", a, b) for k in range(16)))


def sub(d, x):
    if stated(d) and stated(x) and all(isinstance(bit, int) for bit in d + x):
        return const(_word(d, {}) - _word(x, {}))
    if all(bit == 0 for bit in x):
        return d
    return bounded(tuple(("w", k, "sub", d, x) for k in range(16)))


def neg(a):
    if stated(a) and all(isinstance(bit, int) for bit in a):
        return const(-_word(a, {}))
    return bounded(tuple(("w", k, "neg", a, None) for k in range(16)))


def both_words(a, b, op):
    """AND or OR of two words. Constants are folded; a mask of all zeros or all ones is resolved; the rest is one
    expression per bit, so that the mask is read in the description and not spread over sixteen bits."""
    if stated(a) and stated(b) and all(isinstance(bit, int) for bit in a + b):
        return const(_word(a, {}) & _word(b, {}) if op == "and" else _word(a, {}) | _word(b, {}))
    mask = _word(b, {}) if all(isinstance(bit, int) for bit in b) else None
    if mask == 0xFFFF:
        return a if op == "and" else const(0xFFFF)
    if mask == 0:
        return const(0) if op == "and" else a
    if mask is not None:
        # where the mask decides a bit, it is that constant; where it leaves it, one expression on that one bit
        decided = 0 if op == "and" else 1
        made = tuple(decided if mask >> k & 1 == decided else ("m", k, op, a, mask) for k in range(16))
        return bounded(made)
    made = tuple(bit_logic(a[k], b[k], op, k) for k in range(16))    # bit by bit: a bit that is 0 or 1 decides its own
    return const(_word(made, {})) if all(isinstance(bit, int) for bit in made) else bounded(made)


def bit_logic(x, y, op, k):
    """One bit of two words ANDed or ORed, each bit an expression or a constant."""
    pick = {"and": (0, 1), "or": (1, 0)}[op]
    if isinstance(x, int) and isinstance(y, int):
        return x & y if op == "and" else x | y
    if x == pick[0]:
        return pick[0]
    if y == pick[0]:
        return pick[0]
    if x == pick[1]:
        return y
    if y == pick[1]:
        return x
    if x == y:
        return x
    return ("b", k, op, x, y)


def asl(a):
    return (0,) + a[:15]


def lsr(a):
    return a[1:] + (0,)


# ---- descriptions, as data and in words ----------------------------------------------------------------------------
def word_desc(vec):
    """What a vector is, as data: a constant, the input, a parameter, or an operation on those. None if not simple.
    The vector must be resolved: no flag read left in it."""
    if not stated(vec):
        return None
    if all(isinstance(bit, int) for bit in vec):
        return {"const": sum(bit << k for k, bit in enumerate(vec))}
    if all(isinstance(bit, tuple) and bit[0] == "x" and bit[1] == k for k, bit in enumerate(vec)):
        return {"input": True}
    if all(isinstance(bit, tuple) and bit[0] == "p" and bit[1] == vec[0][1] and bit[2] == k and bit[3] == vec[0][3]
           for k, bit in enumerate(vec)):
        return {"param": vec[0][1]}
    if all(isinstance(bit, tuple) and bit[0] == "r0" and bit[1] == vec[0][1] and bit[2] == k for k, bit in enumerate(vec)):
        return {"on_entry_register": vec[0][1]}
    if all(isinstance(bit, tuple) and bit[0] == "w" and bit[1] == k and bit[2:] == vec[0][2:] for k, bit in enumerate(vec)):
        return word_op_desc(vec[0])
    masked = as_masked(vec)
    if masked is not None:
        whole = word_desc(masked[1])
        if whole is not None:
            return {"op": masked[0], "args": [whole, {"const": masked[2]}]}
    shifted = shifted_desc(vec)
    if shifted is not None:
        return shifted
    bits = [bit_desc(bit) for bit in vec]                # a word built bit by bit: each bit on its own
    return {"bits": bits} if all(bit is not None for bit in bits) else None


def as_masked(vec):
    """(op, the word, the mask) when a vector is one word ANDed or ORed with a constant mask: every bit is either the
    constant the mask forces there or the one expression on that bit. None otherwise."""
    kept = [bit for bit in vec if isinstance(bit, tuple)]
    if not kept or not all(bit[0] == "m" and bit[2:] == kept[0][2:] and bit[1] == k for k, bit in enumerate(vec) if isinstance(bit, tuple)):
        return None
    op, word, mask = kept[0][2], kept[0][3], kept[0][4]
    decided = 0 if op == "and" else 1
    for k, bit in enumerate(vec):
        if not isinstance(bit, tuple) and bit != decided:
            return None
    return {"and": "AND", "or": "OR"}[op], word, mask


def word_op_desc(bit):
    """A whole word that is one operation on two others (or on one, for NEG)."""
    left = word_desc(bit[3])
    right = None if bit[2] == "neg" else word_desc(bit[4])
    if left is not None and (bit[2] == "neg" or right is not None):
        return {"op": {"add": "ADD", "sub": "SUB", "neg": "NEG", "and": "AND", "or": "OR"}[bit[2]], "args": [left] if right is None else [left, right]}
    return None


def masked_desc(bit):
    """Bit k of a word ANDed or ORed with a constant mask: where the mask's bit leaves the bit alone, it is a bit of
    the word; where the mask decides it, it is that constant."""
    k, mask = bit[1], bit[4]
    whole = word_desc(bit[3])
    if whole is None:
        return None
    if isinstance(whole.get("bits"), list):            # a word built bit by bit: its bit k is a description already
        return whole["bits"][k]
    if mask >> k & 1 == (1 if bit[2] == "and" else 0):
        return {"bit": k, "of": whole}
    return {"const": mask >> k & 1}


def shifted_desc(vec):
    """A whole word shifted left or right by one, when the word is one of the simple ones (the input, a parameter,
    a register on entry): ASL(x) or LSR(parameter 2). Other shifts are described bit by bit."""
    if all(isinstance(bit, tuple) and bit[0] in ("x", "p", "r0") for bit in vec[1:]) and vec[0] == 0:
        first = vec[1]
        whole = {"x": lambda k: ("x", k, first[2]), "p": lambda k: ("p", first[1], k, first[3]), "r0": lambda k: ("r0", first[1], k)}[first[0]]
        source = tuple(whole(k) for k in range(16))
        return {"op": "ASL", "args": [{"input": True} if first[0] == "x" else word_desc(source)]} if vec[1:] == source[:15] else None
    if all(isinstance(bit, tuple) and bit[0] in ("x", "p", "r0") for bit in vec[:15]) and vec[15] == 0:
        first = vec[0]
        whole = {"x": lambda k: ("x", k, first[2]), "p": lambda k: ("p", first[1], k, first[3]), "r0": lambda k: ("r0", first[1], k)}[first[0]]
        source = tuple(whole(k) for k in range(16))
        return {"op": "LSR", "args": [{"input": True} if first[0] == "x" else word_desc(source)]} if vec[:15] == source[1:] else None
    return None


def bit_desc(bit):
    """What a bit is, as data. None when the pass does not follow it."""
    if not complete(bit):
        return None
    if isinstance(bit, int):
        return {"const": bit}
    kind = bit[0]
    if kind == "x":
        return {"bit": bit[1], "of": {"input": True}}
    if kind == "p":
        return {"bit": bit[2], "of": {"param": bit[1]}}
    if kind == "r0":
        return {"bit": bit[2], "of": {"on_entry_register": bit[1]}}
    if kind == "f0":
        return {"on_entry": NAMES[bit[1]]}
    if kind == "w":
        whole = word_desc(tuple(("w", k, bit[2], bit[3], bit[4]) for k in range(16)))
        return {"bit": bit[1], "of": whole} if whole is not None else None
    if kind == "m":
        return masked_desc(bit)
    if kind == "b":
        left, right = bit_desc(bit[3]), bit_desc(bit[4])
        if left is None or right is None:
            return None
        return {"all_of": [left, right]} if bit[2] == "and" else {"any_of": [left, right]}
    if kind == "z":
        whole = word_desc(bit[1])
        return {"zero_of": whole} if whole is not None else None
    if kind in ("or", "ors"):
        parts = [bit_desc(part) for part in (bit[1:3] if kind == "or" else bit[1])]
        return {"any_of": parts} if all(part is not None for part in parts) else None
    if kind == "not":
        inner = bit_desc(bit[1])
        return {"not": inner} if inner is not None else None
    if kind in ("v<<", "v~"):
        inner = word_desc(bit[1])
        return {"flag_of": FLAG_OF[kind][0], "op": FLAG_OF[kind][1], "args": [inner]} if inner is not None else None
    left, right = word_desc(bit[1]), word_desc(bit[2])
    if left is None or right is None:
        return None
    return {"flag_of": FLAG_OF[kind][0], "op": FLAG_OF[kind][1], "args": [left, right]}


def text(desc):
    """A description in words."""
    if desc is None:
        return "a value the pass does not follow"
    if "const" in desc:
        return str(desc["const"])
    if desc.get("input"):
        return "x"
    if "param" in desc:
        return "parameter %d" % desc["param"]
    if "on_entry_register" in desc:
        return "%s as it was on entry to the frame" % (["R%d" % r for r in range(8)] + ["X", "Y"])[desc["on_entry_register"]]
    if "bits" in desc:
        return "[" + ", ".join(text(bit) for bit in desc["bits"]) + "]"
    if "bit" in desc:
        return "bit %d of %s" % (desc["bit"], text(desc["of"]))
    if "flag_of" in desc:
        return "the %s flag of %s(%s)" % (desc["flag_of"], desc["op"], ", ".join(text(arg) for arg in desc["args"]))
    if "op" in desc:
        if desc["op"] in ("ASL", "LSR"):
            return "%s(%s)" % (desc["op"], text(desc["args"][0]))
        sign = {"ADD": "+", "SUB": "-", "NEG": "-", "CMP": "-", "AND": "&", "OR": "|"}[desc["op"]]
        return "(%s %s %s)" % (text(desc["args"][0]), sign, text(desc["args"][1])) if len(desc["args"]) > 1 else "(-%s)" % text(desc["args"][0])
    if "zero_of" in desc:
        return "whether %s is zero" % text(desc["zero_of"])
    if "any_of" in desc:
        return "either " + " or ".join(text(part) for part in desc["any_of"])
    if "all_of" in desc:
        return "both " + " and ".join(text(part) for part in desc["all_of"])
    if "not" in desc:
        return "not (%s)" % text(desc["not"])
    if "on_entry" in desc:
        return "%s as it was on entry to the frame" % desc["on_entry"]
    return "a value the pass does not follow"


def has_flag(desc):
    """Does this description say that a bit is a status flag, or is it built from one that does?"""
    if not isinstance(desc, dict):
        return False
    if "flag_of" in desc or "zero_of" in desc or "on_entry" in desc:
        return True
    if "bit" in desc:
        return has_flag(desc["of"])
    if "op" in desc:
        return any(has_flag(arg) for arg in desc["args"])
    if "any_of" in desc:
        return any(has_flag(part) for part in desc["any_of"])
    if "all_of" in desc:
        return any(has_flag(part) for part in desc["all_of"])
    if "not" in desc:
        return has_flag(desc["not"])
    return False


def evaluate(desc, x, params, entry=0, registers=None):
    """The value of a description on one frame: a word (0..65535) or a bit, as the description says. x is the input
    sample as a 16-bit word; params {index: word} the mailbox; entry the status register on entry to the frame.
    Both sides use it: the analyst to check a described output against every sample, the prediction to build a
    model from a description. A description it does not read is an error, never a guess."""
    if "const" in desc:
        return desc["const"]
    if desc.get("input"):
        return x
    if "param" in desc:
        return params.get(desc["param"], 0)
    if "on_entry_register" in desc:
        return registers[desc["on_entry_register"]]
    if "bits" in desc:
        return sum(evaluate(bit, x, params, entry, registers) << k for k, bit in enumerate(desc["bits"]))
    if "bit" in desc:
        return evaluate(desc["of"], x, params, entry, registers) >> desc["bit"] & 1
    if "flag_of" in desc:
        args = [evaluate(arg, x, params, entry, registers) for arg in desc["args"]]
        if desc["op"] == "ADD":
            return int(args[0] + args[1] >= 0x10000) if desc["flag_of"] == "C" else int(s16(args[0]) + s16(args[1]) != s16(sum(args) & 0xFFFF))
        if desc["op"] == "SUB":
            return int(args[0] < args[1]) if desc["flag_of"] == "C" else int(s16(args[0]) - s16(args[1]) != s16((args[0] - args[1]) & 0xFFFF))
        if desc["op"] == "CMP":
            return int(s16(args[0]) < s16(args[1]))
        if desc["op"] == "ASL":
            return int(s16(args[0]) * 2 != s16(args[0] << 1 & 0xFFFF))
        return int(-s16(args[0]) != s16(-args[0] & 0xFFFF))            # NEG
    if "op" in desc:
        args = [evaluate(arg, x, params, entry, registers) for arg in desc["args"]]
        if desc["op"] == "ADD":
            return (args[0] + args[1]) & 0xFFFF
        if desc["op"] == "SUB":
            return (args[0] - args[1]) & 0xFFFF
        if desc["op"] == "ASL":
            return args[0] << 1 & 0xFFFF
        if desc["op"] == "LSR":
            return args[0] >> 1
        if desc["op"] == "AND":
            return args[0] & args[1]
        if desc["op"] == "OR":
            return args[0] | args[1]
        return -args[0] & 0xFFFF                              # NEG
    if "zero_of" in desc:
        return int(evaluate(desc["zero_of"], x, params, entry, registers) == 0)
    if "any_of" in desc:
        return int(any(evaluate(part, x, params, entry, registers) for part in desc["any_of"]))
    if "all_of" in desc:
        return int(all(evaluate(part, x, params, entry, registers) for part in desc["all_of"]))
    if "not" in desc:
        return 1 - evaluate(desc["not"], x, params, entry, registers)
    if "on_entry" in desc:
        return entry >> NAMES.index(desc["on_entry"]) & 1
    raise ValueError("a description the prediction code does not read: %r" % (desc,))


# ---- the pass ------------------------------------------------------------------------------------------------------
class Pass:
    """One frame: the instruction addresses it ran, in order, and the decoded code."""

    def __init__(self, pcs, code, sfr):
        self.pcs, self.code, self.sfr = list(pcs), code, sfr
        self.regs = [UNKNOWN] * 10                     # R0..R7, X, Y
        self.stored = [None] * 10                      # for a register the pass does not follow: what was stored in it
        self.flags, self.flags_pc = [("f0", i) for i in range(5)], [None] * 5
        self.actions, self.path, self.ops = [], [], {}  # ops: step -> (mnemonic, destination, source), each (vector, register)
        self.read_flags, self.read_pc = {}, {}         # step of a read of SR -> the flags as they were read
        self.mailbox = False                           # the programme wrote the mailbox: later reads are not inputs
        self.entry = (0,) * 10                         # the registers on entry to the frame, as the emulator had them

    def reg(self, code):
        """The register a destination or operand field names, as an index into regs, or None."""
        top = code >> 6
        if top == 0 and code & 15 < 8 and code >> 4 & 3 == 0:
            return code & 15
        if top == 2 and self.sfr[code & 63] in ("X", "Y"):
            return 8 if self.sfr[code & 63] == "X" else 9
        return None

    def is_sr(self, code):
        return code == 0x09

    def note(self, kind, pc, **rest):
        """An action, with the branch decisions that led to it and the check counts of its own instruction."""
        self.actions.append(dict(kind=kind, pc=pc, step=self.j, path=list(self.path), check=[0, 0], **rest))
        return self.actions[-1]

    def resolve(self, bit):
        """A bit with every flag read replaced by what that flag was when it was read, at every level: a flag at a
        later read may itself be an expression in an earlier one. A read only ever rests on reads before it in the
        frame, so this always ends."""
        if not isinstance(bit, tuple):
            return bit
        if bit[0] == "f":
            return self.resolve(self.read_flags.get(bit[2], [None] * 5)[bit[1]])
        return tuple(self.resolve(part) for part in bit)

    def describe(self, vec):
        """A vector as data, with the flags it read resolved."""
        return None if vec is None else word_desc(tuple(self.resolve(bit) for bit in vec))

    def operand(self, code, ext):
        """A source operand: its vector, and the register it came from where it is one (None otherwise)."""
        top = code >> 6
        if top == 0:
            if code & 15 < 8:
                return (self.regs[code & 15], code & 15) if code >> 4 & 3 == 0 else (UNKNOWN, None)
            if self.is_sr(code):
                return self.read_sr(), None
            return UNKNOWN, None                       # the accumulator
        if top == 1:
            return const(code & 63), None
        if top == 2:
            name = self.sfr[code & 63]
            if name in ("X", "Y"):
                index = 8 if name == "X" else 9
                return self.regs[index], index
            if name == "ADC":
                return tuple(("x", k, self.j) for k in range(16)), None
            if name == "PARAM" and not self.mailbox:
                return tuple(("p", self.sel, k, self.j) for k in range(16)), None
            return UNKNOWN, None
        return const(ext & 0xFFFF), None

    def read_sr(self):
        """The status register as a source: recorded, with what each flag is at this moment, and checked."""
        self.read_flags[self.j], self.read_pc[self.j] = list(self.flags), list(self.flags_pc)
        self.note("sr_read", self.pc, read=[(self.flags[i], self.flags_pc[i]) for i in range(5)], after=self.decisions())
        for i in range(5):
            self.check(self.flags[i], self.env["f"][self.j] >> i & 1)
        return tuple(("f", i, self.j) for i in range(5)) + (0,) * 11

    def decisions(self):
        """The conditional branches this frame took to arrive here: (pc, taken) for each."""
        return [[pc, taken] for pc, _, taken in self.path]

    def check(self, bit_or_vec, actual, whole=False):
        """Count one comparison of an expression with what the emulator produced."""
        try:
            made = word(bit_or_vec, self.env) if whole else value(bit_or_vec, self.env)
        except Unknown:
            return
        if not (stated(bit_or_vec) if whole else complete(bit_or_vec)):
            return
        self.counts[1] += 1
        self.counts[0] += int(made == actual)

    def check_operands(self, j, *operands):
        """The register operands of the instruction at step j, as they were before it, against the emulator's."""
        before = self.concrete[j - 1][0] if j else self.entry
        for vec, index in operands:
            if index is None or not stated(vec):
                continue
            self.counts[1] += 1
            self.counts[0] += int(word(vec, self.env) == before[index])

    def store(self, index, vec):
        """A register takes a vector; Z and N follow it; the value is compared with the emulator's."""
        self.regs[index], self.stored[index] = vec, None
        self.set16(vec)
        if index < 10:
            self.check(vec, self.concrete[self.j][0][index], whole=True)

    def set16(self, result, carry=None, overflow=None):
        self.flags[2], self.flags_pc[2] = z(result), self.pc
        self.flags[3], self.flags_pc[3] = result[15], self.pc
        if carry is not None:
            self.flags[1], self.flags_pc[1] = fold(carry), self.pc
        if overflow is not None:
            new = or_flag(self.flags[4], overflow)
            if new != self.flags[4]:
                self.flags_pc[4] = self.pc
            self.flags[4] = new

    def accumulator(self, index=None):
        """An instruction wrote the accumulator: this pass does not follow it, so Z, N and V are not known."""
        self.flags[2] = self.flags[3] = self.flags[4] = None
        self.flags_pc[2] = self.flags_pc[3] = self.flags_pc[4] = None
        if index is not None:
            self.regs[index], self.stored[index] = UNKNOWN, None

    def unary(self, index, op, vec):
        """LSR, ASL or NEG on an operand: the result, the flags, and a record of the operand."""
        self.ops[self.j] = (OPS[op], (vec, index), None)
        result = lsr(vec) if op == 0x06 else asl(vec) if op == 0x07 else neg(vec)
        if op == 0x06:
            self.set16(result, carry=fold(vec[0]))
        elif op == 0x07:
            self.set16(result, carry=fold(vec[15]), overflow=("v<<", vec))
        else:
            self.set16(result, overflow=("v~", vec))
        return result

    def put(self, d, ext, vec, store=None):
        """The destination of a MOVE."""
        index = self.reg(d)
        if self.is_sr(d):
            self.note("sr_write", self.pc, bits=list(vec[:5]), after=self.decisions())
            for i in range(5):
                self.check(vec[i], self.concrete[self.j][1] >> i & 1)
            self.flags = list(vec[:5])
            self.flags_pc = [self.pc if bit is not None else None for bit in vec[:5]]
        elif index is not None:
            self.store(index, vec)
        elif d >> 6 == 2:
            name = self.sfr[d & 63]
            if name == "DAC":
                self.note("output", self.pc, vec=vec, store=store, after=self.decisions())
                if self.env["y"] is not None:
                    self.check(vec, self.env["y"], whole=True)
            if name in ("PARAM", "PARAMSEL"):
                self.mailbox = True
            self.set16(vec)
        elif d >> 6 == 0 and d & 15 == 8:
            self.accumulator()
        else:
            self.set16(vec)                              # memory

    def finish(self, first, before):
        for action in self.actions[first:]:
            action["check"] = [self.counts[k] - before[k] for k in range(2)]

    def run(self, env, concrete):
        """Follow the frame. env is what the frame read: x, the mailbox words by step, the status at each read and
        on entry, y the output word if the frame ended in one. concrete is the emulator's own record, one row per
        step: the ten registers, the status, the address that last changed each flag, the parameter index and the
        accumulator. Returns the actions of the frame."""
        self.env, self.concrete, self.counts = env, concrete, [0, 0]
        self.env["r0"] = self.entry                     # a register carried from the frame before is an input of this one
        self.regs = [tuple(("r0", r, k) for k in range(16)) for r in range(10)]
        for self.j, self.pc in enumerate(self.pcs):
            if self.j >= len(concrete):                # the instruction faulted before its row was written
                break
            self.sel = concrete[self.j][3]
            ins = self.code.get(self.pc)
            if ins is None:
                break
            op, a, x, d, ext, size = ins
            first, before = len(self.actions), list(self.counts)
            if op == 0x01:
                vec, index = self.operand(x, ext)
                self.put(d, ext, vec, store=None if vec is not UNKNOWN else self.stored[index] if index is not None else None)
            elif op in (0x02, 0x03, 0x04, 0x05, 0x09):
                source, s_index = self.operand(x, ext)
                index = self.reg(d)
                if a:
                    self.accumulator()
                else:
                    dest, d_index = (self.read_sr(), None) if self.is_sr(d) else \
                        (self.regs[index], index) if index is not None else (UNKNOWN, None)
                    self.ops[self.j] = (OPS[op], (dest, d_index), (source, s_index))
                    if op == 0x04:
                        result, carry, overflow = both_words(dest, source, "and"), None, None
                    elif op == 0x05:
                        result, carry, overflow = both_words(dest, source, "or"), None, None
                    else:
                        result = add(dest, source) if op == 0x02 else sub(dest, source)
                        carry, overflow = ("c+" if op == 0x02 else "c-", dest, source), ("v+" if op == 0x02 else "v-", dest, source)
                    if op == 0x09:
                        self.flags[2], self.flags_pc[2] = z(result), self.pc
                        self.flags[3], self.flags_pc[3] = fold(("n<", dest, source)), self.pc
                        self.flags[1], self.flags_pc[1] = fold(carry), self.pc
                    else:
                        self.set16(result, carry, overflow)
                        if index is not None:
                            self.store(index, result)
            elif op in (0x0A, 0x0B, 0x0C, 0x12, 0x13, 0x14):
                self.accumulator()
            elif op in (0x10, 0x11):
                index = self.reg(d)
                if index is not None:
                    self.accumulator(index)
                    self.stored[index] = OPS[op]        # a stored accumulator the pass does not follow, by name
                elif d >> 6 == 2 and self.sfr[d & 63] == "DAC":
                    self.note("output", self.pc, vec=UNKNOWN, store=OPS[op], after=self.decisions())
            elif op in (0x06, 0x07, 0x08):
                index = self.reg(d)
                if index is None:
                    self.accumulator()
                else:
                    self.store(index, self.unary(index, op, self.regs[index]))
            elif op in BRANCH_FLAG:
                flag = BRANCH_FLAG[op]
                taken = self.j + 1 < len(self.pcs) and self.pcs[self.j + 1] == ext
                self.note("branch", self.pc, flag=flag, condition=self.flags[flag], set_by=self.flags_pc[flag], taken=taken)
                self.path.append((self.pc, self.flags[flag], taken))
                self.check(self.flags[flag], self.concrete[self.j][1] >> flag & 1)
            self.finish(first, before)
        return self.actions


def self_test():
    """Each rule of the pass on a value worked out by hand from isa.md section 5."""
    one, top = const(1), const(0x8000)
    # Found by the per-frame check, on neg_flags: a negated word was evaluated as the word itself
    if value(("w", 15, "neg", one, None), {}) != 1 or value(("w", 15, "add", one, one), {}) != 0 or value(("w", 14, "sub", one, one), {}) != 0:
        raise RuntimeError("a word expression evaluates to its own bits")
    if value(("v~", top), {}) != 1 or value(("v~", one), {}) != 0 or value(("v<<", top), {}) != 1 or value(("v<<", one), {}) != 0:
        raise RuntimeError("the overflow of NEG and of ASL")
    if fold(("v-", const(300), const(1))) != 0 or fold(("c+", const(0xFFFF), const(1))) != 1 or fold(("p", 0, 0, 3)) != ("p", 0, 0, 3):
        raise RuntimeError("an expression that depends on nothing read is a constant; one that does is not")
    x = tuple(("x", k, 0) for k in range(16))
    flag = or_flag(or_flag(("f0", 4), ("v+", x, x)), ("v+", x, x))
    if flag != ("ors", (("f0", 4), ("v+", x, x))) or or_flag(flag, 1) != 1 or or_flag(0, ("v+", x, x)) != ("v+", x, x):
        raise RuntimeError("a flag that is only ever set keeps its alternatives once each")
    doubled = add(x, x)
    if add(x, const(0)) is not x or word(doubled, {"x": 20000}) != 40000 or word(neg(x), {"x": 8000}) != 0xE0C0 \
            or word(asl(x), {"x": 0x7FFF}) != 0xFFFE or word(lsr(x), {"x": 1}) != 0:
        raise RuntimeError("the word operations: -8000 is 0xE0C0, 0x7FFF doubled is 0xFFFE, 1 halved is 0")
    if not complete(doubled) or complete(add(add(doubled, doubled), add(doubled, doubled))):
        raise RuntimeError("an expression too large to be followed with confidence is not followed")
    # two words ORed where no bit of either is a constant mask: each bit is one, the other or both
    together = both_words(doubled, add(x, const(2)), "or")
    if word(together, {"x": 1}) != 3 or bit_desc(together[3]) != {"any_of": [{"bit": 3, "of": {"op": "ADD", "args": [{"input": True}, {"input": True}]}},
                                                                                   {"bit": 3, "of": {"op": "ADD", "args": [{"input": True}, {"const": 2}]}}]}:
        raise RuntimeError("a bit of two words ORed")
    seven, counter = const(7), add(x, const(1))
    masked = both_words(counter, seven, "and")
    if word(masked, {"x": 6}) != 7 or word(masked, {"x": 7}) != 0 or bit_desc(masked[2]) != {"bit": 2, "of": {"op": "ADD", "args": [{"input": True}, {"const": 1}]}} \
            or bit_desc(masked[3]) != {"const": 0} or text(word_desc(masked)) != "((x + 1) & 7)" \
            or bit_desc(both_words(x, const(16), "and")[4]) != {"bit": 4, "of": {"input": True}}:
        raise RuntimeError("a mask on a word: bit by bit where the mask is not constant, a bit of the word where it is")
    if text(bit_desc(("ors", (("f0", 4), ("v+", x, x))))) != "either V as it was on entry to the frame or the V flag of ADD(x, x)" \
            or text(bit_desc(("not", ("p", 3, 0, 2)))) != "not (bit 0 of parameter 3)":
        raise RuntimeError("a description in words")
    print("bitflow: self-test passed")


if __name__ == "__main__":
    self_test()
