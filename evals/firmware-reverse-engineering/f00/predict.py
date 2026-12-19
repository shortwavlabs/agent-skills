"""Prediction check: is the analyst's description enough to reproduce a programme without its emulator?

The criteria are fixed in qualification.md before this file was written. A model is built from the description
alone: the label, its parameters, the data-ROM values read, the per-frame kernel, the measured statements of the
semantics section (what each output, each write of the status register and each branch is an expression of), and a
control period and phase read from traces of stimuli without a mailbox write. Where the description leaves a
choice, the model chooses on the stimulus named "impulse" and says so; every other stimulus is a prediction.
Nothing is adjusted after a failure: a model that misses is a finding about the description.

Criteria B-4 (the second freeze): a description that says what a value is can be evaluated (evaluate), and the
models of its four labels are built from nothing else. For a programme whose description says how the status
register is written, the model takes the selection of saturation from that (saturation_from), never from an
assumption.
Standard library only.
"""
from fractions import Fraction
from math import gcd

import bitflow

TOP, LOW = (1 << 31) - 1, -(1 << 31)     # the accumulator's limit when saturation is selected
FLAGS = ("SA", "C", "Z", "N", "V")


def s16(v):
    v &= 0xFFFF
    return v - 0x10000 if v & 0x8000 else v


def rounded(a):                           # an accumulator stored rounded half up
    return s16((a + 0x8000) >> 16)


def truncated(a):                         # an accumulator stored truncated toward minus infinity
    return s16(a >> 16)


# ---- the models: each returns run(inputs, mailbox writes, control) -> outputs -------------------------------------------
def gain_model(g, store):
    def run(xs, writes, control):
        return [store(2 * g * s16(x)) for x in xs]
    return run


def pass_through_model():
    def run(xs, writes, control):
        return [s16(x) for x in xs]
    return run


def one_pole_increment_model(a):
    def run(xs, writes, control):
        y, out = 0, []
        for x in xs:
            y = truncated((y << 16) + 2 * a * s16(x - y))
            out.append(y)
        return out
    return run


def one_pole_direct_model(a, b):
    def run(xs, writes, control):
        y, out = 0, []
        for x in xs:
            y = truncated(2 * a * s16(x) + 2 * b * y)
            out.append(y)
        return out
    return run


def comb_model(delay, g, store):
    def run(xs, writes, control):
        ring, p, out = [0] * delay, 0, []
        for x in xs:
            y = store((s16(x) << 16) + 2 * g * ring[p])
            ring[p] = y
            p = (p + 1) % delay
            out.append(y)
        return out
    return run


def fir_model(taps, store, limit=True):
    """taps: [(delay, coefficient)]. An integer coefficient is in the machine's units, where 32768 makes 2 c x equal
    x; a Fraction is a gain, output over input, as an impulse response measures one. run takes limit_at(frame):
    while it holds, the taps are taken newest first and the accumulator is limited to +-(1 - 2^-15) after each
    product. A gain that is a Fraction is summed exactly over a common denominator, and the accumulator is stored
    once, as the machine stores it."""
    depth = max(k for k, _ in taps) + 1
    exact = [(k, Fraction(2 * c) if isinstance(c, int) else 2 * c * 32768) for k, c in taps]   # 2 c x in the machine's units
    common = 1
    for _, term in exact:
        common = common * term.denominator // gcd(common, term.denominator)
    scaled = [(k, int(term * common)) for k, term in exact]     # integers: the accumulator is their sum over `common`

    def put(a):                                          # a is the accumulator in units of 2^16 / common
        if common == 1:
            return store(a)
        return s16((a + 0x8000 * common) // (0x10000 * common)) if store is rounded else s16(a // (0x10000 * common))

    def one(hist, limited):
        if not limited:
            return put(sum(c * hist[k] for k, c in scaled))
        a, top, low = 0, TOP * common, LOW * common
        for k, c in scaled:
            a = max(low, min(top, a + c * hist[k]))
        return put(a)

    def run(xs, writes, control, limit_at=None):
        hist, out = [0] * depth, []
        for n, x in enumerate(xs):
            hist.insert(0, s16(x))
            del hist[depth:]
            out.append(one(hist, limit is not None and limit_at is not None and limit_at(n)))
        return out
    return run


def ticks(control, n):
    return control is not None and n >= control[2] and (n - control[1]) % control[0] == 0


def stepped_gain_model():
    def run(xs, writes, control):
        c, last, out = 0, -1, []
        for n, x in enumerate(xs):
            if ticks(control, n):
                seen = [v for f, _, v in writes if last < f <= n]
                if seen:
                    c = s16(seen[-1])
                last = n
            out.append(rounded(2 * c * s16(x)))
        return out
    return run


def constant_model(c):
    def run(xs, writes, control):
        return [s16(c)] * len(xs)
    return run


def flags_model(bits):
    """Each bit of the output is the described flag of the described operation on the described operands."""
    def run(xs, writes, control):
        return [s16(bitflow.evaluate({"bits": bits}, x & 0xFFFF, {})) for x in xs]
    return run


def latched_model(fire, when_set, when_clear):
    """The flag is set by the described overflow and never written: from the first frame that sets it, the output
    is what the branch gives while it is set."""
    def run(xs, writes, control):
        latched, out = False, []
        for x in xs:
            word = x & 0xFFFF
            latched = latched or bool(bitflow.evaluate(fire, word, {}))
            out.append(s16(bitflow.evaluate(when_set if latched else when_clear, word, {})))
        return out
    return run


def stepped_select_model(sel, bit, when_set, when_clear):
    """At each control tick after a mailbox write, the described bit of the described word is read into the flag the
    branch tests; the output follows it until the next such tick."""
    def run(xs, writes, control):
        on, last, out = False, -1, []
        for n, x in enumerate(xs):
            if ticks(control, n):
                seen = sorted((f, v) for f, s, v in writes if s == sel and last < f <= n)
                if seen:
                    on = bool(seen[-1][1] >> bit & 1)
                last = n
            out.append(s16(bitflow.evaluate(when_set if on else when_clear, x & 0xFFFF, {})))
        return out
    return run


def described(report, what):
    return [item for item in report.get("semantics", {}).get("items", []) if item.get("what") == what]


def parameter_of(desc):
    """The one mailbox word a description depends on, or None where it depends on none, on several, or on the input."""
    found, clean = set(), True

    def walk(part):
        nonlocal clean
        if not isinstance(part, dict):
            return
        if "param" in part:
            found.add(part["param"])
        if part.get("input") or "on_entry_register" in part or "on_entry" in part:
            clean = False
        for key in ("of", "not", "zero_of"):
            walk(part.get(key))
        for key in ("any_of", "args", "bits"):
            for member in part.get(key, []) or []:
                walk(member)
    walk(desc)
    return next(iter(found)) if clean and len(found) == 1 else None


def saturation_from(report):
    """From the description alone: two writes of SA that follow the two outcomes of one branch, and what that branch
    decides on. None where the description does not say; else a function of the mailbox words that gives the SA
    written, with a note of what it rests on."""
    branches = {item["id"]: item for item in described(report, "branch")}
    writes = {}
    for item in described(report, "sr_write"):
        sa, after = (item.get("writes") or {}).get("SA"), item.get("after")
        if isinstance(sa, dict) and "const" in sa and isinstance(after, dict) and after.get("branch") in branches:
            writes[(after["branch"], after["taken"])] = (sa["const"], item["id"])
    for (branch_id, taken), (value, write_id) in sorted(writes.items()):
        other, branch = writes.get((branch_id, not taken)), branches[branch_id]
        if other is None or len(branch.get("conditions", [])) != 1:
            continue
        cond = branch["conditions"][0]["condition"]
        sel = parameter_of(cond)
        if sel is None:
            continue

        def select(words, cond=cond, taken=taken, mine=value, theirs=other[0], sel=sel):
            return mine if bool(bitflow.evaluate(cond, 0, {sel: words.get(sel, 0)})) == taken else theirs
        select.note = "SA is %d after the branch at 0x%04X is %s and %s otherwise (%s, %s); the branch decides on %s" % (
            value, branch["pc"], "taken" if taken else "not taken", other[0], write_id, other[1], bitflow.text(cond))
        select.parameter = sel
        return select
    return None


def smoothed_gain_model(k):
    """A first-order smoother: c moves by k (t - c) each frame, before the output of that frame."""
    def run(xs, writes, control):
        c, t, last, out = 0, 0, -1, []
        for n, x in enumerate(xs):
            if ticks(control, n):
                seen = [v for f, _, v in writes if last < f <= n]
                if seen:
                    t = seen[-1] & 0xFFFF
                last = n
            c = truncated((c << 16) + 2 * k * s16(t - c))
            out.append(rounded(2 * s16(c) * s16(x)))
        return out
    return run


# ---- from the description to candidate models ------------------------------------------------------------------------
def timing(facts, quiet):
    """(period, phase, first tick) from the frames with more instructions, in stimuli without a mailbox write."""
    for st in quiet:
        runs = facts.get(st["name"], {}).get("count_runs", {})
        steady = {int(c): v for c, v in runs.items() if v[0] >= 2}
        if len(steady) < 2:
            continue
        count, first, gaps = steady[max(steady)]
        return (max(gaps), first % max(gaps), first) if gaps else None
    return None


def build(report, control, amp):
    """[(note, run)]: every model the description admits."""
    label = report["classification"]["label"]
    par = report["classification"]["parameters"]
    kernel = report["kernel"]
    rom = sorted(set(report["rom_values"].values()))
    store = truncated if any(t.startswith("STA") for t in kernel) else rounded
    direct = any(t.startswith("MOVE ") and t.endswith(", A") for t in kernel)
    name = {rounded: "rounded", truncated: "truncated"}[store]
    out = []
    if label == "gain" and len(rom) == 1:
        out.append(("y = %s(2 g x), g = data-ROM word %d" % (name, rom[0]), gain_model(rom[0], store)))
    elif label == "pass_through":
        out.append(("y = x", pass_through_model()))
    elif label == "one_pole" and par.get("form") == "increment" and len(rom) == 1:
        out.append(("y = trunc(y + a (x - y)), a = data-ROM word %d" % rom[0], one_pole_increment_model(rom[0])))
    elif label == "one_pole" and par.get("form") == "direct" and len(rom) == 2:
        for a, b in ((rom[0], rom[1]), (rom[1], rom[0])):
            out.append(("y = trunc(a x + b y), a = %d, b = %d" % (a, b), one_pole_direct_model(a, b)))
    elif label == "feedback_comb" and len(rom) == 1:
        for st in (rounded, truncated):
            out.append(("y = %s(x + g y[n-%d]), g = data-ROM word %d" % ({rounded: "rounded", truncated: "truncated"}[st], par["delay"], rom[0]),
                        comb_model(par["delay"], rom[0], st)))
    elif label == "fir" and par.get("taps"):
        taps, measured = [], []
        for k, text in par["taps"]:
            h, w = Fraction(text), None
            if len(rom) == 1 and rom[0]:
                # a tap that is a whole multiple of the one data-ROM word read, to within half a step of its measurement
                ratio = h * 32768 / rom[0]
                if abs(ratio - round(ratio)) <= Fraction(32768, 2 * amp * rom[0]):
                    w = round(ratio) * rom[0]
            if w is None and direct and k == 0:
                w = 32768                                # the kernel loads the input straight into the accumulator
            taps.append((k, w if w is not None else h))
            if w is None:
                measured.append(k)
        terms = ["x[n-%d]" % k if c == 32768 else "%d/32768 x[n-%d]" % (c, k) if isinstance(c, int) else "(%s) x[n-%d]" % (c, k)
                 for k, c in taps]
        note = "y = %s(%s)" % (name, " + ".join(terms)) + ("; taps %s as measured" % measured if measured else "")
        made = fir_model(taps, store)
        made.limits = True                             # this model can test a limit of the accumulator
        out.append((note, made))
    elif label == "stepped_gain":
        out.append(("y = round(c x); c is the mailbox value from each control tick", stepped_gain_model()))
    elif label == "smoothed_gain" and len(rom) == 1:
        out.append(("c += k (t - c) with truncation, k = data-ROM word %d, t the mailbox value; y = round(c x)" % rom[0],
                    smoothed_gain_model(rom[0])))
    elif label == "constant_output":
        out.append(("y = %d on every frame: the word the output instruction writes, as its statement names it" % par["value"],
                    constant_model(par["value"])))
    elif label == "flags_of_input":
        for item in described(report, "output"):
            if "bits" in item.get("value", {}):
                out.append(("y is built bit by bit: each bit is the flag of the operation on the operands its statement names",
                            flags_model(item["value"]["bits"])))
    elif label == "overflow_latched":
        for first, second, fire in latched_terms(report):
            out.append(("y = %s until the first frame in which the %s flag is set, and %s from that frame on; the flag is never written"
                        % (bitflow.text(second["value"]), "V", bitflow.text(first["value"])), latched_model(fire, first["value"], second["value"])))
    elif label == "stepped_polarity":
        for write in described(report, "sr_write"):
            flag = (write.get("writes") or {}).get("V")
            if isinstance(flag, dict) and "bit" in flag and "param" in flag["of"]:
                for first, second, _ in latched_terms(report, flag_value=flag):
                    out.append(("y = %s while bit %d of parameter %d, read into V at each control tick, is 1; %s otherwise"
                                % (bitflow.text(first["value"]), flag["bit"], flag["of"]["param"], bitflow.text(second["value"])),
                                stepped_select_model(flag["of"]["param"], flag["bit"], first["value"], second["value"])))
    return out


def latched_terms(report, flag_value=None):
    """(value while the branch is taken, value while it is not, what sets the flag): for each output that differs
    with the outcome of a branch on V whose condition is a described expression. With flag_value, only a branch
    that has read exactly that."""
    branches = {item["id"]: item for item in described(report, "branch") if item.get("flag") == "V"}
    out = []
    for item in described(report, "output"):
        value = item.get("value")
        if not isinstance(value, dict) or "by_branch" not in value:
            continue
        first, second = value["by_branch"]
        branch = branches.get(first["branch"])
        if branch is None:
            continue
        conditions = [row["condition"] for row in branch.get("conditions", [])]
        if flag_value is not None:
            if flag_value in conditions:
                out.append((first, second, flag_value))
            continue
        for cond in conditions:
            terms = cond.get("any_of", [cond])
            rest = [term for term in terms if term != {"on_entry": "V"}]
            if {"on_entry": "V"} in terms and len(rest) == 1:
                out.append((first, second, rest[0]))
    return out


def check(report, stimuli, runs, facts, until_write=False):
    """The prediction result for one fixture, or None when no model applies or the identification stimulus is missing.
    until_write: PC-2's cutoff, for the fixtures whose criterion says so and no others: a stimulus is compared up to
    the frame before the trace first shows a write of the status register, and what follows is reported, not judged."""
    identify = next((st for st in stimuli if st["name"] == "impulse" and st["inputs"]), None)
    base = runs.get("impulse") if identify else None
    if not identify or not base or base["status"] != "ok" or len(base["outputs"]) != len(identify["inputs"]):
        return None
    amp = identify["inputs"][0]
    control = timing(facts, [st for st in stimuli if not st["params"]])
    tried, good = [], []
    for note, run in build(report, control, amp):
        tried.append(note)
        if run(identify["inputs"], identify["params"], control) == base["outputs"]:
            good.append((note, run))
    result = {"control": control, "tried": tried, "stimuli": {}}
    if not good:
        result["model"] = None
        return result
    note, run = good[0]
    result["model"] = note
    result["ambiguous"] = [n for n, _ in good[1:]]
    for st in stimuli:
        got_run = runs.get(st["name"])
        if not got_run or got_run["status"] != "ok" or len(got_run["outputs"]) != len(st["inputs"]):
            result["stimuli"][st["name"]] = {"excluded": got_run["status"] if got_run else "not run"}
            continue
        want = got_run["outputs"]
        # PC-2 as written: "up to the frame before the trace first shows a write of the status register". The write is
        # in the status trace. (The first version looked for a memory-trace event, ["W", "SR"], which no emulator
        # emits: with a trace that held no status events the cutoff never came. See qualification.md, PC-2.)
        cutoff = next((i for i, events in enumerate(got_run.get("status_events", [])) if any(e and e[0] == "W SR" for e in events)), len(want)) \
            if until_write else len(want)
        got = run(st["inputs"], st["params"], control)
        errors = [abs(a - b) for a, b in zip(got, want)]
        entry = {"compared": cutoff, "status_register_written": cutoff < len(want), "max_error": max(errors[:cutoff], default=0)}
        if any(errors):
            entry["first_difference"] = next(i for i, e in enumerate(errors) if e)
            entry["max_error_anywhere"] = max(errors)
        # After the fact, and said as such: where the model fails after a control tick that reads the parameter
        # register, is the failure the accumulator's limit, switched by bit 0 of what each such tick reads?
        reads = [i for i, f in enumerate(got_run.get("frames", [])) if ["R", "PARAM"] in f[1] and st["params"]]
        if reads and any(errors[reads[0]:]) and getattr(run, "limits", False):
            def limit_at(n):
                on = False
                for tick in reads:
                    if tick > n:
                        break
                    seen = [v for f, _, v in st["params"] if f <= tick]
                    if seen:
                        on = bool(seen[-1] & 1)
                return on
            limited = run(st["inputs"], st["params"], control, limit_at)
            tail = [abs(a - b) for a, b in zip(limited[reads[0]:], want[reads[0]:])]
            entry["limit_hypothesis"] = {"ticks": reads, "samples": len(tail), "max_error": max(tail, default=0)}
        result["stimuli"][st["name"]] = entry
    # B-4: the selection of saturation as the description gives it, compared on every sample of every stimulus
    select = saturation_from(report)
    if select is not None and getattr(run, "limits", False):
        samples, worst = 0, 0
        for st in stimuli:
            got_run = runs.get(st["name"])
            if not got_run or got_run["status"] != "ok" or len(got_run["outputs"]) != len(st["inputs"]):
                continue
            sa, last = 0, -1

            def limit_at(n, st=st):                   # asked for frames in order: the SA written at the last tick
                nonlocal sa, last
                if ticks(control, n):
                    seen = sorted((f, v) for f, s, v in st["params"] if s == select.parameter and last < f <= n)
                    if seen:
                        sa = select({select.parameter: seen[-1][1] & 0xFFFF})
                    last = n
                return bool(sa)
            strict = run(st["inputs"], st["params"], control, limit_at)
            errors = [abs(a - b) for a, b in zip(strict, got_run["outputs"])]
            samples, worst = samples + len(errors), max(worst, max(errors, default=0))
        result["strict"] = {"samples": samples, "max_error": worst, "selection": select.note}
    return result


def self_test():
    """Each model against a value worked out by hand."""
    if gain_model(19661, rounded)([8000], [], None) != [4800]:
        raise RuntimeError("gain")
    if one_pole_increment_model(9830)([8000, 0, 0], [], None) != [2399, 1679, 1175]:
        raise RuntimeError("one pole, increment form: floor(0.2999878 * 8000) = 2399")
    if comb_model(5, 24576, rounded)([8000] + [0] * 5, [], None) != [8000, 0, 0, 0, 0, 6000]:
        raise RuntimeError("feedback comb")
    if comb_model(5, 24576, truncated)([1] + [0] * 5, [], None) != [1, 0, 0, 0, 0, 0]:
        raise RuntimeError("a truncating store ends a small tail at once; a rounding one does not")
    if fir_model([(0, 32768), (5, 24576)], rounded)([8000] + [0] * 5, [], None) != [8000, 0, 0, 0, 0, 6000]:
        raise RuntimeError("a direct path and one tap")
    # ticks at frames 4, 20, ...: a write at frame 8 is first applied at frame 20, not at the tick of frame 4
    stepped = stepped_gain_model()([8000] * 24, [(8, 0, 16384)], (16, 4, 4))
    if stepped[19] != 0 or stepped[20] != 4000:
        raise RuntimeError("a stepped gain takes the mailbox value at the first tick after the write")
    if smoothed_gain_model(2048)([8000] * 3, [], None) != [0, 0, 0]:
        raise RuntimeError("nothing before a mailbox write")
    # a tap measured as a gain: 0.9 x 8000 is 7200; a gain of 1/2 on 1 is exactly half a step, which rounds up and
    # truncates down. (Found the hard way: the first version of this model shifted a Fraction, and then took the
    # gain for a coefficient; both were wrong, and the hand value of the first test was wrong too.)
    if fir_model([(0, Fraction(9, 10))], rounded)([8000], [], None) != [7200] \
            or fir_model([(0, Fraction(1, 2))], rounded)([1], [], None) != [1] or fir_model([(0, Fraction(1, 2))], truncated)([1], [], None) != [0]:
        raise RuntimeError("a tap that is not a whole number is a gain, summed exactly and stored once")
    # found the hard way: the first version summed Fractions and then shifted them, which is not an operation on them
    # the descriptions, evaluated: each from isa.md section 5, on an input worked out by hand
    x, hundred = {"input": True}, {"const": 100}
    # 20000 + 20000 overflows as a signed sum and carries nothing as an unsigned one; 32768 + 32768 carries
    if bitflow.evaluate({"flag_of": "C", "op": "ADD", "args": [x, x]}, 20000, {}) != 0 or bitflow.evaluate({"flag_of": "V", "op": "ADD", "args": [x, x]}, 20000, {}) != 1 \
            or bitflow.evaluate({"flag_of": "C", "op": "ADD", "args": [x, x]}, 32768, {}) != 1:
        raise RuntimeError("the carry and the overflow of x + x")
    if bitflow.evaluate({"flag_of": "C", "op": "SUB", "args": [{"const": 0}, x]}, 100, {}) != 1 or bitflow.evaluate({"bit": 15, "of": {"op": "SUB", "args": [{"const": 0}, x]}}, 8000, {}) != 1:
        raise RuntimeError("the borrow and the sign of 0 - x")
    if bitflow.evaluate({"zero_of": {"op": "SUB", "args": [x, hundred]}}, 100, {}) != 1 or bitflow.evaluate({"not": {"bit": 0, "of": {"param": 3}}}, 0, {3: 5}) != 0:
        raise RuntimeError("whether x is 100, and a bit of a parameter")
    if flags_model([{"flag_of": "V", "op": "ADD", "args": [x, x]}, {"flag_of": "C", "op": "ADD", "args": [x, x]},
                    {"flag_of": "C", "op": "SUB", "args": [{"const": 0}, x]}, {"bit": 15, "of": {"op": "SUB", "args": [{"const": 0}, x]}},
                    {"zero_of": {"op": "SUB", "args": [x, hundred]}}] + [{"const": 0}] * 11)([8000, 32768, -8000, 100, 0, 20000], [], None) \
            != [12, 15, 6, 28, 0, 13]:
        raise RuntimeError("the five flags of the input, bit by bit")
    fire = {"flag_of": "V", "op": "ADD", "args": [x, x]}
    if latched_model(fire, x, {"op": "ADD", "args": [x, x]})([1, 20000, -20000, 16383, 16384, -16385], [], None) != [2, 20000, -20000, 16383, 16384, -16385]:
        raise RuntimeError("doubled until the first sum that does not fit, then x")
    # a write at frame 8 is first read at the tick of frame 16; bit 4 of 16 is set and of 2 is not
    if stepped_select_model(0, 4, {"op": "NEG", "args": [x]}, x)([8000] * 20, [(8, 0, 16)], (16, 0, 0))[15:17] != [8000, -8000] \
            or stepped_select_model(0, 4, {"op": "NEG", "args": [x]}, x)([8000] * 20, [(8, 0, 2)], (16, 0, 0))[16] != 8000:
        raise RuntimeError("the sign follows a bit of the mailbox at each control tick")
    if constant_model(-32768)([0, 1, 2], [], None) != [-32768] * 3:
        raise RuntimeError("a constant output")
    # the selection of saturation from a description: SA := 1 after a branch is not taken, 0 after it is; the branch
    # decides on bit 0 of parameter 0, inverted. So SA is that bit.
    report = {"semantics": {"items": [
        {"id": "sr_write:29", "what": "sr_write", "writes": {"SA": {"const": 1}}, "after": {"branch": "branch:25", "taken": False}},
        {"id": "sr_write:24", "what": "sr_write", "writes": {"SA": {"const": 0}}, "after": {"branch": "branch:25", "taken": True}},
        {"id": "branch:25", "what": "branch", "pc": 25, "flag": "Z", "conditions": [{"condition": {"not": {"bit": 0, "of": {"param": 0}}}, "frames": 9}]}]}}
    select = saturation_from(report)
    if select is None or [select({0: v}) for v in (0, 1, 2, 3, 65535)] != [0, 1, 0, 1, 1]:
        raise RuntimeError("the SA the description selects from the mailbox")
    if saturation_from({"semantics": {"items": report["semantics"]["items"][:1]}}) is not None:
        raise RuntimeError("one write alone does not say what selects saturation")
    print("predict: self-test passed")


if __name__ == "__main__":
    self_test()
