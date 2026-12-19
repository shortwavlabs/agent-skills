# Ghidra as the first general-purpose tool: reviewed before any installation

2026-12-18. From public sources only: the project's own files at a pinned tag, its release record, package metadata and the advisories it publishes ([S14](sources.tsv)), kept as private records with digests. **Nothing was installed or run.** No Ghidra distribution was downloaded. No firmware was touched.

"Verified" below means read from a source at a pinned revision. "Assumed" means not tried. The question is the owner's: whether Ghidra's actual processor support meets this research's requirements, and what it would cost to find out.

## Verdict

- **For control firmware, yes.** Three of the processor kinds in the [register](README.md) have a processor module in Ghidra 12.2: the 8051 family (the 80C31 of the MIDIverb; the controllers of the Access Virus), the Z80 family (the control processors of the Lexicon PCM 70) and the 68000 family, with a CPU32 variant (the 68302 of the Ensoniq ASR-10). Listed, not qualified.
- **For every audio-processing programme in the register, no.** Ghidra 12.2 has 39 entries in its processor directory. None is for the TI TMS32010, the DSP563xx, the Ensoniq ES5510 or ESP, or any custom microprogram: those of the MIDIverb, the PCM 70 and the Roland DEP-5. Ghidra has no general capability that covers a custom DSP microinstruction format. Such a format runs in Ghidra only if a processor module is written for it, in SLEIGH, and that module is our own decoder, with our own proof.
- **On macOS arm64 it is supported, with a condition.** The project lists "macOS ARM 64-bit" among the platforms it supports **with user-built native binaries**; the official release ships natives for Windows and Linux only, and the decompiler is one of them. Homebrew lists a prebuilt bottle of its `ghidra` formula for this machine's macOS. Not run here.
- **Size and dependencies.** One 570 MB zip for all platforms, at least 1 GB installed, and JDK 25, without which it does not start.

## 1. What "processor support" means in Ghidra

Ghidra disassembles, decompiles and scripts, in a window or headless. It knows a processor when a **processor module** exists for it: a directory under `Ghidra/Processors/` holding a compiled SLEIGH specification of the instruction set, a processor specification, compiler specifications and an index into the processor manual. A language definition in that module names the variant by an id such as `8051:BE:16:default`.

SLEIGH is "a language for describing the instruction sets of general purpose microprocessors". A specification does two things: it decodes bits into assembly text, and it translates each instruction into p-code, the semantics the decompiler needs. So the honest statement of support is this: **an instruction set is supported to the extent that a specification of it exists and is right; nothing else is supported, and a decoder written by someone else does not become Ghidra's by being run next to it.** A custom microinstruction format is a new specification or nothing.

## 2. Version, size and dependencies

| Item | As the source states it | Source |
|---|---|---|
| Release | Ghidra 12.2, tag `Ghidra_12.2_build`, commit `8ca9077040cc43cd790babcfccf19475622a3e9a`, published 2026-10-22 | release record |
| Distribution | one file for every platform: `ghidra_12.2_PUBLIC_20261016.zip`, 569,712,708 bytes; SHA-256 `2c2cd776…be67` in the release notes | release record |
| Minimum | 4 GB RAM; 1 GB of storage for the installed binaries; macOS 10.13 or later | Getting Started |
| Java | JDK 25, 64-bit; "Ghidra 12.2 requires, at minimum, JDK 25 to run". On the `PATH` or named by `JAVA_HOME`. LTS builds named: Adoptium Temurin, Amazon Corretto | README; Getting Started; What's New |
| JDK package | Temurin 25.0.5.1+2 LTS for macOS aarch64: 136.5 MB as a tarball, 137.0 MB as an installer package | Adoptium's API |
| Python | 3.9 to 3.15 for PyGhidra; 3.7 to 3.14 for the debugger. Not needed to disassemble headless | Getting Started |
| Native binaries | the release includes them for Windows x86-64, Windows ARM64 by x86 emulation, and Linux x86-64. Supported **with user-built** natives: macOS x86-64, macOS ARM 64-bit, Linux ARM 64-bit, FreeBSD, OpenBSD | Getting Started |
| Building them | a JDK, Gradle 9.1.0 or later (or the supplied Gradle wrapper, with an Internet connection) and Xcode or its Command Line Tools; `gradle buildNatives` | Getting Started |
| Homebrew | formula `ghidra` 12.2: depends on `openjdk@25`; built with `gradle` and `python@3.15`; bottles for `arm64_golden_gate`, `arm64_tahoe`, `arm64_sequoia`, `arm64_linux`, `x86_64_linux`; licence Apache-2.0 | formulae.brew.sh |
| `openjdk@25` | 25.0.5.1; depends on freetype, giflib, harfbuzz, jpeg-turbo, libpng and little-cms2 | formulae.brew.sh |
| Installing | extract in place: no installer, no administrator privilege, nothing registered with the system; removal is deleting the directory. Temporary and cache files go to standard folders outside it | Getting Started |

The size of the extracted distribution is not known without the download. The 1 GB is the project's minimum, not a measurement.

## 3. macOS arm64

| | |
|---|---|
| Verified, from the documentation at the tag | macOS is a supported platform. macOS ARM 64-bit is supported with user-built native binaries. The decompiler is a native component. macOS Gatekeeper may quarantine the release's pre-built unsigned natives; there are none for macOS |
| Verified, from package metadata | Homebrew lists `ghidra` 12.2 and `openjdk@25` bottles for `arm64_tahoe`, the line of this machine's macOS 26.6.2. Adoptium lists a JDK 25 LTS build for macOS aarch64 |
| Observed on this machine, without installing | macOS 26.6.2, arm64; Xcode is installed; Python 3.15.2 and 3.9.6; no Java runtime (`/usr/bin/java` is the stub that reports none); no Gradle; no Ghidra; 3.1 TiB free on the volume |
| Assumed | that a headless Ghidra 12.2 runs here, from the official zip after building its natives or from the Homebrew bottle |
| Not known | whether the Homebrew bottle contains native components built for this platform; what the Gradle wrapper downloads, and for how long it runs; the sizes of the two Homebrew bottles, which the formula API does not publish |

## 4. Processor support against the register

| Register | Processor | Ghidra 12.2 | Language definitions at the tag |
|---|---|---|---|
| F01 MIDIverb, MIDIFEX | 80C31 controller | **listed** | `8051:BE:16:default`; also 80251, 80390, `mx51` and, new in 12.2, `cip-51` |
| F01 MIDIverb, MIDIFEX | custom microcode: a 2-bit opcode and a 14-bit delta | **none** | |
| F02 Eventide H3000 | TMS32010 | **none** | no TI DSP module of any kind; `TI_MSP430` is another family |
| F03 Lexicon PCM 70 | control processors of the Z80 kind | **listed** | `z80:LE:16:default`, `z8401x:LE:16:default`, `z180:LE:16:default`, `z182:LE:16:default` |
| F03 Lexicon PCM 70 | microprogram of the high-speed processor | **none** | |
| F04 Access Virus B and C | 8051-type controllers | **listed** | as F01 |
| F04 Access Virus B and C | DSP56311, DSP56362 | **none** | |
| F05 Ensoniq ASR-10 | 68302 | **listed** | `68000:BE:32:default`, `MC68020`, `MC68030`, `CPU32` (new in 12.2), `Coldfire` |
| F05 Ensoniq VFX, ASR-10 | ES5505, ES5506, ES5510 | **none** | |
| F06 Ensoniq DP/2, DP/4 | ESP, unidentified | **none** | |
| F16 Roland DEP-5 | MB87126 microprogram | **none** | |

The 39 entries, so that nothing is hidden by this selection: 6502, 68000, 8048, 8051, 8085, AARCH64, ARM, Atmel, BPF, CP1600, CR16, DATA, Dalvik, HCS08, HCS12, Hexagon, JVM, Loongarch, M16C, M8C, MC6800, MCS96, MIPS, NDS32, PA-RISC, PIC, PowerPC, RISCV, Sparc, SuperH, SuperH4, TI_MSP430, Toy, V850, Xtensa, Z80, eBPF, tricore, x86. Two of them describe no real part: DATA, for raw data files, and Toy, a test processor.

**What "listed" does not say.**

1. **A language definition is its authors' claim.** The 12.2 change log records corrections inside listed modules made in that release alone: the semantics of `movem.w` in the 68000 module, the language definition of CIP-51, the disassembly of `BRN` in HCS12 and of banked addressing in PIC-18. A module that was wrong last release is not shown to be right in this one.
2. **The default 68000 language decodes with the 68040 specification.** In a base 68000 image, a word that no 68000 executes may decode as a valid 68020, 68030 or 68040 instruction, and nothing flags it. Which variant fits the 68302 is to be read from Motorola's manual before any decode.
3. **The variant must be chosen for the exact part.** "Of the Z80 kind" does not choose between `z80` and `z180`.
4. **The memory model must fit a ROM image.** The 8051 has a code space, an internal RAM, a register bank and a bit space; whether Ghidra's model of them serves a code-only image is a thing to test, not to assume from `BE:16`.

**Custom DSP microinstruction formats.** Ghidra could be given one: the MIDIverb's instruction is two fields, and a SLEIGH specification of it would be short. That would be a decoder written here, qualified as every decoder in this initiative is, and Ghidra's analysis would add little to four opcodes of which every one moves the data address. For the signal processors with parallel moves and delay addressing, a specification means p-code for each instruction, in a language designed for general-purpose processors. **No such module is proposed.** For those stores the method stays the one the [tools reference](../../skills/firmware-reverse-engineering/references/tools.md) states: a decoder written from the manufacturer's manual and qualified on original vectors.

## 5. Does it meet the research requirement?

Partly, and the part it meets is the smaller one. The register's questions are about audio-processing programmes, and Ghidra 12.2 decodes none of them. Its value here is on the control side, which every first-priority device also has: panel, display, MIDI and preset handling, and whatever loads a programme into a signal processor. As the first general-purpose tool it is the right candidate, **scoped to the 8051, Z80 and 68000 kinds**, and as a second opinion on the decoders written here for those kinds. Two decoders that disagree are a finding about one of them; two that agree on frozen vectors are worth more than either alone.

## 6. Security, as read in the sources

- The README opens with a warning that some Ghidra versions have known vulnerabilities. The 30 most recent advisories were read; more exist. Each of the 30 is recorded as patched in 12.2 or in an earlier release. Most are denial of service on a crafted file: Mach-O, ELF, DEX, tar and zip archives, PEF, minidump, COFF. Others are path traversal and symlink faults in startup cleanup and imports. One critical advisory concerns the debugger's metadata export.
- What follows for this initiative, if Ghidra is installed: 12.2 or later only; raw images imported with a chosen language, never a container format that is not needed; the debugger and the server never started; run as an ordinary user.
- Homebrew's note for `openjdk@25` suggests a symbolic link under `/Library/Java`, created with administrator rights, so that system wrappers find the JDK. It is not needed: the Getting Started document accepts a JDK on the `PATH` or `JAVA_HOME`. This initiative works without administrator rights.
- 12.2 enforces TLS server authentication and keeps a server allow list. Neither bears on offline analysis.

## 7. Storage and downloads, as a proposal

| Item | Size | Status |
|---|---|---|
| Ghidra zip, or the Homebrew bottle | 570 MB as the zip; the bottle's size is not published | above the 25 MB per download approved for the DSP study |
| Ghidra installed | at least 1 GB; about 1.2 GB is an estimate | outside Git |
| JDK 25 | 137 MB downloaded; about 0.3 to 0.4 GB installed is an estimate | outside Git |
| Gradle and its dependencies, on the official-zip route only | not determined | outside Git; network use during the build |
| Homebrew's download cache, on the Homebrew route | the bottles, kept after installation | outside Git |
| Projects | one per analyzed image; small for images of kilobytes to a few megabytes | outside Git |

**Proposed, not authorized: 3 GB outside Git and a download allowance of 600 MB.** In the repository: nothing. No binary, no listing of third-party code, no Ghidra project.

## 8. Qualification plan

Each stage ends with a written result, and a row of the tools reference moves from assumed to verified only with the date and the vectors.

1. **Before installing.** This review; the owner's decision on route, storage and download size.
2. **Platform.** Record the exact versions: Ghidra, its release digest, the JDK vendor and build, the formula revision, macOS, the machine. Verify the distribution's digest before it is extracted. Run headless once on an original binary of a few bytes. Decompile one function, which exercises a native component. Confirm that analysis makes no network connection.
3. **Known-answer vectors, one family at a time, 8051 first.** For each family the register needs: an original test image written from the manufacturer's manual; the expected text, boundary and, for branches, target address of every instruction; and words that the exact part does not execute. All of it committed before the first Ghidra run. A headless script prints Ghidra's listing; a scorer compares it with the expectations and classifies each difference as boundary, mnemonic, operand, target or undetected invalid word. The risk areas are the ones the tools reference names: endianness and word packing on the 68000; on the 8051, page-relative jumps, bit addresses and the overlap of opcodes; on the Z80, the `DD`, `FD`, `ED` prefixes and the opcodes the part treats as non-operations.
4. **Against the decoder written here.** Where both exist, they must agree on the vectors and on any real image. A disagreement is resolved against the manual before either is trusted. An expectation found wrong is recorded as such; it is never corrected in silence.
5. **What Ghidra cannot do, recorded.** Confirm that it offers no language for TMS320, DSP56xxx or ES5510, and write that down as the result of the check.

Pass, for the platform: every step of stage 2 succeeds on this machine. Pass, for a family: every vector decodes with the expected boundary, mnemonic and operands in a canonical form, every branch resolves to its target, and each invalid word is either refused or recorded as an over-permissive decode that the analyst must allow for. A family that fails is reported with its vectors; the failure is not tuned away.

## 9. What the owner is asked to decide

1. **Whether to install Ghidra at all.** It would qualify a decoder for control firmware only.
2. **The route.** Homebrew: a prebuilt bottle for this macOS, with `openjdk@25` and six libraries, and no build on this machine; the release as Homebrew built it. Or the official zip: the digest the project publishes, a Temurin JDK, and a Gradle build of the native components that downloads what it needs. **Recommended: Homebrew for the first qualification**, because it builds least here; the official route if a distribution taken from the project's own release matters more than the build.
3. **Storage and downloads: 3 GB outside Git, 600 MB to download.**
4. **Scope:** the three families above. No SLEIGH module is proposed.
