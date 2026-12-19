# Vintage audio firmware research — candidate register

2026-12-18. **Planning, documentation and original experiments only. No third-party firmware has been acquired, opened, decoded or executed.** Every binary access below is unapproved, and source-specific rights are unresolved.

Two studies exist. [F00](qualification.md) qualifies the method on an original synthetic processor: since amendment D1, nineteen of nineteen fixtures are reproduced on every comparison; against the original frozen file, eighteen of nineteen, the one a defect of the frozen listing. [F01](f01/case-study.md) is the first architectural case study, built from a public emulator's description and original microcode. The [firmware-analysis skill](../../skills/firmware-reverse-engineering/SKILL.md) carries the method; the DSP skill is unchanged. What the two studies support for the DSP skill is in [dsp-opportunities.md](dsp-opportunities.md); the proposed change is on a branch of its own, with its own draft pull request. The session's report, with what was verified and what was not, is [report.md](report.md). [Ghidra](ghidra-review.md), the first general-purpose tool candidate, is reviewed from public sources and not installed.

## Source and selection

The [DBWBP index](https://dbwbp.com/index.php/9-misc/37-synth-eprom-dumps) states its latest update was 2026-04-23 and that listings and verification are incomplete. The earlier inventory holds 1,238 archive entries, not devices: [archive-inventory.csv](../dsp/archive-inventory.csv) for listed filenames and sizes, [devices.tsv](../dsp/devices.tsv) and [sources.tsv](../dsp/sources.tsv) for the architecture evidence of the previous study. This register selects families, not revisions, and lists no download address.

**Rank is a research judgement, not a measured score.** P1: a documented architecture and a distinctive learning opportunity. P2: a useful hypothesis waiting on a primary-source gate. P3: defer as a binary study or use documentation only. What each study may cite is in [sources.tsv](sources.tsv): a manual or an emulator that describes a machine is not proof of what is in an archive.

## P1 — first investigations

### F01 — Alesis MIDIverb and MIDIFEX

| | |
|---|---|
| Architecture | **Documented, secondary:** the MIDIverb driver of the MAME project at a pinned revision, whose author calls it an educational tool based on two videos. An 80C31 controller for panel, display and MIDI; a processor of discrete logic running custom microcode: two-byte instructions of a 2-bit opcode and a 14-bit memory offset delta, 128 per sample at 23,437.5 Hz; a 16-bit accumulator and register; 16384 words of 16-bit delay memory addressed by deltas modulo its size; fixed instruction slots for the converter read and the two converter writes. [The case study](f01/case-study.md) has the table. |
| Processor revisions | One driver for both units; the MIDIFEX is a MIDIverb with a different microcode ROM, by the driver's account. |
| Manufacturer documentation | None obtained. |
| ROM types and probable roles | Controller firmware (U54, a 2764 of 8,192 bytes) and one microcode ROM per unit (U51, 16,384 bytes used) holding sixty-three programmes and a silence programme. The driver records a CRC-32 for each image, by which the members of an archive can be told apart from its directory. No archive has been listed |
| Emulator and disassembler support | A machine driver exists. No disassembler lists the microcode; it is two fields and take a decoder of a few lines, written and qualified on original bytes ([rom_image.py](f01/rom_image.py)). The 80C31 is of the 8051 family, for which Ghidra 12.2 lists a language definition ([review](ghidra-review.md)), not qualified. |
| Audio-processing instructions plausible? | Yes, by design: the microcode ROM is the audio processor's programme. |
| Pipeline | The F01 model and the driver's loop differ in two ways: which word's opcode is in force at a slot, and whether an opcode acts before or after its own delta is added. Six original programmes separate five models of it. The two machines are one under an exact re-encoding, so the case study's numbers are what the driver's machine gives the re-encoded programmes. The author of the driver states that the hardware delays the instruction and its address as the loop has it: REPORTED, since no microcode has been read. [Execution models](f01/execution-models.md) |
| DSP engineering question | What sixty-three programmes do with 125 instructions and 16K words per sample: how delay, coefficients made of halves and decay are allocated, and whether the driver's halving rule and wrap-around are what the microcode needs. |
| Difficulty and benefit | Difficulty low to medium; benefit high for instruction-level resource budgeting. The machine model of F01 is verified against its own frozen predictions and, since 2026-12-19, against the driver's loop under an exact re-encoding; against no hardware. |
| Provenance and authorization | Archive names only: `ALESIS_MIDIVERB1_04-07-1986.zip`, `Alesis MIDIFEX EPROM.zip`. Rights unresolved. Not authorized. |
| Tools and storage | Standard library and the F01 model; under 1 MB. |

### F02 — Eventide H3000

| | |
|---|---|
| Architecture | **Documented, primary:** the manufacturer's service manual names three processors of the TMS32010 family as processing elements. Read in this session: they share the bus in slots, pass work through mailboxes, address delay memory through address registers that increment, and one converter is written asynchronously for pitch shifting. The page attribution is by section title: Processing Elements p. 30, Brain Processor p. 28, Bulk Memory p. 37, Output Section p. 42. |
| Processor revisions | TMS32010 family; exact parts and clocks per unit revision are not recorded here. |
| Manufacturer documentation | Service manual, 62 pages, scanned. Specifications (p. 8) and software revisions (p. 19) not read yet. |
| ROM types and probable roles | Unknown for the archive. By the architecture: a control program, one programme per processing element, and tables. |
| Emulator and disassembler support | No machine driver. Ghidra does not list TMS320; Rizin lists a TMS320 decoder; radare2 lists C55x variants; Capstone only C64x; MAME's unidasm lists tms320c1x, the family of the TMS32010. None qualified. |
| Audio-processing instructions plausible? | Yes: the programme stores of three signal processors. |
| DSP engineering question | Time-domain pitch shifting: splice placement, the asynchronous converter write and latency; and how three fixed-point engines divide a frame. |
| Difficulty and benefit | Medium to high; benefit high. Needs a TMS32010 decoder qualified against its manual. |
| Provenance and authorization | `Eventide_H3000.zip`, `Eventide_H3000SE 2.16 with SV.zip`. Two revisions: correlate with the software revision history. Rights unresolved. Not authorized. |
| Tools and storage | An original TMS32010 decoder or an approved unidasm build. The manual is 7.2 MB; the images are likely a few hundred KB. |

### F03 — Lexicon PCM 70

| | |
|---|---|
| Architecture | **Documented, primary:** the service manual, 107 pages, scanned. Circuit description §4.3: Master Processor p. 4-12, Slave Processor p. 4-16, High Speed Processor p. 4-20; Memory and I/O Maps §4.4 p. 4-21; Writable Control Store §5.3.4 p. 5-7. Read in this session: the high-speed processor runs a 32-bit microprogram in 128 steps of 230 ns with 18 three-bit multiply-accumulates per cycle; its delay memory is addressed by position minus offset; the low 24 bits of each control-store word are writable, and a slave processor loads them. |
| Processor revisions | A master and a slave control processor and a high-speed processor of custom design. |
| Manufacturer documentation | As above. Updates and improvements §9 p. 9-1 not read yet. |
| ROM types and probable roles | Control programs and the initial contents of the writable control store. Which archive member holds the microprogram is unknown. |
| Emulator and disassembler support | No machine driver and no listed decoder for the custom microprogram. The control processors are of the Z80 kind, which Ghidra and MAME's unidasm list. |
| Audio-processing instructions plausible? | Yes, if the archive holds the microprogram of the high-speed processor. |
| DSP engineering question | Delay-memory management by position minus offset; headroom in an array of three-bit multiply-accumulates; what a writable control store allows. |
| Difficulty and benefit | High difficulty; high benefit. |
| Provenance and authorization | `Lexicon_PCM70_V2_0.zip`, `Lexicon_PCM70_V3.zip`: two versions to correlate. Rights unresolved. Not authorized. |
| Tools and storage | The manual is 16.1 MB; a decoder for the microprogram would be written from §4.3.3. |

### F04 — Access Virus B and C

| | |
|---|---|
| Architecture | **Documented, secondary:** a skeleton driver of the MAME project at a pinned revision. Virus B: an 8051-type controller at 12 MHz and a DSP56311. Virus C: an 8051-type controller at 24 MHz and a DSP56362 at 120 MHz. The signal processor has three SRAM parts of about 128 kwords, with program, X and Y spaces mapped to the same memory. **Primary:** the DSP56300 family manual describes 24-bit operands, 56-bit accumulators and separate address generation for X and Y; an excerpt was read. |
| Processor revisions | DSP56311 for the B, DSP56362 for the C; the Virus A uses a DSP56303. |
| Manufacturer documentation | NXP's DSP56300 family manual and the DSP56362 device documentation. |
| ROM types and probable roles | By the driver author's reading of the flash image: banks 0 to 2 hold the controller's program and data, banks 3 to 6 the signal processor's, banks 8 to 14 factory settings. |
| Emulator and disassembler support | No decoder for DSP56xxx is listed in Ghidra, Rizin, radare2 or Capstone; MAME's unidasm lists dsp56000, dsp56156 and dsp563xx. A skeleton driver exists. None qualified. |
| Audio-processing instructions plausible? | Yes: banks 3 to 6. |
| DSP engineering question | Fixed-point filter and oscillator kernels on a general-purpose signal processor: parallel moves, multiply-accumulate, addressing, precision and timing. |
| Difficulty and benefit | Medium difficulty; benefit medium to high. The nearest to a modern DSP in the register. |
| Provenance and authorization | `Access Virus B (am29f040b_4v9).zip`, `Access Virus C (am29f040b_5v5).zip`. Rights unresolved. Not authorized. |
| Tools and storage | A DSP56300 decoder written from the family manual; 512 KB per image by the flash part number. |

### F05 — Ensoniq VFX and ASR-10

| | |
|---|---|
| Architecture | **Documented, secondary:** two pinned drivers. The VFX, VFX-SD, EPS, SD-1 and SQ-1 use an ES5505 for voices and an ES5510 for effects, with the effects processor's registers in the memory map. The ASR-10 uses a 68302, an ES5506 and an ES5510. |
| Processor revisions | ES5510 in both; an ES5511 in the ASR-X. |
| Manufacturer documentation | None obtained for the ES5510. |
| ROM types and probable roles | The operating-system ROM of the main processor. Whether it holds the effects processor's programme, and loads it, is not established by these sources. |
| Emulator and disassembler support | MAME's unidasm lists es5510 and es5510gpr; the ES5505 and ES5506 are not listed there. No driver emulates them accurately. None qualified. |
| Audio-processing instructions plausible? | Only if the host loads the effects programme from the system ROM: unknown. |
| DSP engineering question | Host loading of a programmable effects processor; accumulation and delay-store semantics of the ES5510. |
| Difficulty and benefit | Medium to high difficulty; benefit medium. May become documentation-only. |
| Provenance and authorization | `Ensoniq_VFX_OS_ROM_v2.30.zip`, `Ensoniq ASR-10 (v1.5b) Firmware [verified checksums].zip`. Rights unresolved. Not authorized. |
| Tools and storage | An ES5510 decoder from documentation; an ES5510 manual has to be found first. |

### F06 — Ensoniq DP/2 and DP/4

| | |
|---|---|
| Architecture | **Documented, primary, for the DP/4+ only:** its reference manual, 199 pages with a text layer. Four ENSONIQ Signal Processor (ESP) chips with 16-bit converters; a new algorithm is loaded into the chips when a preset is selected (p. 30); the Pitch Shift 2U algorithm "has incorporated one ESP chip for zero crossing (pitch) detection for splice synchronization", with a detection range of 55 to 555 Hz. |
| Processor revisions | The manual is for the DP/4+. Do not carry its statements to the DP/4 and DP/2 without their own manuals. |
| Manufacturer documentation | The DP/4+ reference manual. |
| ROM types and probable roles | Unknown; the firmware would hold the algorithms loaded into the chips. |
| Emulator and disassembler support | None specific. The manual does not identify the ESP by part number; unidasm lists the ES5510 only. |
| Audio-processing instructions plausible? | Yes, if the archive holds the firmware that loads the algorithms. |
| DSP engineering question | Giving a whole processor to zero-crossing detection for splicing; four parallel effects and their routing. |
| Difficulty and benefit | Medium difficulty; benefit medium. |
| Provenance and authorization | `Ensoniq DP2 EPROM Firmware (v1.00).zip`, `Ensoniq DP4 EPROM Firmware (v1.15).zip`. Rights unresolved. Not authorized. |
| Tools and storage | Unknown until the ESP is identified. |

### F15 — Nord Modular

No statement about this hardware is recorded in this register. The earlier lookup found no machine driver in MAME and no primary document was read. Whether the listed firmware contains a signal processor's programme or only host and control code is unknown. It stays in P2 below until a document is read.

## P2 — high value, documentation gate first

| ID | Device and exact example archive filename | Current evidence | Engineering hypothesis worth testing | Required next step |
|---|---|---|---|---|
| F07 | Eventide H949 — `Eventide_H949 Roms.zip` | Manufacturer retrospective describes glitch reduction and small pitch shifts; no ROM role established. | Pitch splicing and crossfade strategies; pitch error and splice energy. | Seek original manual or patents on the method. |
| F08 | Yamaha SPX90 — `Yamaha_SPX90_ROM_V1.1_XB410B0_IC151_TMM24256AP.zip` | Filename only. | Gated and nonlinear reverb, modulation, under memory limits. | Identify the processor and whether its programme is external. |
| F09 | Lexicon PCM 80 — `Lexicon_PCM80_v1.00.zip`, `Lexicon_PCM80_v1.10.zip` | Manufacturer documentation index only. | Modulated reverb; gain and decay coupling. | Read the service architecture; do not assume the PCM 70 applies. |
| F10 | Sony DPS-series — `sony_dps-v77.zip`, `sony_dps-d7.zip`, `sony_dps-v55.zip` | Skeleton drivers for the D7 and V55 with no hardware notes. | Multi-effect scheduling and diffusion. | Locate service documents and the programme store. |
| F11 | Boss SE-70 — `Boss SE-70 v1.01 (27C4001).rar` | A skeleton driver with no hardware notes. | Control-rate updates against audio processing. | Confirm processor programmability and EPROM contents. |
| F12 | DigiTech Studio Quad — `digitech_studio_quad_v101.zip` | Filename only. | Multi-path allocation, processing order, worst-case cost. | Identify the processor family and ROM role. |
| F13 | Korg A2 — `korg_a2.zip` | Filename only. | Multi-effect processing; parameter smoothing. | Find service documentation and a distinctive question. |
| F14 | E-mu SP-1200 — `E-mu SP1200 OS Firmware ROM.zip` | Filename only; no claim that the OS implements playback. | Sample-rate conversion, quantization, interpolation, bandwidth. | Establish playback hardware; use public specifications, not factory data. |
| F15 | Nord Modular — `NORD-MODULAR-RACK-VER-3.03.BIN.zip` | See above. | Graph scheduling, multirate signals, resource accounting. | Read the published architecture before any binary question. |

## P3 — negative controls and architecture-only research

| ID | Device and exact example archive filename | Why defer binary analysis | Useful alternate question |
|---|---|---|---|
| F16 | Roland DEP-5 — `Roland - DEP-5 - ROM -  V1.6.zip` | **Documented, secondary:** a pinned driver describes a 12 MHz controller, an I/O gate array, a chorus chip and an MB87126 reverb processor that runs 160 steps of a 35-bit word in each 32 kHz frame. The reverb programme is inside that chip; the listed EPROM holds the controller's code. | An excellent negative control for intake. A second microprogrammed machine, next to F01, for study from documentation alone. |
| F17 | Yamaha DX7 — `DX7-V1-8.zip`, `yamaha_dx7_(original_maskrom).zip` | FM tone generation is in dedicated VLSI; the ROM role is not established. | Phase accumulation, envelope timing and fixed-point FM through independent experiments. |
| F18 | E-mu SP-12 — `E-mu SP12 Factory Sound ROMs.zip`, `SP12_IC62_from_PAL12H6.zip` | Sample ROM and programmable logic. | Documented timing and playback with self-authored stimuli. Do not acquire or reuse factory samples. |

## Proposals, each waiting for the owner

No binary is examined until the owner approves one specific study. Each proposal states the question, the member, the expected size, the limits on publication, and the tool.

| Candidate | Question | Member and size | What would stay private | Tool |
|---|---|---|---|---|
| F01 | How do the sixty-three programmes spend 128 instructions and 16,384 words: loops, lengths, gains, and one input made two outputs? | The microcode ROM of one unit (U51): 16,384 bytes expected, identified by size and CRC-32 from the archive's directory before any extraction. The controller's firmware is identified and left closed. [Proposal](f01/proposal.md) | Every listing, trace and extracted constant; only counts, structure classes and ranges would be published, and only as the owner approves | The F01 decoder and model, qualified first: the model under the driver's pipeline, the decoder on original bytes |
| F02 | Where does a pitch-shifting programme place its splices? | The programme ROM of one processing element; size unknown | As above | A TMS32010 decoder qualified on original vectors |
| F04 | What do the signal processor's banks contain: filter and oscillator kernels? | Banks 3 to 6 of one 512 KB flash | As above | A DSP56300 decoder from the family manual |

Proposals for F03, F05 and F06 wait on a document that establishes which member holds the programme. None is made for P2 or P3.

One proposal takes no archive at all. [Ghidra, reviewed without installing it](ghidra-review.md): Ghidra 12.2 lists language definitions for the 8051, Z80 and 68000 kinds of the register and for none of its signal processors or microprograms; it needs JDK 25, 570 MB to download and at least 1 GB installed; on macOS arm64 the official release needs native components built on the machine, and Homebrew lists a prebuilt bottle. The review proposes 3 GB of storage, 600 MB of downloads and a qualification in five stages, and asks the owner to decide. The owner has deferred that installation.

With Ghidra deferred, [the lightweight candidates were read without installing anything](tool-qualification.md): two source-only projects cover most of the register's processors, `libasm` (8051, TMS32010 and its family, Z80, 68000; Apache-2.0; a test file per decoder) and the DSP56300 toolkit in Rust (a disassembler round-tripped against Motorola's assembler over the whole encoding space; MIT). The ES5510 has one public decoder, MAME's, which Homebrew does not install as a tool. Sizes are compressed bottles read from registry headers, coverage is decoder files at pinned revisions, and nothing was built or run. Building one is proposed, with its budget, and waits for the owner's word.

## Sources examined for this register

Before this session, for the ranking of P2 and P3:

- R1: [Eventide H3000 documentation](https://www.eventideaudio.com/rackmount/h3000/) and the service manual, p. 17, processor names.
- R3: [NXP DSP56362 documentation index](https://www.nxp.com/products/DSP56362) and the [DSP56300 Family Manual](https://www.nxp.com/docs/en/reference-manual/DSP56300FM.pdf), core overview excerpt.
- R5: [Eventide H949 retrospective](https://www.eventideaudio.com/plug-ins/h949-harmonizer/), features and history only.
- R6: [Lexicon PCM80 documentation index](https://lexiconpro.com/en-US/products/pcm80), availability only.
- R7: [Yamaha FM history](https://usa.yamaha.com/musical-instruments/keyboards/explore/synth-50th/history/chapter002.html), a retrospective.
- R8: [DX7 hardware notes](https://github.com/google/music-synthesizer-for-android/blob/master/wiki/Dx7Hardware.wiki), secondary and unpinned.

The pinned sources of the earlier study are S2 to S6 of the [DSP source register](../dsp/sources.tsv), reused as prior evidence and not newly verified in full. In this session, with digests and the sections read in [sources.tsv](sources.tsv):

- The MIDIverb, Access Virus, Ensoniq and Roland drivers of the MAME project at commit `296d44749f3d5e111552d823318c9368128d83f5`, and its disassembler table and driver list at the same revision and at master `acc0aff72e78447cbdf8127002b0ba54e7608148`.
- The Eventide H3000 service manual, scanned, S6: contents page read; theory of operation read earlier in the session.
- The Lexicon PCM 70 service manual, scanned, S7: contents page read; circuit description read earlier in the session.
- The Ensoniq DP/4+ reference manual, version 2.0, S8: searched and read in part.
- Package metadata for Ghidra, Rizin, radare2, binutils, Capstone and SDCC, and their processor lists at pinned revisions, S9.
- Late in the session, after a check of the tool matrix against the brief: the requirements page of Binary Ninja and
  the processor-module directory of its public API repository at `db546d3b1b80444dbc048c9cf150caa7e55a2f85`, S10;
  the SDCC home page and its Homebrew formula, S11. Binary Ninja has no processor module for any family of this
  register in that repository; its other repositories were not looked at.
- The discussion of MAME pull request #13283 and three earlier revisions of the MIDIverb driver, for the pipeline of F01: the author's account of the circuit and the lines that choose the opcode and the delta, S15.
- Homebrew formulae and their bottle sizes, and the decoder files, tests and licences of the lightweight tool candidates, S16.
- The coding plan's usage policy, for the terms of the evaluation sessions and the concurrency of each tier, S17.
- Ghidra 12.2 for the tool review: its release record, README, Getting Started, What's New, the SLEIGH overview,
  the language definitions of its 8051, Z80, 68000, DATA and Toy modules and the 30 most recent advisories, at
  tag `Ghidra_12.2_build`; the Homebrew formulas `ghidra` and `openjdk@25`; Adoptium's JDK 25 record, S14.

## Execution order and limits

1. **F00**, done: the method on a known-answer programme.
2. **F01**, done from documentation: the first architecture, and the question of its pipeline answered as far as documentation and original programmes go. A binary study needs the seven authorization points of the proposal above to be answered.
3. **F02**: pitch shifting and multi-processor scheduling, from the service and processor documents.
4. **F03**: microprogrammed delay architecture. **F04**: general-purpose fixed-point arithmetic. **F05** and **F06**: host-loaded programmes, as documented for the specific unit.

Start with documentation, never an entire archive. The limits of 250 MB outside Git, 2 MB in the repository and 25 MB per download were approved for the previous DSP study, not as a new spending authority. Respect the storage guard. No new tool, paid service, device firmware distribution or DSP skill modification is authorized by this register. Transfer knowledge only through independent, reproducible experiments on public sources and a separately reviewed change to the DSP skill. This is not a list of products to recreate.
