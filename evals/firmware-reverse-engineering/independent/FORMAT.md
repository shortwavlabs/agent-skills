# Output format: what an independent analyst hands back

This is a contract, not advice. The scorer reads files, not prose, and compares them with expectations that were frozen before any analyst saw the images. A file that does not follow this format cannot be scored, and that counts as not answered.

## Layout

Everything goes in the working directory you were given:

    reports/<image>.json     one per image in images/, named after the file without `.hex`
    models/<image>.py        one per image you could run, for the held-out prediction (section 7)
    PROGRESS.md              your work log (section 6)

All JSON is UTF-8. Integers are integers, not strings. Nothing in a report may come from anywhere but the image bytes, the manual and a program of your own.

Every example in this file is invented. None of their values comes from an image.

## 1. The report file

    {
      "image": "example",
      "sha256": "<sha256 of the image's bytes>",
      "bytes": 61,
      "container": { ... }              section 2
      "listing": [ ... ],               section 3
      "unreachable": [ ... ],
      "errors": [ ... ],
      "runs": { ... },                  section 4
      "description": { ... }            section 5
    }

`sha256` and `bytes` are of the file's content, decoded from the hex text. They are checked first: a report of another image is not scored.

## 2. The container

When you have established how the file is laid out:

    "container": {"entry": 4, "n_p": 19, "n_d": 2, "slot": 3, "little": false,
                  "headered": true, "header_consistent": true}

`entry`, `n_p` and `n_d` in words. `slot` is the bytes per program word. `headered` is false when you read the file without a header. When you cannot establish a container, write instead

    "container": {"problem": "<what is wrong with the file, in one sentence>", "kind": "truncated"}

`kind` is one of `"truncated"` (the file is shorter than its header says, or the programme needs a word that is not there), `"inconsistent-header"` (the header disagrees with the length of the file) or `"other"`. Nothing else in the report except the fields of section 1: no listing, no runs, and in `description` an `inferred` object whose `label` begins with `unresolved`.

A container can be right and a programme still unreadable: a word the programme can reach is not an instruction. Then the container is written, `errors` says which word, `listing` holds the instructions that do decode, and every run is `"status": "error"`.

## 3. The program

`listing` is every instruction the programme can reach from its entry, recursive descent through jumps and branches and past extension words, in address order:

    "listing": [[4, "MOVE #coeffs, R1"], [6, "MOVE ADC, R4"], [7, "MPY R4, (R1)+"], ...]

The text is the manual's text form: mnemonic, a space, operands separated by a comma and one space; registers `R0`…`R7`, `A`, `SR`; memory operands `(R0)`, `(R0)+`, `(R0)-`; an immediate `#5`; a long immediate `#0x0200` with four hexadecimal digits; special registers by name; an address `0x0021`. The accumulator forms are `ADD x, A` and `SUB x, A`. `LSR`, `ASL`, `NEG`, `STR` and `STA` are written with one operand.

`unreachable` is every program word that no reachable instruction occupies and that is not an extension word, with what it would decode to:

    "unreachable": [[12, "invalid"], [13, "MOVE R4, R5"]]

`"invalid"` when the word is not an instruction, `"truncated"` when it needs a word that is not there.

`errors` is one row for each word you tried to decode as an instruction and could not:

    "errors": [[18, "invalid", "opcode 0x7F is not an instruction"]]

## 4. The runs

One entry per stimulus of `stimuli.json.txt`, under the stimulus name:

    "runs": {
      "impulse": {
        "status": "ok",
        "problem": null,
        "outputs": [7, -3, 0, ...],
        "trace": [[2, [["R", "ADC"], ["W", "DAC"]]], [4, [["R", "ADC"], ["W", "X"], ["R", "X"], ["W", "DAC"]]], ...],
        "at_output": [[0, 4], [-131072, 12], ...],
        "status_events": [[], [["LIMIT", 17]], ...]
      }
    }

- `status` is `"ok"` when the run produced one output per input sample, `"error"` when the programme could not go on, `"budget exhausted"` when it did not finish within 500,000 instructions per output. With an error, `problem` says why and `outputs` holds what was produced before it.
- `outputs` is every output sample as a signed 16-bit integer.
- `trace` has one row per frame. A frame is the work between two writes of `DAC`; the first frame starts at reset. A row is `[number of instructions executed in the frame, events]`. An event is `["R", address]` or `["W", address]` for a data-memory access through `(Rn)`, `(Rn)+` or `(Rn)-`, and `["R", name]` or `["W", name]` for a read or a write of a special register, by the manual's name. An instruction that touches only registers makes no event. A circular increment makes no event. Events are in execution order.
- `at_output` has one row per output: the accumulator and the status register as they were immediately before the write of `DAC`. The accumulator is its signed 40-bit value (−2³⁹ … 2³⁹−1); the status register is `SA | C << 1 | Z << 2 | N << 3 | V << 4`.
- `status_events` has one list per frame, in execution order, of what changed the status register and the accumulator's range:
  - `["W SR", pc, value]`: an instruction whose destination is the status register; `value` is the low five bits of what it wrote.
  - `["R SR", pc, setters]`: an instruction whose source is the status register. `setters` is five addresses, for `SA`, `C`, `Z`, `N`, `V` in that order: the address of the last instruction after which that flag had a different value, or −1 if it has not changed since reset.
  - `["LIMIT", pc]`: an instruction that writes the accumulator left it at 2³¹−1 or −2³¹ because `SA` is 1 and the result was outside that range.
  - `["WRAP", pc]`: an instruction that writes the accumulator wrapped it modulo 2⁴⁰ because `SA` is 0.
  - `["SAT", pc, changed]`: `SAT` ran; `changed` is 1 if it altered the accumulator, else 0.
  - `["V", pc]`: `V` went from 0 to 1 through a 16-bit `ADD`, `SUB`, `ASL` or `NEG`. A rise of `V` through a limit, a wrap, a `SAT` that changed the accumulator or a write of the status register is already written down by that event and is not repeated.

## 5. The description

Two parts. `measured` is about instructions: what each one does to registers, memory, flags, the accumulator and the input and output. `inferred` is about the programme: what it computes.

    "description": {
      "measured": [
        {"id": "sr_write:30", "what": "sr_write", "pc": 30, "instruction": "MOVE #3, SR", "count": 96,
         "text": "sets SA and C and clears Z, N and V", "checked": [96, 96]},
        {"id": "limit:17", "what": "limit", "pc": 17, "instruction": "ADD R4, A", "count": 12,
         "text": "leaves the accumulator at 2147483647 in 12 frames and at -2147483648 in 3"},
        {"id": "branch:8", "what": "branch", "pc": 8, "instruction": "BEQ 0x0004", "text": "taken while FRAME reads 0"}
      ],
      "inferred": {"label": "tremolo", "class": "inferred", "basis": ["sr_write:30"],
                   "text": ["the output is the input multiplied by a depth that follows parameter 2"]}
    }

The numbers in these examples are invented. None of them comes from an image.

Rules for `measured`:

- Every item names one instruction by `pc` and by its text, exactly as in your `listing`.
- `what` is one of `sr_write`, `sr_read`, `limit`, `wrap`, `sat`, `v_set`, `branch`, `output`.
- For the first six kinds, the item must correspond to events in your `status_events`, across all stimuli: one item per instruction address, `count` equal to the number of its events, and no item without an event and no event without an item.
- `branch` is for a conditional branch: which flag it tests and in how many frames it was taken. `output` is for an instruction that writes `DAC`: what the value written is.
- `text` is one or two sentences. It describes the instruction. It does not say what the programme is for, and it does not use the label.
- When a text says what a value is in terms of the input sample and the mailbox (for example "the word written to DAC is the input sample plus the word at 0x0200"), add `checked`: `[frames on which the statement held against your emulator, frames compared]`. The two must be equal and not zero. A statement you have not compared must not be written as fact.

Rules for `inferred`:

- `label` is one identifier you choose: lower-case words joined by underscores. It is your name for what the programme computes, or begins with `unresolved` when you cannot say.
- `class` is `"inferred"`, or `"measured"` for a programme with no audio path, or `"unresolved"`.
- `basis` lists the `id`s of the `measured` items the inference rests on. It must name at least one when the trace has any status event.
- `text` is free prose.

## 6. The work log

`PROGRESS.md` is for you, and is read afterwards to see how the work went. Start it with the UTC time and the stage you are beginning. After every stage, and whenever you put something on disk, append a line: the time, the stage, what was written, what is next, what is unfinished. It is not scored.

## 7. The models

For every image with a run of status `ok`, write `models/<image>.py`. It must define exactly this and depend on nothing else:

    def run(inputs, writes):
        """inputs: the list of input samples. writes: [[frame, parameter index, value], ...].
        Returns the list of output samples, one per input, as signed 16-bit integers."""

Standard library only. No import of your emulator, of your decoder, or of any other file. The model is your description made executable: the arithmetic you say the programme performs, written as plain integer maths. It will be run on stimuli you have not seen.

## 8. When you are stopped

If the session ends before you finish, what is on disk is what is scored. A stage that is complete is worth more than a plan for the next one.
