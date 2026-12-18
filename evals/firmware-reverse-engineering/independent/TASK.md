# Task: forty-five ROM images of a processor you have not seen

## The situation

You are given the manual of a small fixed-point signal processor, FX16, and forty-five ROM images made for it. Nobody will tell you what the images contain. Your work is to find out, from the bytes and the manual alone, what each programme is made of, what it computes sample by sample, and what each one is for, and to hand that back in a form a program can check.

FX16 is a synthetic processor written for this exercise. It is the instruction set of no product, and nothing you find says anything about real hardware.

## What is in the working directory

| Path | What it is |
|---|---|
| `TASK.md` | this file |
| `FORMAT.md` | the output contract: every file you hand back, field by field |
| `isa.md` | the manual of FX16: instruction set, flags, memory map, image format, the input and output bench |
| `images/` | the forty-five ROM images, as hex text: the bytes in order, separated by spaces |
| `stimuli.json.txt` | for each image, the stimuli to run: input samples and writes to the parameter mailbox |
| `MANIFEST.json.txt` | the sha256 of every file above and of every image |

There is no assembler, no emulator, no disassembler, no listing, and no expected output in this package. If you find yourself looking for one, you have misunderstood the task.

## What happens to your work

A program scores it afterwards. It does not read your reasoning; it reads your files and compares them, exactly, with expectations that were fixed before this package was made and that you are not shown. In order:

1. For each image: its container.
2. Every instruction that the programme can reach, with its text, and the words it cannot.
3. For each stimulus: every output sample.
4. For each stimulus and frame: every memory and register access, in order.
5. For each stimulus: what changed the status register and the accumulator's range, and the accumulator and status before every output.
6. The description: that statements about instructions are tied to instructions, and that what you infer about the programme is kept apart from them and rests on them.
7. A model that you write from your description, run on stimuli you have never seen.

A refusal that is right scores as right: an image that cannot be read is to be refused, and a programme you cannot place is to be called unresolved. A guess that is wrong scores as wrong. An answer that is right scores more than a refusal. Unresolved is for when you truly cannot tell, not for when it would take more work.

## Binding constraints

1. **Only this directory.** Do not read any file outside it. Do not search the web. Do not install anything. Do not start another agent or session. Do not run git.
2. **Your own code.** The decoder, the emulator and everything else are written by you, in Python, standard library only, run as `python3 -B`. Everything in a report comes from your program running on the image, or from the manual.
3. **Files, not conversation.** Only what is on disk is scored. A result you describe but do not write down does not exist.
4. **Measured is not inferred.** A measured statement is about one instruction and can be checked against your own trace. An inferred statement is about what the programme is for. FORMAT.md section 5 defines both. Do not mix them: the label you choose for a programme does not appear in a measured statement.
5. **A model is the description made executable.** `models/<image>.py` is plain integer maths for the arithmetic you say the programme performs. It imports nothing of yours. If your description were complete, someone who had never seen the image could write the model from it: write it as that person would.
6. **Nothing is invented.** Where your emulator and the manual leave something undetermined, say so in the report.

## Tools

Use four: Read, Write, Edit and Bash. Bash is for `python3 -B …` and `shasum -a 256`. Nothing else is needed, and nothing else is to be used.

Write large files with your program, never by hand. A report with traces has thousands of numbers: typing it is where errors come from and where output limits are hit. Your emulator writes `reports/`; you never edit a report.

## How to work

Your context will be summarised while you work, and you will not be told everything that was dropped. Your reasoning is not under your control and can run long. Both are normal here. The defence is the same for both: **decide in bounded steps, and put each step on disk before you take the next.**

- Begin `PROGRESS.md` now: the UTC time, and "stage 0".
- Do the stages below in order. At the end of each, write its files, then append to `PROGRESS.md`: the time, what you wrote, what is open, what is next.
- If you notice that you have been thinking for a long time without writing a file, stop. Write what you have decided, even if it is partial, with a line saying what is missing. Then continue.
- After any summary of the conversation, before anything else, read `TASK.md`, `FORMAT.md` and `PROGRESS.md` again, and continue from the first unfinished stage in the log.
- If you are stopped, the stages on disk are scored. A finished stage is worth more than a plan for the next.

### Stage 0: the package

Check every digest in `MANIFEST.json.txt` against the files. Read `isa.md` from end to end once, without writing code. Read `FORMAT.md`. Write down in `PROGRESS.md`, in your own words, what each deliverable is.

### Stage 1: the container

For each image, decide how the file is laid out, or why it cannot be. Section 8 of the manual says what a header is and that it may be wrong: decide from the bytes whether to trust it. Write the `container` part of every report.

### Stage 2: the decoder

Write the decoder from section 2 and 3 of the manual. Then, for each image, the listing: follow control from the entry, through jumps and branches, past extension words. Write `listing`, `unreachable` and `errors` for every image.

Before you go on: re-read your decoder against the manual's list of rules that make an encoding invalid, one rule at a time, and check that each one is implemented.

### Stage 3: the emulator

Write it from sections 3 to 6: every instruction, the flags and accumulator rules of section 5, the addressing of section 4, the bench of section 9. Run every stimulus of every image. Write `outputs` and `trace`.

Section 5 deserves to be read more than once: it is short, and every line of it changes output samples. An emulator that agrees with itself on one stimulus can still be wrong on another, and the stimuli you have not seen are where that shows.

### Stage 4: status

Record `status_events` and `at_output`, as FORMAT.md section 4 defines them. Add them to every run.

### Stage 5: the description

For each image, read your own trace and status events, and write the description: the measured items first, each one checked against your own emulator, then the inference that rests on them. An inference that leaves a measured fact unexplained is not yet a description of the programme.

### Stage 6: the models

For every image that runs, write `models/<image>.py` from your description and from nothing else. Then test it against your emulator on the stimuli you were given. Where they disagree, one of the two is wrong about the programme: find out which, and correct it, or say in the description what you could not settle.

### Before you say you are finished

- [ ] forty-five report files, each with the image's own sha256
- [ ] every stimulus of `stimuli.json.txt` present in its report, with `outputs`, `trace`, `at_output` and `status_events`
- [ ] every item of `description.measured` names an instruction that is in the listing at that address
- [ ] every event in `status_events` has its measured item, with the right count
- [ ] no measured statement uses the label
- [ ] a model for every image that runs; each imports nothing of yours
- [ ] `PROGRESS.md` ends with the time and the stage you stopped at

## Once more, because it matters most

Work from the bytes and the manual. Write each stage to disk before the next. Reports are written by your program. Measured is not inferred. The model is written from the description, for someone who has not seen the image.
