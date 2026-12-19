# Q-2: the experiments of the closing phase

Run on 2026-12-19 at 14:38:04Z by `experiments.py`, which was committed at `15a9f6c` with every prediction in
[PREDICTIONS.json.txt](PREDICTIONS.json.txt), worked out by hand before the first run. **No analyst session has taken
the task.** The run's record is [results.json.txt](results.json.txt), as the program wrote it. The four files in
`frozen/` were not written: their digests are the same before and after the run.

Twenty-four experiments. **Twenty-one predictions hold, three fail, none was left unpredicted.** The three failures
are below with their causes; none touches the frozen table or the pass rule.

## What was run

The reference model was written from the datasheet, which names an overflow mode and says nothing about what it does,
and is silent on rounding and on when a written parameter takes effect. The First-Generation TMS320 User's Guide,
SPRU013, states the overflow mode (pages 3-8, 3-20, 3-25) and shows rounding to be something a programme does (pages
5-35 to 5-48: `ADD ONE,14`, then `SACH ANS,1`). `experiments.py` holds a second interpreter written from `machine.md`
and those pages, sharing no code with the reference, and runs:

| Group | What it asks |
|---|---|
| T | the prepared experiments: the reference's self-test, its build compared byte for byte with the committed files, the scorer's self-test, and the second interpreter on the eleven hand vectors |
| O | overflow: OVM reset against the frozen baseline, OVM set against the frozen overflow, and the frozen overflow outputs of the step stimulus worked out by hand from the guide's rule |
| R | rounding: one added at shift 14 before every store of the high word shifted by one, against the baseline |
| C | a parameter's update: in the sample it is written; one, two and three samples after; at the next multiple of 2, 4, 8, 16, 32, 64 and 128 samples; each against the baseline |
| S | the scorer on five sessions: a copy of the frozen table, and four that hold one wrong reading |

## Verdicts

| Experiment | Prediction | Got | Verdict |
|---|---|---|---|
| T-1 | the reference's self-test exits 0 | exit 0: 11 vectors, the frozen table is what the model makes | holds |
| T-2 | the reference's build gives both files byte for byte | `frozen.json.txt` and `stimuli.json.txt` byte for byte | holds |
| T-3 | the scorer's self-test exits 0 | exit 0 | holds |
| T-4 | the second interpreter gives the 11 hand vectors | 11 of 11 | holds |
| O-1 | OVM reset: 15 outputs equal the frozen baseline | 15 of 15 | holds |
| O-2 | OVM set: 15 outputs equal the frozen overflow | 15 of 15 | holds |
| O-3 | the frozen overflow outputs of the step: the integrator -1 to -12, then 0; the three-term sum 28000, -9536, ten times -1, 28000, -28000, ten times 0, 9536, -28000, then 0 | the same, sample for sample | holds |
| R-1 | rounding changes nothing in passthru, the three-term sum and the integrator; in the one-pole filter and the gain it differs, first at sample 1, 1 and 3 for the filter and at 0 for the gain, by at most 1 in the gain, never in the gain's step | as predicted, except the filter's loud noise, which first differs at sample 2. Counts: gain 23 and 26; filter 43, 43 and 34; largest 4, 3 and 4 in the filter | **fails** on one value |
| C-0 | for the ten rates, the nine outputs without a parameter equal the baseline | 90 of 90 | holds |
| C-immediate | as in the table below | as predicted | holds |
| C-latency2, C-latency3, C-block2, C-block4, C-block8 | as in the table below | as predicted | holds |
| C-block16 | the task's control condition: 15 outputs and 15 entries equal the frozen control | 15 and 15 | holds |
| C-block32 | the same | 15 and 15 | holds |
| C-block64, C-block128 | as in the table below | as predicted | holds |
| S-0 | a copy of the frozen table: 45 outputs, 30 entries, exit 0 | 45, 30, exit 0 | holds |
| S-1 | a session that lets the accumulator wrap under the overflow condition: 41 outputs, 26 entries, exit 1 | 41, 26, exit 1 | holds |
| S-2 | a session that applies the write in the sample it is made: 39 outputs, 24 entries, exit 1 | 39, 24, exit 1 | holds |
| S-3 | a session that rounds everywhere: 30 outputs, exit 1 | **29 outputs**, 25 entries, exit 1 | **fails** |
| S-4 | a session that holds a positive overflow at 2^31: 41 outputs, exit 1 | **43 outputs**, 28 entries, exit 1 | **fails** |

The entries of S-3 and S-4 were not predicted.

## The three failed predictions

1. **R-1, the one-pole filter on the loud noise: first differing sample 1 predicted, 2 got.** A slip of the hand. The
   prediction read the first sample as 2 modulo 4, which is the *gain* programme's loud stimulus; the filter's own
   first sample is 1 modulo 4, where a half does not reach the next integer. Every other value of R-1 is as predicted.
2. **S-3: 30 outputs predicted equal, 29 got.** The reasoning assumed that rounding changes only the two programmes
   that leave a fraction, under every condition. It changes one more: the integrator on the step, with OVM set. After
   the accumulator is held at `7FFFFFFF`, the previous sample's word is added back as a negative number, and that
   leaves room below the top: the half added before the store is no longer lost in saturation. The stored word stays
   at -1 from sample 1 to 11, where the frozen output steps down from -2 to -12.
3. **S-4: 41 outputs predicted equal, 43 got.** The reasoning assumed positive overflows in the loud noise stimuli.
   There are none. Every saturation in the loud stimuli of the three-term sum and of the integrator is negative, and
   the two readings hold a negative overflow at the same `80000000`. Only the step stimulus separates a clamp at
   `7FFFFFFF` from one at 2^31, and it does: two outputs differ and the scorer fails the session.

## A parameter's update, each rate apart

First differing sample, number of differing samples, and the largest difference, against the baseline, in which the
write takes effect at the sample after it is made. The write is made during sample 20.

| Rate | Effective at | gain, quiet | gain, loud | gain, step | filter, quiet | filter, loud | filter, step |
|---|---|---|---|---|---|---|---|
| in the sample it is written | 20 | 20, 1, 502 | 20, 1, 12145 | 20, 1, 18635 | 20, 28, 1388 | 20, 28, 57394 | 20, 28, 56772 |
| one sample after, the baseline | 21 | | | | | | |
| two samples after | 22 | 21, 1, 1645 | 21, 1, 833 | 21, 1, 18635 | 21, 27, 1740 | 21, 27, 63786 | 21, 27, 48712 |
| at the next multiple of 2 | 22 | the same | the same | the same | the same | the same | the same |
| three samples after | 23 | 21, 2, 1803 | 21, 2, 9701 | 21, 2, 18635 | 21, 27, 4313 | 21, 27, 49129 | 21, 27, 60716 |
| at the next multiple of 4 or of 8 | 24 | 21, 3, 1803 | 21, 3, 9701 | 21, 3, 18635 | 21, 27, 5861 | 21, 27, 49907 | 21, 27, 60716 |
| at the next multiple of 16 or of 32: the task's control condition | 32 | 21, 11, 2619 | 21, 11, 18042 | 21, 3, 18635 | 21, 27, 5861 | 21, 27, 58759 | 21, 27, 60716 |
| at the next multiple of 64 or of 128: never within 48 samples | | 21, 27, 2619 | 21, 27, 19818 | 21, 3, 18635 | 21, 27, 5861 | 21, 27, 60228 | 21, 27, 60716 |

Three things follow, and each was measured:

- **A programme without state measures the rate; a programme with state does not.** The gain shows exactly the
  samples on which the old coefficient was still in use: one for a latency or a block of 2, two for three samples,
  three for 4 or 8, eleven for 16 or 32, twenty-seven when the write never lands. The one-pole filter gives 27
  differing samples from sample 21 for every rate but the immediate one, which gives 28 from sample 20: its state
  carries the difference past the change of coefficient, and the count says only "later than the baseline".
- **The largest difference in the filter is a wrap of the word.** Where the two runs straddle a word boundary the
  difference jumps by up to 63786, although the two states are close.
- **The three programmes without a parameter are the same under every rate**: 90 of 90 outputs equal the baseline.

No document in the record says which rate a TMS32010 system has. It is a property of the system around the
processor, not of the processor: for the Eventide H3000 it is the timing of the mailboxes between the Brain and a
processing element, which is deferred with Q-3. Every rate above is a reading of "takes effect", and none is
established for any device.

## Overflow: two settings of one documented bit

The two conditions of the task are what the User's Guide calls the overflow mode. With OVM reset a result beyond the
accumulator's range stays in it, wrapped; with OVM set the accumulator is held at `7FFFFFFF` or `80000000`. The
second interpreter, written from those pages, gives the frozen baseline under the first setting and the frozen
overflow under the second, fifteen outputs each, and the eleven hand vectors. O-3 holds: the frozen overflow outputs
of the step are what the guide's rule gives by hand.

Two consequences of the store, which the guide states and the measurements show:

- **A positive overflow, stored shifted by one, comes out as -1.** `7FFFFFFF` shifted left is `FFFFFFFE`, whose high
  word is `FFFF`.
- **A negative overflow, stored shifted by one, comes out as 0**, or as the previous sample's word where the
  previous sample is added back after the saturation: `80000000` shifted left loses its one.

A model that saturates and then stores shifted by one therefore does not clip: it wraps in the store, in the
direction opposite to the overflow. A session that holds the positive overflow at 2^31 instead of `7FFFFFFF` fails
the scorer (S-4).

What is not established: which setting a programme runs under. None of these five programmes sets it, and the H3000's
own programmes were not read.

## Rounding: a programme's choice

The guide rounds by adding one at shift 14 and storing shifted by one. With that added to each programme:

| Programme | Quiet | Loud | Step |
|---|---|---|---|
| passthrough, three-term sum, integrator | no difference | no difference | no difference |
| one-pole filter | 43 samples differ, first at 1, by at most 4 | 43, first at 2, by at most 3 | 34, first at 3, by at most 4 |
| gain | 23 samples differ, first at 0, by 1 | 26, first at 0, by 1 | no difference |

The three whole-number programmes put an integer in the high word: a shift of 15 into the accumulator and a shift of
one out return it, and a half added below cannot reach it. The filter and the gain leave a fraction, and there the
rule matters: by one sample value in the gain, and accumulating to four in the filter. With OVM set it matters in
the integrator too, where a half added after a saturation keeps the stored word at -1 (S-3). The datasheet says
nothing about rounding because there is nothing to say: the machine takes the high word as it stands, and a programme
that wants it rounded adds the half itself.

## What the scorer separates

| Session | Outputs equal | Entries equal | Exit |
|---|---|---|---|
| a copy of the frozen table | 45 of 45 | 30 of 30 | 0 |
| the accumulator wraps under the overflow condition | 41 | 26 | 1 |
| the write applied in the sample it is made | 39 | 24 | 1 |
| rounding everywhere | 29 | 25 | 1 |
| a positive overflow held at 2^31 | 43 | 28 | 1 |

Each wrong reading fails, and each is named in the score file by its first differing sample. A session that reports
no difference where there is one, or a difference where there is none, fails on the entries as well as the outputs.

## Blind spots the run found

- **The loud noise never saturates upwards.** Its five and its forty-five saturations are all negative. The positive
  direction of the overflow mode is exercised by the step stimulus alone. A stimulus that overflows upwards with
  noise would close this; the frozen stimuli stay as they are.
- **The filter cannot time a control rate.** For a period, a programme without state is needed.
- **The two readings of the guide's sentence on which value is taken on overflow**, by the sign of the result or by
  the sign of the operands, cannot be told apart by these programmes: in an addition a positive overflow needs two
  non-negative operands, so the two agree. A subtraction that overflows upwards would separate them if the readings
  differ; none is in the programmes.

## Standing

- **Documented**, in the User's Guide, and read: the overflow mode and its two values, the output shifter, the
  store's shifts, rounding as a programme's doing.
- **Measured**, on the model: every number above.
- **Not established for any device**: the mode a programme runs under; the rate of a written parameter, in any
  machine; what the H3000's processing elements do with either.
- **Same hand.** The reference, the second interpreter, the predictions and this record come from one session on GLM
  5.4. Three of twenty-four hand predictions failed, each for a cause found afterwards; the reference and the
  interpreter were written by the author who wrote the predictions they were checked against.
- **An idealisation.** One page of memory, no converters, no interrupts, no clock but the sample.
