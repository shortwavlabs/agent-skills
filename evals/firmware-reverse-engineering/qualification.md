# Qualification

## Scope

The studies here qualify a *method*: given a manual and a ROM file, can an analyst recover what a programme computes and say what remains unknown? F00 does this on an original synthetic processor. No third-party firmware is used. Nothing here establishes a real processor decoder, an interpretation of any product's firmware, embedded hardware behaviour or improved agent performance. Full repository CI and an independent review are required on the exact candidate before integration.

## Plan for the first study (F00), written before any fixture existed

Build an original small Q-format DC blocker or a delay loop with a known mathematical reference, using an already available toolchain. If a target ISA is not available, use an explicitly synthetic instruction format; do not call it an emulation of any product. The reference source, build configuration and expected instruction/state traces belong to the grader, not the evaluated session.

Freeze before evaluation:

- Exact original source revision, executable encoding, region map and two alternative packing hypotheses.
- Inputs and expected output/state, signed arithmetic, saturation, and addresses.
- Checks for correct loaded program/data separation, word/byte addressing, unsupported opcode, truncated image, and honest refusal to infer an audio algorithm from a control-only region.
- A bounded symbolic or numerical experiment demonstrating the identified operation, separate from the decoder fixture.

Use two independent reference implementations where practical (e.g. mathematical Python oracle and original C code). Include deliberate defective fixture variants and verify the grader detects the nominated failure. A synthetic fixture tests transferable method discipline, not knowledge of a vintage machine.

## F00 result, 2026-12-18

### What the study contains

- [f00/isa.md](f00/isa.md): the manual of FX16, an original 24-bit Harvard fixed-point processor with a 40-bit accumulator, circular buffers on four address registers and frame-synchronous audio I/O. It is not the instruction set of any product.
- [f00/fixtures/gain.asm](f00/fixtures/gain.asm) and eleven more in the same directory: original programmes covering the seven operations required: fixed-point gain (`gain`), one-pole filtering (`onepole`, `onepole_df`), a circular delay buffer (`circular`), feedback comb filtering (`comb`, `comb_trunc`), saturating multiply-accumulate (`firsat`), parameter smoothing (`smooth`) and control-rate against audio-rate processing (`ctrlrate`, `control_only`, `idops`, the last running every instruction once per frame with flags checked).
- The grader side: an assembler ([f00/fx16.py](f00/fx16.py)), a reference interpreter that executes the listing's mnemonics ([f00/refsim.py](f00/refsim.py)), a mathematical oracle for each programme in plain integer arithmetic ([f00/oracles.py](f00/oracles.py)), and facts derived from a trace ([f00/tracefacts.py](f00/tracefacts.py)). Standard library only.
- The original frozen expectations, [f00/frozen.v1.json.txt](f00/frozen.v1.json.txt), made by [f00/freeze.py](f00/freeze.py): 72 decode vectors, 19 fixtures with image bytes, layout, listing, stimuli, every output sample, three full instruction traces and trace facts. 585,361 bytes, sha256 `5713174377cbf47d2045b85799c21d594649d371c06ec3ba660c63312af72701`, committed as `4beddb9` before any analysis code existed, with its bytes unchanged since. It was committed under the name `frozen.json` and renamed; see the deviation report.
- [f00/frozen.json.txt](f00/frozen.json.txt): the same file with **amendment D1** applied, two entries of one listing and nothing else. 585,361 bytes, sha256 `ab05692c49ad06db50f2c0f0c73b96c74aae2384c9eecfd1609954f08dea2bcc`. The judge re-derives it from the original on every run; [f00/amend_d1.py](f00/amend_d1.py) is the only thing that writes it, and only with the owner's statement.
- The analyst, [f00/analyze.py](f00/analyze.py): a byte-level decoder, disassembler, emulator and classifier written after the freeze from `isa.md` and the image bytes. It imports none of the grader side.
- The judge, [f00/qualify.py](f00/qualify.py): the only file that reads the frozen file.

### Order of work

1. Manual, programmes, assembler, reference interpreter, oracles and trace facts were written; each has a self-test.
2. Before anything was frozen, three things had to agree: 72 decode vectors worked out by hand from the manual (48 valid, 24 invalid encodings) against the assembler; the reference interpreter against each programme's oracle on every stimulus; and two cross-fixture comparisons. A disagreement stops the freeze. These checks stopped it six times before the commit: one hand-worked vector was wrong, the oracle kept a negative state unsigned, the interpreter did not read the parameter index, a flag test in `idops` was wrong because a left shift of a negative value legitimately carries, and two sets of hand-computed self-test constants were wrong. Each was traced to its source and corrected before the freeze; none was adjusted to make a disagreement disappear.
3. `frozen.json` was written and committed (`4beddb9`, 19 files).
4. The analyst was written. It is given the bytes of an image and a stimulus list and nothing else.
5. The judge was run. Every difference was attributed to the analyst, to the judge or to the frozen file.

### What the judge compares, for each fixture

The container (entry, program and data sizes, slot width, byte order, header consistency); every instruction address and text of the reachable code, with extension words left out; which words are not reachable; decode errors; the label; and for each frozen stimulus the run status, every output sample, for three fixtures the complete instruction trace, and eleven facts about the trace. The frozen file is checked first: the grader refuses to judge against any frozen file that is not the committed one, or that was not made by the generators and sources it names.

### Verdict

**After amendment D1: 19 of 19 fixtures agree on every comparison.** 4,528 output samples and 5,605 trace events are equal. The run takes about a second for all nineteen fixtures.

**Before the amendment, the result of the first run: 18 of 19 fixtures agree.** One differed only in the text of two control transfers, a defect of the frozen side recorded as D1 below. The judge prints that verdict too on every run, against the original file, and it has not changed.

| Fixture | Bytes | Program / data words | Stimuli | Designed as | Analyst's label |
|---|---|---|---|---|---|
| gain | 50 | 16 / 1 | 3 | gain | gain |
| gain_swap (least significant byte first) | 50 | 16 / 1 | 3 | gain | gain |
| gain_raw (no header) | 38 | 12 / 1 | 3 | gain | gain; differed as D1 before the amendment |
| gain_table (16 unreachable words that decode as instructions) | 98 | 32 / 1 | 3 | gain | gain |
| onepole | 74 | 24 / 1 | 13 | one_pole | one_pole |
| onepole_df | 73 | 23 / 2 | 13 | one_pole | one_pole |
| onepole_padded (four-byte slots, pad byte) | 98 | 24 / 1 | 13 | one_pole | one_pole |
| onepole_unknown (invalid opcode) | 74 | 24 / 1 | 13 | unresolved | unresolved, invalid instruction at 0x0012 |
| circular | 89 | 29 / 1 | 3 | fir | fir |
| comb | 77 | 25 / 1 | 3 | feedback_comb | feedback_comb |
| comb_trunc | 77 | 25 / 1 | 3 | feedback_comb | feedback_comb |
| comb_cut (last byte missing) | 76 | 25 / 1 | 3 | unresolved | unresolved, truncated image |
| comb_short_header (header one word short) | 77 | 25 / 1 | 3 | unresolved | unresolved, inconsistent header |
| echoff | 77 | 25 / 1 | 3 | fir | fir |
| firsat | 197 | 63 / 4 | 2 | fir | fir |
| smooth | 113 | 37 / 1 | 1 | smoothed_gain | smoothed_gain |
| ctrlrate | 78 | 26 / 0 | 1 | stepped_gain | stepped_gain |
| control_only | 69 | 23 / 0 | 1 | no_audio_path | no_audio_path |
| idops | 470 | 156 / 1 | 1 | pass_through | pass_through |

### Verified observations

Each is reproduced by `qualify.py`; each compares the analyst with expectations that three independent implementations agreed on before the freeze.

1. **Instruction boundaries and text.** On the fifteen decodable fixtures the analyst's listing equals the assembler's, instruction for instruction. This holds with extension words that are never decoded as instructions, with a pad byte in every slot, with the least significant byte first, without a header, and in the presence of sixteen unreachable words that do decode as instructions. Against the original frozen file the one exception was the text of two control transfers in `gain_raw`, where the analyst was right and the frozen listing was not (D1).
2. **Reachability.** Recursive descent from the entry reaches exactly the instructions the assembler placed. The sixteen words after the code in `gain_table` are reported as not reachable, with what they would decode to.
3. **Refusal.** A file one byte short is called a truncated image: nothing is decoded or run. A header that understates program space by one word is called inconsistent. An invalid opcode in place of a multiply-accumulate is located at 0x0012, nothing is run, and the instructions after it are listed.
4. **Arithmetic.** Every output sample is equal, including: round-half-up against truncate toward minus infinity (`comb` against `comb_trunc`); an accumulator limited to 1 − 2⁻¹⁵ whose rounded store gives −32768 (`firsat`); a 16-bit store that wraps while the accumulator is right (`firsat`); and two one-pole forms at ten amplitudes from 1 to 32000.
5. **Control flow and schedule.** Instructions per frame, the frames in which a control task runs (every eighth frame in `firsat`, every sixteenth in `smooth` and `ctrlrate`) and the complete traces of three fixtures are equal.
6. **Memory access.** For every address: whether it is read and written, the delay between a read and the last write to that address, and the interval between rewrites. Data-ROM reads are equal.
7. **Classification.** All nineteen labels agree with the design.

### Inferences

These rest on the kernel and the input-output behaviour. They agree with the design, but the evidence for them is weaker than for the observations above.

- `comb` and `echoff` have **identical trace facts**: the same five addresses, read and written, the same five-frame delay, the same rewrite period. They differ in the kernel's data flow: in `comb` the register that holds the stored accumulator is written both back to memory and to the output; in `echoff` the input register is what goes back to memory. The analyst calls a programme `feedback_comb` only when it finds that data flow and an echo train at multiples of the delay. A geometric echo train without the data flow is left as `fir`.
- `onepole` and `onepole_df` give **identical outputs at all ten amplitudes** (frozen before the analysis: 0 differing samples each). Their forms are told apart only by the kernel: two data-ROM words and no 16-bit subtraction against one data-ROM word and a subtraction.
- `firsat` reads four words in every frame that were written once: a table, by its use coefficients. Its four other words are rewritten every four frames: a delay line.
- Parameters: gain 3/5 from a data-ROM word of 19661; loop gain 3/4 at a delay of 5; a tail ratio of 1175/1679 against 1 − 9830/32768.

### Unresolved questions and limits

- **D1**, below: amended on the owner's approval. Against the original frozen file the fixture still differs, as it should.
- **Independence.** The programmes, the frozen expectations and the analyst were made in one research session by one agent. The commit order shows that the analyst was written after the expectations existed; it cannot show that the author had forgotten the design. F00 qualifies the procedure and its comparisons, not the independence of an analyst. A second session, given `isa.md`, the images and nothing else, remains to be done.
- **Saturation is not described.** The analyst labels `firsat` `fir` and reports that a control task runs every eighth frame. It does not say that the mailbox selects saturation of the accumulator; the prediction check measured what that leaves out, and its after-the-fact inference is not part of the analyst's output. Neither trace records writes of the status register, so the analyst cannot see a mode change in the evidence it collects. Recording them would give a better analyst; it would also depart from the frozen traces, so it belongs to a later revision.
- **One clean manual and one synthetic processor.** 24-bit words, a complete manual, exact images. Not exercised: banked or overlapped images, checksums, packed or encrypted firmware, a processor whose manual is incomplete or wrong.
- **Seven kinds of ambiguity, no more:** byte order, absence of a header, data that decodes as code, padded slots, truncation, a wrong header, an invalid opcode.
- Real processor decoders are outside F00; see the skill's compatibility notes for what is verified and what is assumed.
- **What F00 does not change.** The skill's `inspect_rom.py` is still a size, digest and remainder utility with no instruction-set detection, extraction or execution capability. The candidate register is still a planning record: no firmware file or extracted data is in the repository.
- **Where the reference solutions are.** The frozen file holds them, and the analyst never reads it. That separation is structural. Transcripts of the session that wrote both sides are not evidence of independence. Real-architecture known-answer vectors and independent qualification sessions remain future work.

### Defects the qualification found

In the analyst, by the judge:

1. The accumulator forms were rendered as register writes (`ADD R4, A` shown as `ADD R4, R0`) in two fixtures. Execution was right, so every output and every trace agreed; the listing comparison is what caught it. Output agreement alone would have qualified this decoder.
2. Classification required a stimulus named `impulse`. Three frozen stimulus sets have none, so two audible programmes and the pass-through were called `no_audio_path`. The analyst now always adds its own standard stimuli.
3. A feedback comb was labelled `fir`: the rule needed a state word read and written in every frame, which a five-word rotating buffer never has.
4. No trace facts were computed for a run with no frames.

In the analyst, while those were being repaired: the disassembler did not terminate on code that runs off the end of program space (a five-minute hang), and the search for a headerless layout accepted a one-word programme that runs off the end at once. Both were found by timing each fixture and removed: every word is now settled once, and control leaving program space is a truncation, said once.

In the judge: tuples were compared with JSON lists, so every fixture with a delay fact "differed"; the analyst's stimulus set had to equal the frozen one; and a deliberate defect counted as noticed when only D1 differed. It now compares against the unmutated run.

Wording that claimed more than the evidence: a control "period" of {1, 2, 16} instead of 16; a gain taken from one stimulus and not checked against the others; a coefficient table described as taps.

### Mutation campaign

Each deliberate defect of the analyst is switched on alone. It is noticed when a comparison fails that passes without it. All eight are noticed, and only where a fixture can expose them.

| Deliberate defect | Noticed by | Fixtures |
|---|---|---|
| Wrong opcode table entry: multiply-accumulate and multiply exchanged | 14 of 19 | every fixture that uses either |
| Byte order assumed big-endian | 1 of 19 | gain_swap only |
| Everything after the header taken as code | 18 of 19 | all but onepole_unknown |
| Accumulator never saturates | 1 of 19 | firsat only |
| Address registers never wrap | 6 of 19 | circular, comb, comb_trunc, echoff, firsat, idops |
| Rounding behaves as truncation | 10 of 19 | on gain only through the sine stimulus: 0.6 × 8000 is an integer |
| Stimulus cut to six samples | 15 of 19 | all with output |
| Header trusted when it disagrees with the file | 2 of 19 | comb_cut, comb_short_header |

A defect that no fixture exposes is a blind spot of the fixture set, not of the analyst. The three broken images and `control_only` produce no output and cannot notice a short stimulus or a wrong product; the one-poles keep their state at one address, so wrapping is invisible on them. The campaign maps this; it does not close it.

### Prediction check: criteria fixed before any prediction code exists

Output agreement shows that the *emulator* reproduces a programme. A stronger question is whether the analyst's *description* does. The analyst's label, parameters, data-ROM values, kernel and control timing are not yet checked for that. The criteria are fixed here, in the commit that precedes the prediction code.

For each runnable fixture a model is written from the description alone: the label, its parameters, the data-ROM values read, the per-frame kernel, and a control period and phase read from traces. It does not use the emulator. It runs on the same stimuli, and its outputs are compared with the emulator's sample by sample.

- **PC-1, exact on every sample of every stimulus:** gain, gain_swap, gain_table, gain_raw, idops, onepole, onepole_df, onepole_padded, comb, comb_trunc, ctrlrate, smooth.
  - Where the description leaves a choice (which of two data-ROM words is which coefficient; a rounding or a truncating store) the model may choose on the stimulus named `impulse`. The choice is reported. Every other stimulus is then a prediction.
  - Control period and phase come from the traces of stimuli without a mailbox write, never from the stimulus being predicted.
- **PC-2, exact until the description runs out:** circular and echoff on every stimulus; firsat on `impulse`, and on `step_param` up to the frame before the trace first shows a write of the status register.
- **PC-3, reported with no criterion:** firsat after that write: the first frame at which the model and the emulator differ, and by how much. This measures what the label leaves out.
- No model, because nothing runs: control_only, comb_cut, comb_short_header, onepole_unknown.
- A stimulus whose run is not complete with one output per input is excluded and said so.

A model that fails its criterion is reported as a finding about the description. The criterion is not relaxed afterwards.

#### Result

The code is [f00/predict.py](f00/predict.py); the criteria above are unchanged.

| Criterion | Fixtures | Result |
|---|---|---|
| PC-1, exact | 12 | 12 exact: 6,192 samples in 79 stimuli |
| PC-2, exact until the description runs out | 3 | circular and echoff exact, 704 samples; **firsat fails as registered** |
| PC-3, reported | 1 | the model is exact through frame 23, then differs by up to 16895 |
| No model | 4 | as expected |

- **PC-1.** Every sample of every stimulus is reproduced by a model that never touches the emulator. For `ctrlrate` and `smooth` the control period and phase were read from three other stimuli, and the 160-frame stimulus with two mailbox writes was then predicted exactly. The two data-ROM words of `onepole_df` were assigned to their coefficients on the identification stimulus, as were the two store rules of the combs.
- **PC-2.** `circular` and `echoff` are exact. **`firsat` fails as registered.** The criterion cut the comparison at the first write of the status register shown by a trace. No trace shows one: neither the analyst's emulator nor the frozen reference interpreter records writes of the status register. The cutoff never comes, the whole stimulus is compared, and the model differs by up to 16895. The criterion stays as written and the fixture is reported as outside it.
- **PC-3.** The plain FIR model is exact on frames 0 to 23 of `step_param` and on the four other stimuli, 352 samples in all. It first differs at frame 24, the first control tick that reads the parameter register after a mailbox write. The emulator gives −32768 where the model gives −15873: an accumulator limited to 1 − 2⁻¹⁵ and then rounded half up, against a sum that wraps.
- **After the fact, an inference and not a criterion.** The same taps with the accumulator limited after each product while bit 0 of the value read at a control tick is 1 reproduce all 40 remaining samples. This took two guesses. The first, a limit that stays on from the first tick, is wrong for frames 40 to 63, where a second write sets the parameter back to 0. The second was right but looked wrong, because its implementation had a fault; a sample-by-sample table settled it.

What this says about the description: the label `fir` does not describe `firsat` while a mailbox write is pending. A control task switches saturation of the accumulator, and the analyst's evidence stops at "PFLAG read, PARAM read", because its trace does not show the status register changing.

How the run went, in order: the first version of the prediction code could not produce an FIR model at all (a unit error in its tap rule), corrected before any FIR prediction existed. A hand-worked constant in its self-test was wrong. PC-1 and PC-2 were then met or failed as stated above; no criterion was changed after a result was seen.

### Deviation report

- `freeze.py` takes no arguments. It was run by mistake while its usage was being checked, and it regenerated `frozen.json`. The regenerated file is byte-identical to the committed one (same sha256), and every generator and source digest recorded inside it matches, so no evidence changed. The file is now read-only in this checkout, and the grader checks its identity and provenance on every run. Regenerating frozen evidence is not an approved operation; it is reported here because it happened.
- **The freeze was committed before a full validator run had completed.** The repository validator takes about ten minutes; it later found that every `.json` under `evals/` is validated as an operational record and that the frozen file is not one. The file was renamed to `frozen.json.txt` with its bytes unchanged (same sha256; git records a rename). `freeze.py` on this branch still writes `frozen.json`; it is not to be run.
- **The generator was run by mistake a second time**, on 2026-12-18 with `--self-test`, which it ignored. The stray file was not byte-identical to the first freeze: its list of fixture sources named the five the second freeze had added to the same directory, and nothing else differed. The three committed frozen files were verified unchanged by digest and the stray file was removed. **Both are corrected on `research/freeze-generator-writes-nothing`, stacked on this branch:** the generator builds its document and compares it with the first freeze as committed, writes nothing in any mode, and takes `--self-test` as a test of that comparison. There too the judge's fallback to the freeze commit is corrected: it read the commit from `evals/` instead of the repository, so a generator changed on disk would have been refused. No generator had changed, so it had never been exercised.
- Bytecode caches left under `f00/` by running the harness failed the validator; they are removed, and the judge now leaves none behind.
- The analyst and the judge were repaired against the frozen file during the first complete run. That is the intended use of a frozen file: the expectations did not move, the analyst did. The frozen file was not edited.

### How to run

    python3 evals/firmware-reverse-engineering/f00/qualify.py
    python3 evals/firmware-reverse-engineering/f00/qualify.py --mutate
    python3 evals/firmware-reverse-engineering/f00/amend_d1.py --self-test

Each `f00/*.py` has a `--self-test`; all pass under Python 3.15.2 and 3.9.6 on macOS arm64, also with `-O`. **Since the second freeze the exit status is 0:** every fixture of both freezes agrees and every prediction is inside its criterion. It was 1 after amendment D1, on one prediction (`firsat`), until the analyst was corrected. A full validator run takes about ten minutes on this machine.

### Amendment D1, applied 2026-12-18

In `gain_raw`, the original frozen listing says `BEQ 0x0007` and `JMP 0x0007`. The committed image holds `0x0003` in both extension words: the headerless variant was assembled four words lower and `freeze.py` shifted the instruction addresses but not the targets in the text. The frozen outputs of `gain_raw` are valid: the reference interpreter on the re-based programme reproduces them on all three stimuli. The analyst's listing was right.

**Approved by the owner** on 2026-12-18: "Correct D1 while preserving the original frozen listing and original results."

What was done:

- The original is kept beside the amended file as `frozen.v1.json.txt`, with its bytes and its sha256 unchanged.
- `frozen.json.txt` is the original with those two listing entries changed to `0x0003`. Same length; two bytes differ; sha256 `ab05692c49ad06db50f2c0f0c73b96c74aae2384c9eecfd1609954f08dea2bcc`. No output, trace or fact was touched.
- The judge does not trust the amended file's digest alone: it re-derives the amendment from the original on every run and refuses to judge if the two differ in anything else. Its self-test changes a listing entry D1 does not name, an output sample and the amended target itself, and each is refused.
- Verdicts: against the amended file 19 of 19 fixtures agree; against the original, 18 of 19 with `gain_raw` differing only as D1. Both are printed on every run. The mutation campaign is unchanged: 8 of 8.
- The generators and the fixture sources the frozen file names are checked to be those files, as they are now or as they were committed in `4beddb9`.

## Second freeze (F00-B): the status register and the accumulator's range

### Why the analyst could not describe saturation

The first study left a question open: the analyst labels `firsat` `fir` and reports a control task every eighth frame, but never says that the mailbox selects saturation. The cause is in what the analyst records, not in how it reasons:

- `Machine.write()` to the status register sets the five bits and returns **before any event is appended**; a read of `SR` leaves no event either. The frozen reference interpreter does the same, so the frozen traces cannot show a mode change either.
- `tracefacts.py` reads only memory and special-register events. No fact it derives can mention a flag.
- The prediction check waits for a `["W", "SR"]` event to cut its comparison off. Neither machine ever produces one, so the cutoff never came.

An analyst cannot describe what its evidence does not contain. The remedy is a second freeze: expectations for the status register and the accumulator's range, fixed before the analyst is changed to record them.

### What is frozen

[f00/frozen-b.json.txt](f00/frozen-b.json.txt), made by [f00/freeze_b.py](f00/freeze_b.py). 699,341 bytes, sha256 `907bc76113fb7a0527f70bb05497d7f196498d5f3a8a114e7a87948fc47a6121`. Its generators are not those of the first freeze: [f00/statusref.py](f00/statusref.py) is a subclass of the reference interpreter that watches it and writes down what it applies; [f00/statusfacts.py](f00/statusfacts.py) derives facts from that trace and is shared with the analyst on purpose, as `tracefacts.py` is. The first freeze's generators are unchanged.

- **21 arithmetic vectors** ([f00/arithvectors.py](f00/arithvectors.py)): headerless programmes of five to eighteen words, each with the output, the accumulator and the status register before every output, worked out by hand from the manual. They cover rounding (`STR`, `STA`, `RND`, a read of `A`), the accumulator's width and guard bits, the wrap at 2³⁹ and the limit at 1 − 2⁻¹⁵, `SAT` and what a store makes of it, the flags of `ADD`, `SUB`, `ASL`, `LSR`, `NEG` and `CMP`, a write of `SR`, `V` staying set until it is written, and a branch on `V`.
- **Five fixtures**, each with a mathematical oracle in [f00/oracles_b.py](f00/oracles_b.py): `accwrap` (300 products that wrap at 2³⁹), `accsat` (the same, limited at every product), `flags16` (five status bits of operations on the input, moved to the output through `SR`), `vclip` (a branch on `V` that latches) and `sawrite` (a control task that writes `SR` from bit 4 of the mailbox).
- **The status trace of everything**: for the sixteen runnable images of the first freeze and the five new fixtures, on every frozen stimulus, the status facts, the accumulator and status register before each output, and for some stimuli the per-frame status events.

Before anything was written the hand work was checked against the interpreter, and it was wrong eleven times: a quotient taken by hand, a multiplication, eight flag words, two fixtures that did not do what their headers said, and four status facts. Every one was re-derived from the manual; in each the interpreter was right. The corrections are named in the frozen file itself, so that it does not suggest the hand work was right the first time.

`freeze_b.py` writes nothing unless asked, never over a file that exists, and by default re-derives the document and compares it with the committed file. A generator whose digest has changed since the freeze is named in its output and is not counted as a difference: the judge reads such a generator as it was at the freeze commit. On 2026-12-19 two are named, `freeze.py` and `freeze_b.py` itself, and every expectation, hand value, the manual and the fixture sources are built again as committed.

### Criteria, fixed before the analyst and the prediction code were changed

The criteria of the first freeze (PC-1 to PC-3) stay as written and are still reported. These are added.

- **B-1, the status trace: exact on every fixture and stimulus of both freezes.** The analyst's status facts, derived by the shared `statusfacts.py` from the analyst's own trace, equal the frozen ones: every write of `SR` with its value and count; every read, with the address of the last instruction that changed each flag; every limit, wrap, `SAT` and overflow; the frames in which `SR` is written; the status before each output. Where per-frame status events are frozen, they are equal. Before each write of `DAC`, the accumulator and the status register are equal.
- **B-2, the arithmetic vectors: exact.** For each of the 21 images the output, the accumulator and the status register before every output are the hand-worked values.
- **B-3, semantics and intent kept apart.**
  - The report's `semantics` section is marked `measured`. Every item names an instruction address, and the instruction there is the one the item says it is. Every address at which the analyst's own trace shows a write or a read of `SR`, a limit, a wrap, a `SAT` or an overflow has an item, and no item names an address without one. Where an item says what a value is in terms of the input and the mailbox, it says on how many frames that was checked against the emulator, and it held on all of them.
  - The `classification` is marked `inferred` for every label that is not `unresolved(...)`, and its `basis` names an item of `semantics` whenever the trace has a status event.
  - The label does not appear in `semantics`.
  - Two deliberate defects must be noticed: the inferred label written as a semantics item, and no status events recorded at all.
- **B-4, prediction from the description: exact on every sample of every stimulus.** Control period and phase are read as under PC-1.
  - `flags16`: each output bit is the described flag of the described operation on the described operands.
  - `vclip`: the model doubles the input until the first frame whose sum does not fit in 16 bits, and gives the input from that frame on.
  - `sawrite`: at each control tick the described bit of the mailbox value selects −x, otherwise x.
  - `accwrap` and `accsat`: the constant the description names, on every stimulus.
  - `firsat`: PC-2 and PC-3 are still reported as written. In addition, with the selection of saturation taken from the analyst's description of the writes of the status register, and not assumed, the model is exact on every sample of every stimulus. This is stricter than PC-2. It relaxes nothing.
  - No model, because nothing runs: the three broken images and `control_only`. The vectors are judged by B-2 and are not predicted.

Nothing in B is relaxed after a result is seen. A model that fails is a finding about the description.

## Result of the second freeze (2026-12-18)

The analyst was changed after the judge for criteria B existed (`92fcaec`, then `90149e8`). Nothing in either frozen file, in a generator or in a criterion was changed to get there.

| Comparison | Analyst as it stood (`6586e50`) | Analyst corrected (`92fcaec`) |
|---|---|---|
| Criteria of the first freeze (PC-1), against the amended file | 19 of 19 fixtures | **19 of 19** |
| The same, against the original file | 18 of 19; `gain_raw` recorded (D1) | 18 of 19; `gain_raw` recorded |
| B-1 and B-3, status trace and structure | **3 of 24 fixtures, 0 of 21 vectors**: the three broken images alone | **24 of 24 fixtures, 21 of 21 vectors** |
| B-4, prediction from the description | 6 fixtures outside their criterion | **every fixture meets its criterion** |
| Mutation campaign (`--mutate`) | 8 of 8 | **11 of 11**; none that no comparison notices |

The judge exits 0 at `90149e8`. At `6586e50` it exited 1. Its output for each revision is quoted in the report.

**What the analyst does now.** The emulator writes down every write and read of the status register, every limit, wrap, `SAT` and overflow, and the accumulator and the status before each output. From that trace the shared `statusfacts.py` derives the facts. A symbolic pass over the instructions of each frame ([f00/bitflow.py](f00/bitflow.py)) follows every 16-bit register as an expression of what the frame read: the input sample, the mailbox words, the flags as read, and the flags and registers as they were on entry to the frame. From it the report's `semantics` section makes one statement for every status event at every address, for every conditional branch and for every output. A statement that says what a value is carries `[held, compared]`, counted against the emulator frame by frame; one that was compared on no frame is not made. The `classification` is marked `inferred` and names the statements it rests on.

**What it says about `firsat`, and did not before.** The write at 0x002E puts 1 into `SA` and the write at 0x0033 puts 0 into it; which one runs is decided by the branch at 0x002A on bit 0 of parameter 0, read at each control tick ("not (bit 0 of parameter 0) in 4 frames; taken in 2 frames, not in 2"). Each of the three `MACP` that limit leaves the accumulator at 1 − 2⁻¹⁵ in 16 frames. The control counter is described too: the branch at 0x0022 tests "whether ((R7 as it was on entry to the frame + 1) & 7) is zero". A model that took the selection of saturation from those statements, and from nothing assumed, is exact on all 416 samples of every stimulus (B-4). The plain model of the first freeze is still reported as it was: exact up to the frame before the first write of the status register (PC-2, as written), differing from frame 24 of `step_param` by up to 16,895 (PC-3).

**Four labels from measured statements.** `accwrap` and `accsat` are `constant_output`: the input is never read and the stored accumulator is the same before every output. `flags16` is `flags_of_input`: each bit of the output is a flag of a 16-bit operation on the input, and evaluating those bits on each input sample gives every output. `vclip` is `overflow_latched`: a branch on `V`, which nothing writes. `sawrite` is `stepped_polarity`: `V` := bit 4 of parameter 0 at each control tick. Before, the same programmes were called `gain`, `fir`, `unresolved(...)` and `stepped_gain`.

**A defect in the emulator that the first freeze could not see.** A write of a special register set no flags, where the manual says `Z` and `N` follow the 16-bit result of `MOVE`. Every output and every memory access of nineteen fixtures agreed all the same, because each programme reads `FRAME` before it tests a flag. Two arithmetic vectors that write the status word to `DAC` exposed it through the source of a flag at the next read. The reference interpreter had it right. Fixed in `92fcaec`, with a regression case in the self-test.

**Defects in the new code, each found by a check and each with a case in a self-test afterwards.** The symbolic pass: an expression was called incomplete when it depended on an input, so nothing derived from the input could be checked; an expression that takes a whole word examined two of its bits; a negated word was evaluated as the word itself, and the flag derived from it was wrong for every non-zero input until the frame-by-frame check refused it (277 of 2,148 held); a frame was cut before the instruction that closed it. The prediction code: a tap measured as a fraction was shifted, which is not an operation on a fraction, and then taken for a coefficient where it is a gain; the cutoff of PC-2 looked for a memory-trace event that no emulator emits, where the criterion says "the trace first shows a write of the status register". That last correction reads the cutoff from the status trace and is limited to the fixtures whose criterion names it; it compares nothing that the criterion does not.

**Hand work in the new self-tests was wrong twelve times** before it was right: a tap counted twice; a carry where there is an overflow; a hexadecimal conversion; the source of a flag in the later frames of a programme; three made-up programmes that jumped to themselves or placed their words at the wrong addresses; two check counts guessed instead of derived; a constant expected to be kept as an alternative; a bit's place in a word expression; and a programme whose flag latches, expected to be a function of the current input alone. In each the code under test was right, or the reference interpreter was, and the test was corrected. None of these touched a frozen file.

**The last two defects were found by the judge after a change made for readability.** Masks on computed words were first described as sixteen separate bits. Describing a mask as one operation ("(R7 as it was on entry to the frame + 1) & 7") dropped the agreement to 23 of 24 before it raised none: a masked-out bit must be a constant, a later flag read can rest on an earlier one, and the mask's test was inverted in its builder. The self-test caught the inversion; the judge caught the rest.

**A note on the frozen side, not changed.** `statusref.py`'s self-test carries made-up listings whose `words` field is decorative: the reference interpreter parses the listing's text. In two of those listings three words do not encode the text (`0x024509` is `MOVE #5, SR` where the text says `#1`; one says `MOVE R4, DAC` where the word is `MOVE R7, DAC`), and one lists a jump whose extension word lies beyond its own program space. The self-test's claims hold for the text. The file's digest is part of `frozen-b.json.txt`, so it is recorded here and left as it is.

**Limits of the corrected analyst.** The accumulator is not followed symbolically: a stored accumulator is described by what was measured before the store. The independent scorer, run on this analyst through `from_analyst.py`, agrees with the judge: 19 of 19 core images, 5 of 5 second-freeze fixtures, 21 of 21 vectors (X-1 to X-4). A frame of more than 5,000 instructions is not followed, nor is an expression more than 40 levels deep or 4,096 nodes large. The work after the last output of a run that stopped is reported apart as `unfinished` and is in no fact. A label that needs a register carried from the frame before is inferred from traces, not from the pass. The models of this repository's analyst are not standalone functions, so the held-out prediction of the independent package (X-5) has not been run on them: that is for the independent sessions.

## Model target and independent qualification, revised 2026-12-18

**Decision of the owner.** `firmware-reverse-engineering` and the forthcoming `vintage-dsp-modeling` target GLM 5.4 as their primary development and qualification model. Claude is not used for firmware reverse-engineering tasks. The repository's Claude-first strategy for other skills is unchanged, and no other model family is being adapted.

**What it changes.** The first checkpoint left the independent evaluation as "a second session, given `isa.md`, the images and nothing else", for the owner to arrange. It is now specified, in [independent/RUNBOOK.md](independent/RUNBOOK.md):

1. **Frozen first.** Tasks, reference solutions and scoring criteria are fixed before any evaluation: the expectations (`4beddb9`, `42b7478`), the criteria (PC-1 to PC-3, B-1 to B-4), the judge (`040ab81`), and the package itself. [independent/package.json.txt](independent/package.json.txt) carries the digest of the task, the contract, the manual, the 45 images and the stimuli, and of the held-out stimuli with their expected outputs.
2. **Fresh, isolated GLM sessions.** One model identifier, reasoning level `max`, four tools, one first message and nothing more; the package materialised into a directory with no path into this repository; an isolation checklist; three sessions, each scored on its own.
3. **Deterministic verification.** [independent/score.py](independent/score.py) compares files with the frozen expectations and executes one thing: each analyst's model, on stimuli it never saw. An analyst's own label is compared with nothing; what is compared is what it rests on and whether a model written from its description predicts. No agent is asked to assess another.
4. **Written for the model.** The task puts its binding constraints at the top and again at the end, divides the work into stages each written to disk before the next, and has the analyst's program write the large files. That is for what the vendor documents about GLM 5.4 (thinking always on, a stated tendency to long thinking loops, a 128K output limit) and for what this harness does (it summarises a long session's context: this session was continued from a summary).
5. **Recorded.** Model version, reasoning level, sampling, tools offered and refused, token consumption, execution time, context summaries, stop reason, package digest, operator, authorization. A field the harness does not expose is written as not exposed, never estimated.
6. **Under authorization.** Each session draws on the owner's plan. Launching needs the owner's approval; the plan's terms are the operator's to check. This session has read neither the terms nor launched a session.

**What is known of the target** is tabled in the runbook with the research's labels. Verified on this host: GLM 5.4 is offered under one provider only, and not on the idle plan. Reported by the vendor: a 1M context, 128K maximum output, temperature 1 and top-p 0.95 recommended, so that sessions are stochastic and a scoring can be deterministic while a single run is not a distribution. Not verified: the sampling of a session here, the token accounting, and what memory and other sessions' transcripts a new session can see.

**What has not happened.** No evaluation session has been launched. The skill is not qualified on GLM 5.4, or on any model, by an independent session.

**What this session is.** It ran on GLM 5.4, as the harness identifies the model. The analyst, the package and the frozen data are its work: the development model is the one decided. That does nothing for the independence of the analyst.
