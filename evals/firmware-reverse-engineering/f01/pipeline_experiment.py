"""The execution-model experiment: the predictions of pipeline-criteria.toml against the run.

    python3 -B evals/firmware-reverse-engineering/f01/pipeline_experiment.py [--check-notices]

The default mode runs every model of pipeline.py on the frozen programmes and stimuli and prints each prediction
beside its result. It exits 0 when every prediction holds and 1 otherwise; a miss is a result and is reported, and
nothing in the criteria file is changed. --check-notices alters one prediction at a time in memory and exits 0 only
if the comparison reports each alteration. Needs Python 3.11 for tomllib. Standard library only.
"""
import contextlib
import io
import pathlib
import sys
import tomllib

import machine
import microcode
import pipeline

HERE = pathlib.Path(__file__).resolve().parent
CRITERIA = HERE / "pipeline-criteria.toml"


def pair(out, sample=0):
    return [out["right"][sample], out["left"][sample]]


def same_state(x, y):
    return all(x[k] == y[k] for k in ("left", "right", "ram", "a", "r", "offset"))


def experiments(criteria):
    """Each item: (name, predicted, actual)."""
    items = []
    for key, value in criteria["index_table"].items():
        model, _, slot = key.rpartition("_slot_")
        items.append(("index %s slot %d" % (model, int(slot)), list(value), list(pipeline.indices(int(slot), *pipeline.MODELS[model]))))
    for name in ("E1", "E2", "E3", "E5", "E6"):
        words, inputs = pipeline.FIXTURES[name]
        for model, predicted in criteria[name].items():
            out = pipeline.run(words, inputs, *pipeline.MODELS[model])
            samples = predicted if isinstance(predicted[0], list) else [predicted]
            actual = [pair(out, s) for s in range(len(samples))]
            items.append(("%s %s" % (name, model), samples, actual))
    words, inputs = pipeline.FIXTURES["U"]
    if inputs != criteria["U"]["inputs"]:
        raise RuntimeError("U: the criteria name other inputs than the fixture: %r" % (criteria["U"]["inputs"],))
    for model in pipeline.MODELS:
        out = pipeline.run(words, inputs, *pipeline.MODELS[model])
        items.append(("U %s" % model, criteria["U"]["all_models"], [pair(out, s) for s in range(len(inputs))]))
    return items


def translation(criteria):
    """Each item: (name, [equal in every case], [True, True, True] or where it failed)."""
    pages = {"through": microcode.through(), "delay7": microcode.delay(7), "delay800": microcode.delay(800),
             "comb7": microcode.comb(7), "comb800": microcode.comb(800),
             "three_quarters7": microcode.comb_three_quarters(7), "three_quarters800": microcode.comb_three_quarters(800),
             "negated7": microcode.negated_comb(7), "negated800": microcode.negated_comb(800)}
    stimuli = criteria["stimuli"]
    cases = 0
    forward = reverse = family = True
    for name in criteria["translation"]["programmes"]:
        words = pages[name].words()
        for stimulus in criteria["translation"]["stimuli"]:
            inputs = stimuli[stimulus]
            cases += 1
            a = pipeline.run(words, inputs, *pipeline.MODELS["A"])
            d_of_rho = pipeline.run(pipeline.rho(words), inputs, *pipeline.MODELS["D"])
            d = pipeline.run(words, inputs, *pipeline.MODELS["D"])
            a_of_inv = pipeline.run(pipeline.rho_inv(words), inputs, *pipeline.MODELS["A"])
            m = machine.run(words, inputs, criteria["translation"]["halving"])
            forward &= same_state(a, d_of_rho)
            reverse &= same_state(d, a_of_inv)
            family &= m["left"] == a["left"] and m["right"] == a["right"]
    return [("D of rho(W) equals A of W", ["identical"], ["identical" if forward else "DIFFER"]),
            ("A of rho_inv(W) equals D of W", ["identical"], ["identical" if reverse else "DIFFER"]),
            ("(0, after) equals machine.run", ["identical"], ["identical" if family else "DIFFER"])], cases


def image_test(criteria):
    pages = {"through": microcode.through().words(), "delay7": microcode.delay(7).words(), "comb7": microcode.comb(7).words()}
    encodings = {"encoding_A": lambda w: w, "encoding_D": pipeline.rho}
    stimuli = criteria["stimuli"]
    items = []
    for reader in ("read_A", "read_D"):
        for encoding in ("encoding_A", "encoding_D"):
            for page, words in pages.items():
                predicted = criteria["image_test"][reader][encoding][page]
                words = encodings[encoding](words)
                on_s2 = pipeline.run(words, stimuli["s2"], *pipeline.MODELS[reader[-1]])
                on_s1 = pipeline.run(words, stimuli["s1"], *pipeline.MODELS[reader[-1]])
                silent = "silent" if not any(on_s2["left"] + on_s2["right"]) else "audible"
                memory = "memory" if any(on_s1[c][i] != on_s2[c][i] for c in ("left", "right") for i in range(3, len(stimuli["s2"]))) else "no memory"
                items.append(("%s %s %s state" % (reader, encoding, page), predicted["state"], [silent, memory]))
                items.append(("%s %s %s right" % (reader, encoding, page), predicted["right"], on_s2["right"][:len(predicted["right"])]))
                items.append(("%s %s %s left" % (reader, encoding, page), predicted["left"], on_s2["left"][:len(predicted["left"])]))
    return items


def report(title, items):
    agree = sum(1 for _, p, a in items if p == a)
    print("%s: %d of %d agree" % (title, agree, len(items)))
    for name, predicted, actual in items:
        mark = "  " if predicted == actual else "X "
        print("%s%-44s predicted %-34s result %s" % (mark, name, predicted, actual if predicted != actual else "the same"))
    return agree == len(items)


def main(argv):
    criteria = tomllib.loads(CRITERIA.read_text(encoding="utf-8"))
    if argv[1:] == ["--check-notices"]:
        # one altered prediction per comparison kind, each of which must be reported; the reports are not printed
        base = experiments(criteria)
        altered = [list(base[0])]
        altered[0][1] = [base[0][1][0] + 1] + base[0][1][1:]
        items, _ = translation(criteria)
        altered_t = [list(items[0])]
        altered_t[0][2] = ["DIFFER"]
        img = image_test(criteria)
        altered_i = [list(img[0])]
        altered_i[0][2] = ["audible" if img[0][2][0] == "silent" else "silent", img[0][2][1]]
        probes = [("index", altered), ("vector", [("planted", [1, 2], [1, 3])]), ("translation", altered_t), ("state", altered_i)]
        with contextlib.redirect_stdout(io.StringIO()):
            noticed = [not report(name, probe) for name, probe in probes]
        print("pipeline experiment: %s" % ("every planted alteration noticed: %s" % ", ".join(n for n, _ in probes) if all(noticed)
                                           else "an alteration was NOT noticed: %s" % ", ".join(n for (n, _), x in zip(probes, noticed) if not x)))
        return 0 if all(noticed) else 1
    ok = True
    ok &= report("index table", experiments(criteria)[:len(criteria["index_table"])])
    items = experiments(criteria)
    ok &= report("programmes E1, E2, E3, E5, E6, U", items[len(criteria["index_table"]):])
    items, cases = translation(criteria)
    ok &= report("translation (%d cases)" % cases, items)
    ok &= report("image test", image_test(criteria))
    print("pipeline experiment: %s" % ("every prediction holds" if ok else "at least one prediction does not hold"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
