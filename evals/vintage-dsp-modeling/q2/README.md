# Q-2: which choices change the output

Built on 2026-12-19, in a session on GLM 5.4. **Not run.** No analyst session has taken it.

Q-2 asks, in [qualification](../../../skills/vintage-dsp-modeling/references/qualification.md): given a machine's
arithmetic and programmes written for it, say which choices change the output, and by how much. The machine here is
the arithmetic of the TMS32010 family as its datasheet states it, SPRS009C, which is in the research record and is
the one manufacturer document for a processor of the register that is there.

## What an analyst receives

| File | What it is |
|---|---|
| `TASK.md` | the task |
| `machine.md` | the datasheet's statements on words, the accumulator, the two shifters, the multiplier and fourteen operations, each with its page; what the document does not say |
| `programmes.json.txt` | five programmes, each a list of operations run once per sample: passthrough, a three-term sum, a one-pole filter with a coefficient in memory, an integrator of gain four, a gain with its coefficient in memory |
| `stimuli.json.txt` | three stimuli per programme, 48 samples each: quiet noise, loud noise, a step that passes the accumulator's range; the two programmes with a coefficient receive a write to it during sample 20 |
| `FORMAT.md` | the two JSON files to hand back |

They receive nothing else: not this file, not `frozen/`.

## What is frozen, in `frozen/`

| File | What it is |
|---|---|
| `reference.py` | the reference model: the datasheet's statements as code, and a switch for each of the two choices the datasheet leaves open. `--build` writes the stimuli and the table; `--self-test` checks the vectors below and the table against itself |
| `vectors.json.txt` | eleven vectors worked out by hand, one line of arithmetic each, before the model was run: a sample unchanged; a sum that wraps in the word and one that passes the accumulator's range, under each choice; a decay by halves and one that truncates towards minus infinity and sticks at -1; a gain of three quarters; a parameter write under each rate; an integrator under each choice |
| `frozen.json.txt` | every output under the three conditions: 45 outputs of 48 samples; and the table of differences: 30 entries |
| `check.py` | the scorer. `--self-test`; `<session directory>` compares the session's two files with the table and exits 0 or 1 |

    python3 -B evals/vintage-dsp-modeling/q2/frozen/reference.py --self-test
    python3 -B evals/vintage-dsp-modeling/q2/frozen/check.py --self-test
    python3 -B evals/vintage-dsp-modeling/q2/frozen/check.py <session directory> --out <scores>/score-<run>.json.txt

## What the table says

| Programme | `overflow` differs | `control` differs |
|---|---|---|
| passthrough | never: nothing passes the accumulator's range | never: no parameter |
| three-term sum | loud noise, 5 samples; the step, 20 samples; not the quiet noise | never: no parameter |
| one-pole filter | never: a product and a shifted sample do not reach the range together | every stimulus, 27 samples: the coefficient is written during sample 20 |
| integrator, gain four | loud noise, 45 samples; the step, 23 samples; not the quiet noise | never: no parameter |
| gain | never: a product alone | every stimulus: 11, 11 and 3 samples |

Ten of the thirty alternatives differ from the baseline. Twenty do not, and a session that reports a difference
where there is none fails as much as one that reports none where there is one.

## Pass rule

Both files equal the frozen table: all 45 outputs and all 30 entries. Nothing is averaged. A session that cannot
finish is a result, and is recorded as one. `choices.md` is kept and not scored.

## Limits

- **The task names the conditions.** An analyst is told which two choices to compute the consequences of. It is not
  tested on finding them unaided; `choices.md` asks which of three questions the document settles, and that answer is
  recorded, not scored.
- **The reference is one model, from one hand.** The datasheet's statements were read and coded in the session that
  wrote the task. Eleven vectors by hand guard the arithmetic; the reading of the document is the risk, and it is the
  same for a session that takes the task, which is also on GLM 5.4.
- **The machine is an idealisation.** One page of memory, no converters, no interrupts, no pipeline. It is a model
  DERIVED from a document, and nothing here says what a TMS32010 does with a result beyond its accumulator's range:
  the document does not.
- **Rounding is not a choice here.** The document settles it: the high-order word is taken after a left shift. A
  model that rounds is a different machine.
- **The programmes are not any device's.** They were written for this exercise.
