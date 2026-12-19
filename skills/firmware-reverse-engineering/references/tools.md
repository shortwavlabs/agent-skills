# Tools and compatibility

Status as observed on 2026-12-18. **No third-party disassembler or emulator was installed or run.** "Listed" means read
from a pinned source file or from package metadata; "assumed" means a build for this machine exists but was not tried.
What is verified on this machine is the standard-library workflow: an assembler, interpreters, a decoder and an
emulator written for original fixtures.

## Environment, observed

macOS 26.6.2 on arm64. Python 3.15.2 and 3.9.6; Apple clang 21.0.0; GCC 16.2.0; Apple's objdump targets aarch64 and
arm only. The repository's own Python ran on both interpreters, also with optimisations on.

## Packages, from Homebrew metadata on that date

| Package | Version listed | Build for arm64 macOS | Status |
|---|---|---|---|
| Ghidra | 12.2 | a bottle is listed for arm64_tahoe and arm64_sequoia; the official release ships native binaries for Windows and Linux only, and on macOS they are built on the machine | assumed to run; not installed, not tried. Needs JDK 25 |
| Rizin | 0.9.1 | a bottle is listed | assumed; not tried |
| radare2 | 6.2.6 | a bottle is listed | assumed; not tried |
| binutils | 2.47 | built for all targets | assumed; not tried |
| Capstone | 5.0.9 | a bottle is listed | assumed; not tried |
| SDCC | 4.6.0 | bottles are listed, for macOS Sequoia and Tahoe among others | not verified beyond the listing |

Do not install a large dependency or a commercial tool without approval. If one is approved, qualify it on original
known-answer vectors for the exact processor variant before trusting a decode, and move its row from assumed to
verified with the date and the vectors used.

## Assemblers, simulators and a commercial tool

Read from the projects' own pages on that date. None was installed or run.

| Tool | What its source lists | Status |
|---|---|---|
| SDCC 4.6.0, GPL: a compiler, the `sdas` assembler and linker from ASXXXX, the `ucsim` simulator | Compiler targets: Intel MCS-51 (8031 to 8052), DS80C390 variants, HC08 and S08, Z80, Z180, eZ80, Rabbit, R800, SM83, TLCS-90, Padauk, STM8, 6502. No 68000, H8, TMS320 or DSP56xxx. The processors `ucsim` simulates were not looked up | assumed; not tried |
| binutils 2.47: `as`, `ld`, `objdump` | all targets, by the formula | assumed; not tried |
| MAME at `296d447`: a machine emulator by driver, and `unidasm` | the processors in the table below | assumed; not tried |
| Binary Ninja (Vector 35); editions by licence: free, non-commercial, commercial | macOS 15 and 26 on x64 and arm64; Python 3.10 or above; "varying levels of support" for processors, by edition. At `db546d3b1b80444dbc048c9cf150caa7e55a2f85` its public API repository holds processor modules for arm64, armv7, mips, msp430, powerpc, riscv and x86, none for a family in the table below. Its other repositories were not looked at | not evaluated: an installer and a licence need the owner's approval |

A simulator executes an instruction set as its author understood it. Until it has been checked against the manual on
original vectors, its trace is evidence about the simulator, not about a programme.

## Processor support, read at pinned revisions

A name in a supported-target list is a claim by the tool's authors. "Not checked" means this study did not look;
"not found" means the directory was listed and no decoder file named for it.

| Processor family | Ghidra 12.2 | binutils 2.47 | `libasm` at `ce9ae2c` | DSP56300 toolkit at `f1b9fcd` | Rizin 0.9.1 | radare2 6.2.6 | Capstone at `next` | MAME unidasm at `296d447` |
|---|---|---|---|---|---|---|---|---|
| Motorola 68000 family | listed, with CPU32 | m68k | mc68000, 68000 to 68040; CPU32 not named | no | m68k | m68k | M68K, M680X | m68000 to m68040, fscpu32 |
| 8051 family | listed | not found | i8051, and the 8048 family | no | 8051 | 8051 | not found | i8051, i8052, i80c52, sab80515 |
| Z80 | listed, with z180 | z80 | z80, z8000 | no | no file at four probed paths | z80 | not found | z80 |
| Hitachi H8 | not listed | not checked | not checked | no | h8300 | h8300 | not checked | h8, h8h, h8s2000, h8s2600 |
| TI TMS320 | not listed | tic30, tic4x, tic54x, tic6x | tms32010 and 32015, 32020, 320C25, 320C26, 320C20x, 320C30 to C32, 320C5x | no | tms320, which is C55x | c55x, c55x plus, gnu | TMS320C64x only | tms320c1x, c3x, c5x |
| DSP56xxx | not listed | not found | not found | disasm | not listed | not listed | not found | dsp56000, dsp56156, dsp563xx |
| Ensoniq ES5510 | not listed | not found | not found | no | not listed | not listed | not found | es5510, es5510gpr |
| Ensoniq ES5505, ES5506 | not listed | not checked | not checked | no | not checked | not checked | not checked | not listed |
| Fujitsu F2MC-16 | not checked | not checked | not checked | no | not checked | not checked | not checked | f2mc16 |
| Custom microcode of discrete logic | none | none | none | none | none | none | none | none |

A listed decoder is not a qualified one. Before relying on one for a study, check its revision against the processor
manual and test endianness, word packing, accumulator forms, parallel moves and delay addressing on original vectors.

## Ghidra, as the first general-purpose tool

Read at `Ghidra_12.2_build` on 2026-12-18; nothing installed or run. Its installation is deferred by the owner.
The full review, with sizes, dependencies, security notes, a storage proposal and a five-stage qualification plan, is
in `evals/firmware-reverse-engineering/ghidra-review.md`; the candidates that were read instead are below.

- **What support means there.** Ghidra knows a processor when a processor module exists for it: a SLEIGH
  specification of the instruction set, compiled, with a processor and a compiler specification. SLEIGH is "a
  language for describing the instruction sets of general purpose microprocessors". An instruction set is supported
  exactly as far as a specification of it exists and is right. **A custom DSP microinstruction format is not
  covered by any general capability**: it runs in Ghidra only through a module written for it, which is a decoder
  of this repository's own and is qualified like any other.
- **Of the register's processors**, 12.2 lists language definitions for the 8051 family (`8051:BE:16:default`),
  the Z80 family (`z80:LE:16:default`, `z8401x`, `z180`, `z182`) and the 68000 family (`68000:BE:32:default`,
  `MC68020`, `MC68030`, `CPU32`, `Coldfire`). It lists nothing for TMS320, DSP56xxx, the ES5510 or any custom
  microprogram. Ghidra is therefore a tool for the control firmware of a device, not for its audio-processing
  programme.
- **Three cautions on a language definition.** The default 68000 language decodes with the 68040 specification, so
  a word that a base 68000 does not execute decodes as something valid and nothing flags it. The variant has to be
  chosen for the exact part from the manual. And 12.2's own change log records corrections inside listed modules in
  that release alone.
- **On macOS arm64** the project lists the platform as supported with user-built native binaries, the decompiler
  among them; the build takes Gradle 9.1 or its wrapper, which needs the network, and Xcode's tools. Homebrew lists
  a prebuilt bottle of its `ghidra` formula, which depends on `openjdk@25`. A JDK on the `PATH` or in `JAVA_HOME`
  is enough; no administrator privilege is needed, at installation or for the JDK.
- **Qualify it in stages**: the platform, with the decompiler exercised on an original binary; then known-answer
  vectors per family, 8051 first, frozen before the first run, compared by a scorer that classifies each
  difference; then against the decoder written here, which must agree with it on the vectors and on any real
  image. A row above moves from assumed to verified only with the date and the vectors.

## Lightweight candidates

The general-purpose tools have little of the register's set. Two source-only projects have most of it, and one
emulator has all but the custom microcode. `evals/firmware-reverse-engineering/tool-qualification.md` has the
sizes, licences, decoder files, fixtures and history. One of them has been built and run; the rest have not.

| Need | Candidate | Why it comes first | Fixtures it ships |
|---|---|---|---|
| 8051, TMS32010, Z80, 68000: an assembler and a decoder for each | `libasm` at `ce9ae2c`, Apache-2.0, C++14, "Linux, macOS" and embedded hosts | four of the priority families in one source tree; **built, and qualified on the TMS32010 alone** | a test file per decoder, `make test`; not run |
| DSP56300 | the Rust toolkit at `f1b9fcd`, MIT | its disassembler was round-tripped against Motorola's assembler over the whole encoding space; its emulator against a simulator and a processor | disassembler tests; emulator goldens |
| ES5510, and the widest coverage at once | MAME's `unidasm` at `296d447` | the only public ES5510 decoder, new in November 2026 | none for decoder output; the Homebrew formula installs the emulator only |

Three findings from the files: Capstone has no Z80 decoder; the TMS320 decoders of radare2 and Rizin are for the
C55x, not the TMS32010; binutils has the TMS320C3x, C4x, C54x and C6x and no C1x. Building any of the others is
an installation: it waits for the owner's word, in a private directory, and the decoder is still qualified on vectors
from the manual before a decode is trusted.

### `libasm` on the TMS32010: verified, and not

Built at `ce9ae2cd` in a private directory on macOS arm64, on 2026-12-19, and run against vectors composed from
Table 3 of Texas Instruments' datasheet SPRS009C and against each of the 65,536 words. **No other architecture of
the tool was exercised**: its 68000, Z80 and 8051 decoders are listed, not verified.

| Verified | Found not to hold |
|---|---|
| 70 of 71 vectors encode to the datasheet's words | `SST` with a direct address is refused by the assembler, though the table gives it a 7-bit address like every other memory instruction |
| a word is two bytes, least significant first, at twice its word address | the disassembler prints SST's direct words with the address offset by 128, flags 112 of the 128 as its own overflow, and they are lost on reassembly |
| those 70 give their words again through disassembly and assembly | 119 of the 128 indirect codes of each instruction are "Unknown instruction" and dropped |
| none of the 31,431 words outside the table is named as an instruction | `SACH` with a shift other than 0, 1 or 4, and `LDPK` above 1, are not named |
| an unknown mnemonic is refused, with no output file | a round trip of a whole image loses words, and every later instruction moves to a lower address |
| | the disassembler exits 0 whatever it reports |

How to use it, then:

1. **Never take its disassembly as a listing.** Each dropped word is in the text as two comment lines, an error and
   `* <address> : <word>`. Put them back, by a program, before anything is read from an address.
2. **Check the assembler's exit status, never the disassembler's.**
3. **Decode by hand** any word that uses `SST` with a direct address or an indirect form, from the TMS320C1x User's
   Guide, until a decoder written from that guide is qualified. The datasheet does not give the indirect field's
   layout.
4. **The ranges the assembler accepts are the tool's own**: `LDPK` 0 and 1, `MPYK` -4096 to 4095, `SACH` shifts 0, 1
   and 4. The datasheet gives widths, and the output shifter's "0, 1 or 4" in prose. The rest is not verified.

## Machine drivers in MAME at `296d447`

A driver was read for: Alesis MIDIverb and MIDIFEX; Access Virus; Boss SE-70 and SX-700; Sony DPS-D7 and DPS-V55;
Ensoniq ASR and other Ensoniq machines; Roland DEP-5. A driver is a secondary source about a machine, sometimes written
from secondary material; a skeleton driver is not an accurate emulator.

No driver: Eventide H3000; Lexicon PCM 70 and PCM 80; Ensoniq DP/2 and DP/4; Nord Modular; Yamaha SPX90; Korg A2;
E-mu SP-1200; DigiTech Studio Quad.

## What follows for a study

For a processor with no listed decoder, write one from the manufacturer's documentation and qualify it as
[qualification](qualification.md) says; a synthetic instruction set first, the real one only with vectors from the
manual. For one with a listed decoder, still write the vectors: the cost is an afternoon and a wrong decode costs the
study. On the TMS32010 that afternoon found that a listed tool drops words. On macOS arm64, treat every package above
as unverified until it has been run on the machine where it will be used; `libasm` is the one that has been.
