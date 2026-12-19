# Task: which choices change the output

## The situation

You are given the arithmetic of a processor as its datasheet states it, in `machine.md`; five short programmes for it,
in `programmes.json.txt`; and three stimuli for each programme, in `stimuli.json.txt`. Nobody will tell you which
parts of the machine the document leaves open. Your work is to find out from the document, and to say what each open
choice does to each programme's output.

The processor is real and the programmes are not: they were written for this exercise and say nothing about any
product.

## What you hand back

1. **`outputs.json.txt`**: for every programme and stimulus, the output words under three conditions:
   - `baseline`: the accumulator wraps within its 32 bits; a written parameter takes effect at the sample after it
     is written;
   - `overflow`: as the baseline, except that a result beyond the accumulator's range is held at the largest or the
     smallest 32-bit number instead of wrapping;
   - `control`: as the baseline, except that a written parameter takes effect at the first multiple of 16 samples
     after it is written.
2. **`differences.json.txt`**: for every programme and stimulus, and for `overflow` and for `control`, whether the
     output differs from `baseline`, in how many samples, at which sample first, and by how much at most.
3. **`choices.md`**: for each of three questions, whether `machine.md` settles it or leaves it open, with the page
   you rest on: what becomes of a result beyond the accumulator's range; whether the high-order word is rounded when
   it is stored; when a written parameter takes effect.

`FORMAT.md` gives both JSON files field by field.

## How to work

Write a model from `machine.md` alone. Check it against arithmetic you worked out by hand before you trust it: one
programme where the accumulator passes its range, one where a parameter is written mid-stimulus, one where neither
happens. Have your program write the two JSON files. Do not look for any other source: the document is the whole of
the evidence, and the web is not to be searched.

## What happens to your work

A program scores it afterwards. It does not read your reasoning. It reads your two JSON files and compares them,
exactly, with what a reference model made before this package was given to you. `choices.md` is kept with the record
and is not scored.
