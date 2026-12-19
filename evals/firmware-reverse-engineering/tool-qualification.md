# Tool qualification: libasm built and qualified on the TMS32010; the lightweight candidates

Ghidra's installation is deferred by the owner. One tool has been built and run: `libasm` at `ce9ae2cd`, in a private
directory outside Git, on the TMS32010 only, against the instruction table of Texas Instruments' datasheet SPRS009C.
**No other architecture of the tool was exercised.** The rest of this record is a reading made before that build:
sizes are compressed packages read from registries' headers, licences are from formulae or licence files, and
coverage is read from decoders' own source files at pinned revisions. A listed decoder is a claim until it has been
run on vectors worked out from the manufacturer's manual, and a run on one architecture qualifies that one alone.

## Verdict

- **Built within budget.** `cli/asm` and `cli/dis` compiled from the pinned commit on macOS arm64 with the clang and
  make already on the machine, with no warning, in a private directory of 45.6 MB against the 100 MB allowed.
- **What holds on the TMS32010, measured:** 70 of 71 vectors encode to the datasheet's words; a word is two bytes,
  least significant first, at twice its word address; those 70 give their words again through disassembly and
  assembly; none of the 31,431 words outside the table is named as an instruction; an unknown mnemonic is refused and
  no output file is written.
- **What does not hold:**
  1. **SST's direct forms**, 128 words from `7C00` to `7C7F`. The assembler refuses `SST 0` to `127`, which is how
     the table composes them. The disassembler prints them with the address offset by 128 (`7C10` as `sst 90H`) and
     flags 112 of them as its own overflow; on reassembly they are lost.
  2. **Indirect forms.** For each of the 30 instructions with a mode bit, 119 of the 128 indirect codes are reported
     "Unknown instruction" and dropped.
  3. **SACH with a shift other than 0, 1 or 4** (640 words) and **LDPK 2 to 31** (30 words) are not named.
  4. **A round trip of the whole space loses words.** 43,797 of the 65,536 words are written as comments, and after
     the first of them every later instruction stands at a lower address.
  5. **The disassembler exits 0** whatever it reports: an unknown word, its own overflow, a two-word instruction cut
     short at the end of memory.
- **For a study:** a disassembly by this tool is not a listing of the image. Its comment lines hold every dropped word
  with its address. SST's direct forms and the indirect forms need a decoder written from the TMS320C1x User's Guide
  before an image that uses them is read. Whether the tool's restrictions match the device is not in the record: the
  datasheet gives field widths, and one range in prose.

## The build

| | |
|---|---|
| Revision | commit `ce9ae2cd512e37646e784e6af6514cee07edf6dd`, tree `ddec4c5df22692ad900e4276aa83f66f69ec135d`, author date 2026-12-16; the command-line tools report 2.1.1 |
| Verified | the archive of the commit, 13,079,389 bytes, sha256 `f347724ca6b49fe1c8bc7a481857c6e1094d0a64edf26e9b66a173de690ef921`, extracted into a new directory; all 2,051 files equal to the git blob digests of the tree, read from the GitHub API [S19](sources.tsv) |
| Licence | Apache-2.0, from `LICENSE.md` and the header of every source file read |
| Procedure, read before building | the top Makefile's targets are test, gen, cli, pio-run and clean. `cli/Makefile` builds `asm` and `dis` from `cli/`, `src/`, `driver/` and `tracer/` with `-std=c++14 -Wall -O`. `make install` would copy into `~/.local/bin` and was not run. `test/Makefile` has a target per architecture |
| Dependencies | a C++14 compiler and make; only the C and C++ standard library headers |
| Storage | 118.1 MB extracted; `test/autogen`, 102.9 MB in 354 generated files that `make test` does not need, removed: 17.3 MB of source. 45.6 MB in all with the archive and the API records. In Git: the harness and this record |
| Result | `make -C cli cli` exit 0 in 16 s, no warning, no error; `asm` 2,071,904 bytes, `dis` 1,961,104 bytes |
| Platform | macOS arm64 (darwin 25.6.0), Apple clang 21.0.0, GNU Make 3.81. **Verified by building and running on it.** For any other system the README's "Linux, macOS (C++14)" is unverified |
| Not done | the tool's own `make test`, whose fixtures' provenance was not established; `make install`; every other architecture |

## The qualification

The harness is [tools/libasm_qualify.py](tools/libasm_qualify.py), standard library only, with a self-test. Its
known answers are composed from Table 3 of the datasheet, all sixty rows, each read from the PDF's text layer with
its cell positions [S18](sources.tsv); none is taken from the tool's own tests. The harness was committed before
each run; a run's log is named by the commit of the harness that made it. The criteria were written before the first
run and none was moved.

| Criterion | What it asks |
|---|---|
| K-1 | every vector assembles to the table's words, at word addresses in order |
| K-2 | a vector's S-record, disassembled and assembled again, is the same |
| K-3 | each of the 65,536 words, disassembled linearly in chunks of 2048 and assembled again, is at the same address |
| K-4 | a word no row covers is not presented as an instruction of the table |
| K-5 | a mnemonic outside the table is refused, with no output file |
| K-6 | a word is two bytes least significant first at twice its word address; the listing counts words |
| K-7 | each of the 65,536 words alone: a word the table covers is named with the table's mnemonic and assembles back to itself; a word it does not cover is not named as an instruction of the table |

| Run | Harness | What happened |
|---|---|---|
| 1 | `03d1931` | three faults of the harness, not of the tool: listing addresses are hexadecimal and were read as decimal; the whole space was put in one image, beyond the device's 4096 words; one vector, MPYK 8191, was beyond the assembler's signed range |
| 2 | `2fd1124` | `SST 100` refused, and one file for all the vectors hid the rest; the loss of words in K-3 was seen |
| 3 | `2090f69` | stopped on a fault of the harness before any criterion was measured |
| 4 | `85f5e0e` | every criterion measured |
| 5 | `4707521` | the same measurements; the report says what became of each word |

The assembler's syntax was explored by hand before the vectors were frozen, to write them in a form it takes. That
is an exposure: the vectors are the table's, but their wording is the tool's.

## Results, fifth run

| Criterion | Result |
|---|---|
| K-1 | **Fails for one vector.** 70 of 71 give the table's words. `SST 100` is refused: exit 1, no S-record, "Overflow range" |
| K-2 | Holds: 70 of the 70 assembled give their S-record again |
| K-3 | **Fails.** 54,882 of 65,536 words differ after the round trip. 21,728 are named as instructions and 11 more are taken as second words; 43,797 are printed with their word and no mnemonic. The disassembler prints 43,920 errors and exits 0. The reassembled images hold 21,605 words: 134 named words were written as comments and assemble to nothing, 112 of SST and the 11 branch instructions, whose second words in the sweep are not addresses |
| K-4 | Holds. Of the 31,431 words no row covers, none is named |
| K-5 | Holds. `SPM 0`, `LALK 5`, `XYZ 1`: exit 1, "Unknown instruction", no output file |
| K-6 | Holds for the 70 vectors assembled |
| K-7 | **Fails.** 21,728 words are named, every one with its row's mnemonic; 12,377 words of the table are not named; 112 named words assemble back to other words |

The 12,377 words of the table not named:

| Form | Words | Count |
|---|---|---|
| indirect, in each of the 30 instructions with a mode bit | all but nine codes of 128 | 11,707 |
| SACH, direct, shift 2, 3, 5, 6 or 7 | the shift codes the datasheet's prose does not give its output shifter | 640 |
| LDPK 2 to 31 | the page pointer's immediate beyond 1 | 30 |
| SST, direct | 7C00 to 7C7F: named `sst 80H` to `sst 0FFH`; 7C10 to 7C7F do not assemble back | 128 named, 112 lost |

The nine indirect codes named, the same for each instruction, as the seven bits of the address field and in the
tool's words: `00` `*, 0, ar0`; `01` `*, 0, ar1`; `08` `*`; `10` `*-, 0, ar0`; `11` `*-, 0, ar1`; `18` `*-`; `20`
`*+, 0, ar0`; `21` `*+, 0, ar1`; `28` `*+`. No change, decrement and increment, each with a new pointer register or
without. That is the tool's layout of the field. The datasheet names the operations, increment, decrement and a
parallel change of the pointer, and not the bits.

## What the assembler accepts, measured

Each line is the tool's behaviour, found by assembling values one at a time. The datasheet's Table 2 gives each
field a width and no range. Its prose gives one: the accumulator's output shifter shifts by "0, 1 or 4" (page 4).

| Field | Width in the table | Accepted by the tool |
|---|---|---|
| ADD, SUB, LAC: shift S | 4 bits | 0 to 15 |
| SACH: shift X | 3 bits | 0, 1 and 4; the others are "Illegal constant" |
| SACL: shift | none in the table | 0 only |
| LACK: K | 8 bits | 0 to 255 |
| LARK: K | 8 bits | 0 to 255 |
| MPYK: K | 13 bits | -4096 to 4095 |
| LDPK: K | 5 bits | 0 and 1 |
| LARP: K | 1 bit | 0 and 1 |
| IN, OUT: PA | 3 bits | 0 to 7 |
| branch: address | 12 bits | 0 to 4095 |
| direct address, except SST | 7 bits | 0 to 127 |
| SST: direct address | 7 bits | 128 to 143 in the assembler's numbering; `SST 0` to `127` refused |

Which of these the device has is not in the record. The TMS320C1x User's Guide would say.

## Limits of the TMS32010 qualification

- **One architecture, one document.** The 68000, Z80 and 8051 decoders of the same tool are not exercised: no
  manufacturer's manual for them is in the record, so no vector was written.
- **The document is a datasheet.** Its table gives bit patterns; its prose is brief. The layout of the 7-bit indirect
  field is not stated: "the least-significant eight bits of one of the two auxiliary registers", increment,
  decrement and a parallel change of the pointer are (page 6). Which indirect codes the device accepts, and whether
  SST has a restricted direct address: not in the record. **No indirect form is verified**, and the nine the tool
  names are not claimed.
- **LARP and MAR share two words.** The table gives `6880` and `6881` to both; the tool names them LARP, which
  reassembles to the same words.
- **The tool was not run on an image.** Nothing here says how it behaves on a real firmware image, with data mixed
  into code.
- **The harness had five runs.** Four commits corrected faults of the harness; the criteria did not change. The
  record of every run is kept.
- **Same hand.** The vectors, the harness and this record were written in one session, on GLM 5.4. The known
  answers are the datasheet's, read with positions; the reading of sixty rows by one model is the risk.

## Candidates

Sizes are the arm64_tahoe bottle, compressed, read with header-only requests on 2026-12-19. "Deps" are the
formula's runtime dependencies, whose sizes were not read. A bottle for arm64_tahoe is listed for every formula
row: that is a prebuilt package for this machine's system and architecture, assumed to run and not tried.

| Candidate | Size | Licence | Deps | Test fixtures the project ships | macOS arm64 |
|---|---|---|---|---|---|
| MAME 0.289, Homebrew formula | 117.5 MB | GPL-2.0-or-later; individual files carry their own headers, BSD-3-Clause for the two this research has read | 9 | none for decoder output: `tests/` holds the emulator core's tests | bottle listed; not tried |
| binutils 2.47 | 12.3 MB | GPL-2.0-or-later, GPL-3.0-or-later, LGPL | 1 | the gas testsuites, in the source and not in the bottle | bottle listed |
| SDCC 4.6.0 | 21.5 MB | GPL-2.0-or-later for the compiler and simulator, GPL-3.0-or-later for the assembler, Zlib for one tool | 3 | regression tests in the source; not read | bottle listed |
| radare2 6.2.6 | 11.0 MB | LGPL-3.0-only | 1 | none found for these processors at the paths probed | bottle listed |
| Rizin 0.9.1 | 8.1 MB | LGPL-3.0 | 12 | none found at the path probed | bottle listed |
| Capstone 5.0.9 | 3.3 MB | BSD-3-Clause | 1 | a test suite per architecture, not itemised here | bottle listed |
| LLVM 23.1.7 | 421.7 MB | Apache-2.0 with the LLVM exception | 2 | in the source | bottle listed; large, and little of the set |
| z80dasm 1.2.0 | under 0.1 MB | GPL-2.0-or-later | 0 | the formula's test decodes one instruction, `cd 34 12` to `call 01234h` | bottle listed |
| `libasm` at `ce9ae2cd`, source | 13.1 MB compressed; 17.3 MB of source without the generated tests; 45.6 MB built | Apache-2.0, read from `LICENSE.md` | a C++14 compiler and make | `test/test_dis_tms320.cpp` (106 KB), `test_dis_i8051.cpp`, `test_dis_mc68000.cpp`, `test_dis_z80.cpp`, `test_dis_z8000.cpp`, and the assembler tests beside them; `make test` | **built and run**; the TMS32010 alone qualified, above |
| DSP56300 toolkit at `f1b9fcdb`, Rust, source only | repository 1.0 MB | MIT | the Rust toolchain pinned to 1.99.1 | the disassembler's tests in `crates/disasm/tests/`; emulator goldens in `tools/difftest/`, against Motorola's simulator and the MCPX processor | CI builds on macOS 26 for aarch64-apple-darwin; not built |
| `dsp56300/dsp56300` at `f0c3a00c`, source only | repository 31.9 MB | GPL-3.0, read from `LICENSE.md` | CMake and a C++ compiler | `assemblertest.cpp` and the interpreter and JIT unit tests, with a test runner | `build_mac.sh` generates an Xcode project; not built |

This machine has Apple clang 21.0.0, CMake 4.5.1, GNU Make 3.81, cargo and rustc 1.96.0, and no ninja on the path,
observed on 2026-12-19. The Rust toolkit pins 1.99.1: building it as pinned would download a toolchain.

## Coverage, by decoder source

A processor is listed only where a decoder file was found at a pinned revision. "Not found" means the directory was
listed and no file named for it; it is not a statement that the tool cannot be made to decode it.

| Processor | `libasm` `ce9ae2cd` | DSP56300 toolkit `f1b9fcdb` | MAME `296d447` | binutils 2.47 | radare2 master | Rizin dev | Capstone `next` |
|---|---|---|---|---|---|---|---|
| 8051 | `dis_i8051.cpp`; also the 8048 family | no | `mcs51dasm.cpp` | not found | `p/8051` | `arch_8051.c` | not found |
| Z80 family | `dis_z80.cpp`, `dis_z8000.cpp` | no | `z80dasm.cpp`, `z80.lst`, the R800 and Z180 too | `z80-dis.c` | `p/z80` | not found at the path probed | not found |
| 68000 family | `dis_mc68000.cpp`; 68000 to 68040 named in the README; CPU32 not named | no | `m68kdasm.cpp`, `m68000.lst`, fscpu32 | `m68k-dis.c` | `p/m68k_cs`, `p/m68k_gnu` | `arch_m68k.c` | M68K, M680X |
| TMS32010 and 32015 | `dis_tms320.cpp`: **built and qualified on the TMS32010, above**; 32020, 320C25, 320C26, 320C20x, 320C30 to C32, 320C5x also | no | `tms320c1x_dasm.cpp` | not found | not found: `p/tms320` is C55x | `arch_tms320.c` is C55x | TMS320C64x only |
| TMS320C3x, C4x, C54x | 320C30 to C32 | no | `tms320c3x`, `tms320c5x` | `tic30-dis.c`, `tic4x-dis.c`, `tic54x-dis.c`, `tic6x-dis.c` | no | no | no |
| DSP56300 family | no | `crates/disasm` | `dsp56000d.cpp`, `dsp563xxd.cpp` | no | no | no | no |
| ES5510 | no | no | `es5510d.cpp` | no | no | no | no |
| Custom microcode | no | no | no | no | no | no | no |

Three observations from the files rather than the feature lists:

- **Capstone has no Z80 decoder at `next`**, though the earlier review left it unchecked; its 22 architecture
  directories are AArch64, ARC, ARM, Alpha, BPF, EVM, HPPA, LoongArch, M680X, M68K, MOS65XX, MIPS, PowerPC, RISCV,
  SH, Sparc, SystemZ, TMS320C64x, TriCore, WASM, X86, XCore and Xtensa.
- **The TMS320 decoders of radare2 and Rizin are for the C55x**, not the TMS32010 that the register's F02 needs.
- **MAME's ES5510 decoder is recent.** "Ensoniq es5510 ESP disassembler" was committed on 2026-11-18 (#16910) and
  the emulator's opcodes were corrected on 2026-02-18 (#14979). Both precede the pinned revision, which is thirty
  commits behind master as of 2026-12-18. Its header describes the instruction: 48 bits, of which the top 45 are
  used, four 24-bit operand register addresses and an ALU opcode.

## What follows, and what is not proposed

1. **`libasm`**: the TMS32010 is qualified as above. To exercise another of its architectures, a manufacturer's
   manual must first be in the record, and vectors written from it as these were. The TMS320C1x User's Guide would
   settle the indirect field and SST.
2. **The DSP56300 toolkit at `f1b9fcdbd10049aba38ad3a952d2eb2628acfe98`**: deferred by the owner until a DSP56300
   study begins. It needs toolchain 1.99.1, a download whose size was not read. MIT.
3. **The ES5510**: no tool is proposed. There is no ES5510 document in the register; a decoder from a secondary
   source would be a decoder of the emulator's account. If a document is obtained, the decoder is written here
   from it, as `rom_image.py` was. Building MAME for `unidasm` alone is not lightweight and is not proposed.

Not proposed at all: LLVM, for its size and its coverage of the set; the general-purpose tools for processors they
do not have.

## Evidence

All under `firmware-research-sources/tool-sources-r3` in the private record, outside Git, with digests in its
`SHA256SUMS`. [S16](sources.tsv) in the register. The datasheet is [S18](sources.tsv), under `manuals/`. The
archive and the API records are [S19](sources.tsv), under `tool-builds/libasm-ce9ae2cd/`, with the five logs of the
runs and a note for each.

| What | Where it was read |
|---|---|
| versions, licences, dependencies and bottle tags of eight formulae; bottle sizes | `formulae.brew.sh/api/formula/<name>.json`; the registry's headers for the arm64_tahoe, arm64_sequoia and arm64_sonoma blobs |
| the MAME formula installs `mame` and nothing else | `Formula/m/mame.rb` at `HEAD` of `homebrew-core` |
| decoder files and test directories | the GitHub API, at the pinned revisions named above, on 2026-12-19 |
| READMEs, licence files, a build script and two test files of three projects | the GitHub API, raw |
| binutils 2.47 decoders | the tree of `opcodes` at tag `binutils-2_47` on sourceware.org |
| the ES5510 decoder and its history | `es5510d.cpp` at `296d447`; the commit list of `src/devices/cpu/es5510`; pull request #14979 |
| the sixty rows of the instruction table, Table 2, and the prose on the accumulator, the shifters and addressing | the datasheet's text layer, with cell positions; pages 4, 6, 7, 8 and 9, rendered and read for the table's one note |
| the tool's ranges and its handling of SST | the runs above; `src/asm_tms320.cpp` and `src/table_tms320.cpp` of the archive, read to see its rules, never as known answers |

## Limits of the reading of candidates

- **Nothing else was run.** Every decoder but `libasm`'s TMS32010 has been seen as a file, not as output.
- **The fixture files were counted and named, not read for their provenance.** Where the vectors of `libasm` come
  from was not established; the DSP56300 toolkit states that Motorola's assembler produced its round-trip.
- **Sizes are compressed.** Installed sizes and the size of each dependency were not read.
- **Licences of radare2, Rizin and Capstone are the formula's.** Their licence files were not read; the GitHub API
  reports no licence for radare2 and Capstone.
- **"Not found" is a listing.** Rizin and radare2 keep unit tests elsewhere than the path probed, if at all.
