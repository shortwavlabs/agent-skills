# Proposal: a binary study of the MIDIverb's microcode

2026-12-18, updated 2026-12-19. A proposal for the owner's decision. **Nothing has been acquired.** No archive was opened, listed, downloaded or extracted, and no firmware was decoded or run. Everything below comes from the emulator driver that the [case study](case-study.md) already cites, read in full this time ([S1](../sources.tsv)), and from the case study's own experiments.

## Summary

- **Proposed:** a static decode and structural analysis of one image, the DSP microcode ROM of the Alesis MIDIverb, U51, labelled `mvobj_2-6-86`, expected at 16,384 bytes.
- **Question:** how do sixty-three real programmes spend 128 instructions and 16,384 words of delay per sample: how many loops each has, how long and how heavily damped, how two outputs come from one input, and how much of the instruction stream is used at all.
- **Not proposed in this study:** the controller's firmware, which would be identified and left closed; the MIDIFEX's microcode; any execution of third-party code, in the F01 model or in an emulator.
- **Needed first:** the owner's resolution of the rights, the source and the publication limits (section 9), and two preparations that need no firmware (section 7).
- **Budget:** one download, expected well under 1 MB; under 5 MB kept outside Git; and nothing in Git but aggregate counts.

## 1. What the case study established, and where it stopped

F01 established, for original microcode on a restated model of the documented machine: that delay length costs memory and never instructions; that a loop with a half in it costs four instructions; that gains are sums of halves, so decay comes on a grid; that an accumulator which wraps turns overdrive into a cycle; that the rounding rule inside a loop decides whether a tail ends; that a truncating loop can settle one step short; and that a one's-complement store is an error of one that compounds. Twenty-four of its 86 frozen predictions were wrong, and [each is accounted for](failure-analysis.md).

It stopped at the model. **Whether the model is the machine is untested**, and reading the rest of the driver shows three places where the two differ or the driver says more:

1. **The pipeline.** The restated model executes instruction i at slot i, with its own opcode and its own delta, and applies the delta after it. The driver's loop, as its code has it, executes at every slot the opcode of instruction i−2 and applies the delta of instruction i−1, so each opcode runs at the address its own delta has already reached. The loop's comment says the opcode "comes from the previous instruction", which the code does not do. Which pairing the hardware has is not known. **For any real microcode this decides what every instruction means**, and it is the first thing a binary study would settle. Resolved on 2026-12-19 as far as documentation and original programmes can: [execution-models.md](execution-models.md).
2. **Saturation.** The driver clamps the output at the converter to ±4095 and says the hardware has saturation logic there. The case study's fifth consequence, that overdrive becomes a cycle, is true of the accumulator and of the model, and is softened at the output of the device.
3. **The input.** The driver quantizes each input sample to a 13-bit odd number. The least significant bit is always one, which is where a halving rule that is asymmetric on odd values would show.

The model's claims are about the model. A real programme is the one test of them that no original microcode can give.

## 2. The two stores of the device

| | Controller firmware | DSP microcode |
|---|---|---|
| Part | U54, a 2764 EPROM: 8,192 bytes | U51, a 27128 EPROM of 16,384 bytes, or a 27256 of which only the upper 16K is used |
| Label in the driver | `mvop_4-7-86` | `mvobj_2-6-86`; the MIDIFEX has `midifex_7-17-86` |
| Processor | an 80C31 at 6 MHz, with no internal program memory: this is its program | discrete logic, with no microprocessor |
| Content | 8051 machine code | 64 programmes of 128 two-byte instructions: a 2-bit opcode and a 14-bit delta |
| Addressing | read by the 80C31 at 0x0000, mirrored | programme number in the top six bits of the address, instruction index in the low seven |
| Does | reads four buttons, drives two seven-segment digits, receives MIDI, and selects the DSP's programme on port pins P1.2 to P1.7 | processes one input sample into a right and a left output sample, 23,437.5 times a second. The wet/dry mix is a potentiometer outside it, so a programme delivers the wet signal only |
| Same in both units | yes, by the driver's account | no |
| Answers questions about | how a user's choice reaches the signal processor | what the audio processing is |

They are told apart by architecture before any byte is read. The microcode is a multiple of 256 bytes, 64 times 256 exactly. The controller's image, as an 8051 program, would begin with the processor's interrupt vectors, a jump at address 0 among them. The driver also records a CRC-32 and a SHA-1 for each of the three images it names, and a zip archive's directory holds a CRC-32 and a size for every member it contains. **So which member is which can be established from the directory listing, with nothing extracted.**

A finding of this initiative is that the two must be kept apart in publication as well. A listing of either is the manufacturer's code. Counts, structures and distributions are knowledge about the design.

## 3. Questions that remain, and what would answer each

**The microcode answers these, by static decode.**

| # | Question | What would answer it |
|---|---|---|
| U1 | Which pairing has the hardware: the model's or the driver's loop's? | Decode under each, and test against what must be true of real microcode: the deltas of a sample sum to a small constant; the input slot executes an opcode that lets the input through; the output slots read memory; the silence programme is nearly empty |
| U2 | Of the 128 slots, how many do work, and are the fifteen after each output slot used? | opcode counts per slot, per programme |
| U3 | How many loops has each programme, how long is each, and what gain closes it? | every store read back later: the distance in cells and the number of half-adds between |
| U4 | How does one input become two outputs? | which cells the two output slots read, and whether they differ |
| U5 | How is the 16,384-word delay memory divided among the loops of a programme? | the cells each programme writes, and the gaps between them |
| U6 | What becomes of the input before any loop: how much is kept, as headroom? | the half-adds between the input slot and the first store |
| U7 | Is there damping in the loops, a stored half added on the next pass? | the structure of [comb_three_quarters](microcode.py) looked for in each programme |
| U8 | Are the sixty-three programmes sixty-three structures, or a few structures at other lengths and gains? | a comparison of each programme's structure with the others |
| U9 | What is the silence programme, and what does it say about the pairing? | its decode |
| U10 | How long are the delays, as times? | lengths in samples at 23,437.5 Hz; published as a range, not as a table |

**The controller's firmware would answer these. It is not proposed for study now.**

| # | Question |
|---|---|
| C1 | How does the programme number reach P1.2 to P1.7, and how long is the silence programme run when the effect changes? |
| C2 | Which MIDI messages are handled, how is the channel configured and kept, and what does the unit send to its thru output? |
| C3 | How are the buttons scanned, and what do "up", "down" and "defeat" do at their limits? |
| C4 | Does the controller contain any audio processing? By the architecture it should not, and that is the negative control for the distinction in section 2. |

**Neither store answers these. They are questions about the hardware.**

| # | Question | What would |
|---|---|---|
| H1 | Does the hardware halve as the driver's formula does, or toward zero, or toward minus infinity? | a measurement on a unit, or a schematic. The microcode can show whether real programmes depend on the rule |
| H2 | Does the accumulator wrap or saturate before the converter? | the same |
| H3 | What do the analogue filters and the soft-clipping circuit the driver does not emulate contribute? | a measurement; the driver's own account is that its model of the third filter is not accurate |

## 4. The proposed image

| | |
|---|---|
| Archive, by name | `ALESIS_MIDIVERB1_04-07-1986.zip`, as listed in the [register](../README.md). Its host is not recorded here |
| Member | the image of U51: expected at 16,384 bytes, or 32,768 if a whole 27256 was read |
| Identity | the driver records CRC-32 `1aa25250` and SHA-1 `ebd7ca26…a1bf` for a 32,768-byte file. A member with that CRC-32 in the archive's directory is the image the driver's author used. A member without it is another reading or another revision: recorded, and the study stops until the owner decides |
| Identified, not opened | the image of U54, `mvop_4-7-86`, 8,192 bytes, CRC-32 `14d6596d`: named here so that it is recognised and left closed |
| Not proposed | the MIDIFEX microcode, `midifex_7-17-86.u51` |
| Revision | the labels carry dates: 2-6-86 for the microcode and 4-7-86 for the controller. The archive's name carries the second. Which dates these are, and whether other revisions exist, is not established |

## 5. Expected educational value

- **A real instance of instruction-level budgeting.** The case study found what one comb costs on this machine. The ROM shows what a commercial design bought with 125 instructions and 16,384 words: how many loops, how long, at what gain, and how much was left over.
- **A real instance of the cheapest stereo.** One input and two outputs from one processor: whether the outputs are two taps of one loop, two halves of the memory, or something else.
- **A test of the model by a programme it did not influence.** Every principle in section 1 was derived from original microcode. A real programme either shows the same constraints being met or shows where the model is wrong, beginning with the pipeline.
- **A pattern for other devices in the register:** a controller that selects a programme on six port pins, and a processor that runs it unconditionally. The Roland DEP-5 and the Lexicon PCM 70 divide their work differently, and the contrast is itself a lesson.
- **For the DSP skill, later and by a separate proposal:** if the ROM holds a bank of combs as a reverb, the lengths and gains chosen for 16,384 words would be a documented example of structure under a shift-only coefficient set. No text, number or table of a programme would be transferred; only the design idea, with its provenance marked as derived from the study.

## 6. Provenance

| | |
|---|---|
| Of the device | documented by one secondary source, the driver, whose author calls it an educational tool based on two videos |
| Of the image | a listing in the DBWBP index, which states that its listings and verification are incomplete; the dumper and the method are unknown to this initiative |
| Independent check | the CRC-32 and SHA-1 in the driver, from a different hand than the archive |
| Record to be kept | archive name, member names, sizes, CRC-32, SHA-256 and byte count of the member studied, the date, and the authorization under which it was obtained; outside Git |
| Standing of any finding | REPORTED as to what the driver says, VERIFIED as to what the image contains once decoded under a stated pairing, and INFERRED as to what the device does |

## 7. Method and tools

1. **First, with no firmware: qualify the model under the driver's pairing.** Give the F01 model a second convention, write original microcode for it, freeze the expectations, and run. **Done on 2026-12-19, with no firmware:** [pipeline.py](pipeline.py) runs five models of the pipeline, the predictions in [pipeline-criteria.toml](pipeline-criteria.toml) were committed first, and six original programmes separate all five (45 of 45). The two machines are one under an exact re-encoding, so the case study's numbers stand for the re-encoded programmes. What three pages say under each convention is the table in [execution-models.md](execution-models.md): 23 of 36 predictions held, and the thirteen misses are recorded by cause.
2. **First also: qualify the decoder on original bytes.** The case study's builder turns a programme into bytes; the decoder must return that programme from them, instruction for instruction, for every original programme, with a frozen expectation before it is first run. **Done on 2026-12-19:** [rom_image.py](rom_image.py) packs and unpacks a programme as the driver's three lines read it, lays 64 programmes into an image, reads the upper half of a 32,768-byte file, decodes a page under either convention, and lists an archive's entries. Its vectors are worked out from those lines; the first run of its self-test found one of them wrong and it was corrected before the file was committed.
3. **List the archive's directory, extracting nothing.** Member names, sizes and CRC-32 values are read from the central directory by this repository's own code, in a bounded private directory. `list_archive` and `identified` in [rom_image.py](rom_image.py) do this; they are tested on an archive built here and have never been run on one from outside.
4. **Identify the members** by size and CRC-32, as in section 4. Stop if the microcode is not there or is not the named image.
5. **Extract one member.** Record its digests and byte count before anything else is done with it.
6. **Settle the pairing** (U1) under both conventions against the structural tests, and record which passes and which fails. The tests are those of [execution-models.md](execution-models.md): which pages are silent under a convention, which keep a memory of the input, whether the sixty-fourth programme is silence and the others are effects. The author of the driver states that the hardware pairs as the driver's loop does; the image would test that statement.
7. **Decode and analyze statically**, per programme: deltas, their sum over a sample, opcodes per slot, stores, loops and their lengths and gains, the cells read at the output slots. No code of the device is executed: neither in the model nor in an emulator. That is a separate authorization.
8. **Report aggregates.** Per programme a structure class and counts; across programmes the ranges of loop count, length and gain.

Ghidra is not a tool for this: the [review](../ghidra-review.md) found no processor module for the microcode and none for any DSP or microprogram in the register. The controller's firmware would be a study for Ghidra's 8051 module, or for a decoder written here, once either is qualified; it is not proposed now.

## 8. What would stop the study

- The directory does not hold the named image, or holds it under another checksum.
- Neither pairing passes the structural tests of U1.
- A programme decodes to something the model has no account for: an opcode at the input slot that blocks the input, a bus conflict, a sample whose deltas do not sum to a constant.
- The owner withdraws the authorization, or sets a narrower publication limit than section 9 assumes.

## 9. Authorization to be resolved before anything is acquired

Each is the owner's to decide, each on its own. The agent makes no judgement of law. A word on each, in this form, is
what the study waits for:

| # | Point | What is asked | An answer that lets the study start | An answer that stops or narrows it |
|---|---|---|---|---|
| 1 | Rights | On what basis may the image be downloaded and examined: a permission, an exception for private study that applies where the owner is, or none? | a stated basis, in the owner's words | "none": the study does not start; the case study from documentation stands |
| 2 | The source | Which host may the archive be taken from? | a host the owner names | no host: nothing is downloaded |
| 3 | Scope | Is it the static decode of the microcode image only? | "static decode only": the controller's firmware stays closed and nothing is run | wider (the controller, or running the image in the model or an emulator): needs its own words, and the storage budget may change |
| 4 | Publication | May aggregate counts and ranges go into Git, and nothing else? | "aggregates, and nothing else": each report is shown before it is committed | a narrower limit, or none: findings stay in the private record |
| 5 | The private record | Is the listing kept or destroyed after the study, and who may read it meanwhile? | "keep" or "destroy", and who | undecided: the record is kept, unread, until decided |
| 6 | Redistribution and use | Is it confirmed that nothing derived from the image goes into a product, a model presented as the device, or to a third party? | "confirmed" | anything else ends the study |
| 7 | The model's terms | Is the analysis to run on GLM 5.4, stating its purpose as research on a firmware image under the owner's authorization? | "yes" | "no": say which model, and why |

Points 1 to 3 decide whether, from where, and what may be acquired; points 4 to 7 decide what may be done with it
and said about it. All seven are asked before anything is acquired, as the sequence in section 11 has it. The
method and its tools are ready; what is not done needs an image.

1. **Rights.** The firmware is a manufacturer's work. What is the basis for downloading and examining it: a permission, an exception for private study that applies where the owner is, or none? If none, the study does not start, and the case study from documentation stands.
2. **The source.** Is the host of the archive one the owner will take a file from? The file is untrusted from the moment it arrives: it is opened only by this repository's own code, in its own empty directory, and nothing in it is run.
3. **Scope.** Static decode of the microcode image only. The controller's firmware is identified and left closed. Running the image in the F01 model or in an emulator is outside this proposal and needs its own word.
4. **Publication.** Nothing derived from the image goes into Git except aggregate counts and ranges, and only those the owner approves. No listing, no per-programme table, no constants.
5. **The private record.** Whether the listing and the extracted member are kept after the study, or destroyed, and who may read them meanwhile.
6. **Redistribution and use.** None: not into a product, not into a model that is presented as the device, not to a third party.
7. **The model's terms.** The session that does the analysis runs on GLM 5.4, by the owner's decision, and states its purpose accurately: research on a firmware image under the owner's authorization.

### The owner's limits, stated on 2026-12-19

On 2026-12-19 the owner set the shape a future study of third-party firmware is to have. They are recorded here as
**limits on a study that does not yet have authorization to begin**. They are not that authorization: the rights basis
and the authorized source are still to be established, separately, before an image is acquired. Nothing has been
acquired.

1. **Scope.** Public technical documentation, appropriately licensed source material and original synthetic
   fixtures, for now. A binary study is kept apart from the qualification of the two skills, and neither waits on it.
2. **If a study is authorized, it is limited to:**
   - a specifically authorized image, and its source;
   - static examination of the DSP microcode only;
   - no examination of unrelated controller firmware;
   - no proprietary binary-derived artifacts in Git;
   - private records with defined retention and access rules;
   - no redistribution, and no incorporation of proprietary material into any product;
   - a transparent research purpose, and compliance with the model service's applicable policies.
3. **Not to be read as permission to acquire.** The existence of these limits does not establish that an image may be
   obtained. Section 9's questions stand as they were.

What this changes in the proposal above: section 7's method already limits itself to a static decode of the DSP
microcode and to aggregate counts in Git, and section 9 asks for the rights and the source to be resolved first. The
limits confirm both, add retention and access rules for the private record, and make explicit what was implied: that
the controller's firmware is not opened even when it is in the same archive. The expected value of the study to the
skills is unchanged, and it is not a step of their qualification: Q-4 waits on it, and Q-1 to Q-3 do not.

## 10. Storage budget

| Item | Size | Where |
|---|---|---|
| the archive | under 1 MB; two ROM images and whatever else the archive holds | downloaded once, into its own empty private directory |
| the extracted member | 16,384 or 32,768 bytes | beside it |
| the decode and the analysis | under 1 MB as text | private record, outside Git |
| in Git | aggregate counts and ranges, under 100 KB, if approved | the repository |

Total outside Git: under 5 MB. The limits approved for the DSP study (25 MB per download, 250 MB outside Git) would cover it; they were not given as a standing authority, so this is asked for again.

## 11. Sequence

Authorization (section 9) → the two preparations without firmware (section 7, steps 1 and 2) → directory listing → identification → one extraction with digests → the pairing → static decode → aggregate report → the owner's decision on the private record.
