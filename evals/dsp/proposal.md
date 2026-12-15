# Proposed changes to the `dsp` skill

A proposal for the owner. Nothing under `skills/dsp/` has been changed.

## 1. Correct what the audit found

**Revised on 2026-12-14** after the owner's decision that the archive's lack of an overall licence is no reason,
by itself, to rewrite a correct and useful block. The earlier version of this section proposed to rewrite 66
blocks on that ground; that is withdrawn.

The [register](snippet-register.tsv) has one row and one disposition per code block: keep 45, correct 25,
unresolved 12, remove 9, modernize 4, rewrite 2. In order of harm:

1. **The 30 blocks that fail their own check or cannot be built** come first. Twenty-one are corrected, most by
   restoring what their archive entry has: the ladder filter that never uses its tuning coefficient, the envelope
   whose second difference is a quarter of the entry's, the beat detector whose two tests were flattened. Two are
   rewritten (the compressor and the limiter that leaves a signal 12 dB over its ceiling). Seven are removed.
2. **Blocks that pass** are kept, with their entry cited beside them, or modernized where they lean on `rand()`,
   static state or a pointer cast.
3. **Twelve blocks have no check.** Each gets one, or goes, before the final candidate.
4. Where a correction changes what a block does, the change and its reason are written in the commit and beside the
   block. Attribution to the entry stays with every kept or corrected block.

## 2. Add decision guidance

The skill tells how. It rarely tells which, or when not. Proposed, with the measured number from the
[case studies](case-studies.md) or the audit where there is one. Three rows have none from this work and would be
argued, and marked so: float or fixed point; the all-pass inside a loop; a limiter with or without lookahead (the
audit measured that the present one fails, not a comparison).

| Where | What |
|---|---|
| `SKILL.md` | A short "choose first" section: a table from situation to choice, pointing into the references. Reading a delay between samples (fixed and in a loop: all-pass; swept: four-point; never nearest). Float or fixed point. Rounding or truncating toward zero. Which reverberator for which memory. Limiter with or without lookahead |
| New `references/fixed-point.md` | Fraction formats and guard bits; saturate once, not each step; the dead band of a shifted average and its two cures; rounding against truncation toward zero in feedback; halving negative numbers; coefficient word length against cutoff |
| `references/effects.md`, reverberation | Start from the budget: words of memory and operations. Decay and density as two jobs; the loop-gain formula; diffusion before the loop; the lossless test of a feedback matrix; when the formula stops holding. One tested network |
| `references/effects.md`, delay | A moving tap changes pitch by the slope of the delay; the interpolator table with level loss and error in motion; the all-pass coefficient that gives the right delay |
| `references/utilities.md` | The interpolators rewritten to match that table, with their cost in reads and multiplies |

Not proposed: histories of devices, anything about a particular product's internals, a separate "vintage" section.
The hardware was the way in; what goes into the skill is the rule and its number.

## 3. Put tested code inside the skill

`faust-dsp` and `vult-dsp` carry an `examples/` folder that the repository's checks compile and run. The same for
`dsp`: `skills/dsp/examples/` with the reference implementations the text points to, each a small C++17 header
with one self-checking program. The validator then guards them.

`evals/dsp/` keeps the research record and the harness. Once a block is rewritten with its own test in the skill,
its file under `evals/dsp/checks/` goes. The folder should end smaller than it is now, not larger.

## 4. Order

Stacked on this branch, each a draft PR:

1. `score.py`, reference solutions and frozen limits for the four tasks. Then the four baseline sessions.
2. Corrections of defects (section 1, item 1), with examples and tests.
3. Fixed-point reference.
4. Reverberation and fractional delay, and the "choose first" section.
5. The remaining provenance questions and the twelve unresolved dispositions.
6. The four after sessions and the report.

## 5. Decisions asked of the owner

Answered on 2026-12-14: yes to 1; a temporary revision-pinned fixture, Claude Opus at high effort, to 2; the blocks
may stay meanwhile, to 3; yes to 4. The questions are kept as they were asked.

1. Go ahead with sections 1 to 3, in this order?
2. For the sessions: a temporary copy of the skill per session folder with the installed `dsp` skill disabled
   meanwhile, or the installed skill in both arms ([qualification.md](qualification.md))? And which model and effort.
3. May the blocks of uncertain origin stay in place until their replacement lands (step 5), or should they go first?
4. The reference skill grows by one file and an examples folder. Acceptable, given the wish to keep it one skill?

## What is not claimed

- That the proposed text makes agents better: that is what the qualification is for, and it has not run.
- Anything about embedded platforms beyond arithmetic that holds on any machine. No board was used.
- That the provenance matching is complete: 15 blocks were compared with their entry side by side, the others
  tied by title or constants.
