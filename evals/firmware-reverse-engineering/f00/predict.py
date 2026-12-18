"""Prediction check: is the analyst's description enough to reproduce a programme without its emulator?

The criteria are fixed in qualification.md before this file was written. A model is built from the description
alone: the label, its parameters, the data-ROM values read, the per-frame kernel, and a control period and phase
read from traces of stimuli without a mailbox write. Where the description leaves a choice, the model chooses on
the stimulus named "impulse" and says so; every other stimulus is a prediction. Nothing is adjusted after a
failure: a model that misses is a finding about the description.
Standard library only.
"""
from fractions import Fraction

TOP, LOW = (1 << 31) - 1, -(1 << 31)     # the accumulator's limit when saturation is selected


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
    """taps: [(delay, coefficient)]; the direct path has the coefficient 32768, which makes 2 c x equal x. run takes
    limit_at(frame): while it holds, the taps are taken newest first and the accumulator is limited to +-(1 - 2^-15)
    after each product."""
    depth = max(k for k, _ in taps) + 1

    def one(hist, limited):
        if not limited:
            return store(sum(2 * c * hist[k] for k, c in taps))
        a = 0
        for k, c in taps:
            a = max(LOW, min(TOP, a + 2 * c * hist[k]))
        return store(a)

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
    return out


def check(report, stimuli, runs, facts):
    """The prediction result for one fixture, or None when no model applies or the identification stimulus is missing."""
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
        cutoff = next((i for i, f in enumerate(got_run.get("frames", [])) if ["W", "SR"] in f[1]), len(want))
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
    print("predict: self-test passed")


if __name__ == "__main__":
    self_test()
