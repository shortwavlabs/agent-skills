# Tool qualification: libasm built and qualified on the TMS32010; the lightweight candidates

Ghidra's installation is deferred by the owner. One tool has been built and run: `libasm` at `ce9ae2cd`, in a private
directory outside Git, on the TMS32010 only: against the instruction table of Texas Instruments' datasheet SPRS009C,
then, in the closing phase, against the First-Generation TMS320 User's Guide SPRU013. **No other architecture of the
tool was exercised.** The rest of this record is a reading made before that build: sizes are compressed packages read
from registries' headers, licences are from formulae or licence files, and coverage is read from decoders' own source
files at pinned revisions. A listed decoder is a claim until it has been run on vectors worked out from the
manufacturer's manual, and a run on one architecture qualifies that one alone.

## Verdict

- **Built within budget.** `cli/asm` and `cli/dis` compiled from the pinned commit on macOS arm64 with the clang and
  make already on the machine, with no warning, in a private directory of 45.6 MB against the 100 MB allowed.
- **What holds, against the datasheet's table:** 70 of 71 vectors encode to the table's words; a word is two bytes,
  least significant first, at twice its word address; those 70 give their words again through disassembly and
  assembly; none of the 31,431 words outside the table is named as an instruction; an unknown mnemonic is refused and
  no output file is written.
- **What holds, against the User's Guide:** its five examples of the indirect field assemble to the guide's words, and
  each of those words decodes to text that assembles back to itself; over 2,848 words in five ranges, the tool accepts
  no word the guide refuses.
- **What the guide settles.** Most of what the table could not explain is the device's, not the tool's. Of the table's
  34,105 words the guide admits 21,895 for the TMS32010. The tool names 21,616 of them, each with the right mnemonic
  and written as source that assembles back to itself. By those measurements and the guide's rules it leaves 279
  un-named, and accepts none that is not admitted.
- **What does not hold:**
  1. **Three indirect codes are lost.** Of the twelve the guide admits, `09`, `19` and `29` are printed without a
     mnemonic and assemble to nothing.
  2. **SST is numbered by its place in page 1.** The assembler takes the TMS32010's sixteen forms only as `SST 128` to
     `143`. The guide writes them `SST 0` to `15`, and that form is refused.
  3. **A round trip of the whole space loses words and moves addresses.** 54,882 of the 65,536 words are not where
     they were; 43,797 are written as comments.
  4. **The disassembler exits 0** whatever it reports: an unknown word, its own overflow, 43,920 errors in one sweep,
     a two-word instruction cut short at the end of memory.
- **For a study:** a disassembly by this tool is not a listing of the image. Its comment lines hold every dropped word
  with its address. An image loses every word whose indirect code is `09`, `19` or `29`; where the count matters,
  decode those by hand from page 4-4 of the guide or by a program written from it. No firmware image was read with
  the tool in this qualification.

## The build

| | |
|---|---|
| Revision | commit `ce9ae2cd512e37646e784e6af6514cee07edf6dd`, tree `ddec4c5df22692ad900e4276aa83f66f69ec135d`, author date 2026-12-16; the command-line tools report 2.1.1 |
| Verified | the archive of the commit, 13,079,389 bytes, sha256 `f347724ca6b49fe1c8bc7a481857c6e1094d0a64edf26e9b66a173de690ef921`, extracted into a new directory; all 2,051 files equal to the git blob digests of the tree, read from the GitHub API [S19](sources.tsv) |
| Licence | Apache-2.0, from `LICENSE.md` and the header of every source file read |
| Procedure, read before building | the top Makefile's targets are test, gen, cli, pio-run and clean. `cli/Makefile` builds `asm` and `dis` from `cli/`, `src/`, `driver/` and `tracer/` with `-std=c++14 -Wall -O`. `make install` would copy into `~/.local/bin` and was not run. `test/Makefile` has a target per architecture |
| Dependencies | a C++14 compiler and make; only the C and C++ standard library headers |
| Storage | 118.1 MB extracted; `test/autogen`, 102.9 MB in 354 generated files that `make test` does not need, removed: 17.3 MB of source. 45.6 MB in all with the archive and the API records. In Git: the two harnesses and this record |
| Result | `make -C cli cli` exit 0 in 16 s, no warning, no error; `asm` 2,071,904 bytes, `dis` 1,961,104 bytes |
| Platform | macOS arm64 (darwin 25.6.0), Apple clang 21.0.0, GNU Make 3.81. **Verified by building and running on it.** For any other system the README's "Linux, macOS (C++14)" is unverified |
| Not done | the tool's own `make test`, whose fixtures' provenance was not established; `make install`; every other architecture; no further tool was built or installed after this one |

## The qualification against the datasheet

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

### Results, fifth run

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
without.

## The qualification against the User's Guide

The datasheet's table gives bit patterns. The First-Generation TMS320 User's Guide, SPRU013, gives the rules the
table follows [S20](sources.tsv). It was found in the closing phase by one bounded search, as a scan with an OCR
text layer on a mirror of manuals; the pages its statements rest on were rendered and read.

| Where | What it states |
|---|---|
| page 4-4 | The seven bits of the indirect address field. Bit 7 of the word marks indirect. Bit 5 increments the current auxiliary register; bit 4 decrements it. Bit 3 holds the pointer register, and when it is 0, bit 0 is loaded into ARP. "Bits 6, 2, and 1 are reserved and should always be programmed to 0." |
| page 4-5 | Five examples: `ADD *+,8` is >08A8, `ADD *,8` >0888, `ADD *-,8` >0898, `ADD *+,8,1` >08A1, `ADD *+,8,0` >08A0. The immediates: LACK and LARK eight bits, LARP one, LDPK one, MPYK thirteen |
| pages 4-15, 4-36, 4-66 | ADD, LAC and SUB: `0 ≤ dma ≤ 127`; for LAC and SUB `0 ≤ shift ≤ 15` |
| page 4-35 | IN: `0 ≤ port address PA ≤ 7` |
| page 4-20 | B: `0 ≤ pma ≤ 4095` |
| page 4-39, 4-43, 4-60 | LARK: `0 ≤ constant ≤ 255`. LST: `0 ≤ dma ≤ 127`. SACL: `shift = 0` |
| pages 4-50, 4-59, 4-65 | MPYK's constant is signed, from -2^12 to 2^12 - 1. SACH shifts by 0, 1 or 4. SST stores to page 1 whatever DP is, and its direct address is 0 to 15 on the TMS32010/C10/C11, whose second page holds 16 words, and 0 to 127 on the TMS320C15/E15/C17/E17, whose holds 128 |

By these rules twelve of the 128 seven-bit codes are admitted: `00`, `01`, `08`, `09`, `10`, `11`, `18`, `19`, `20`,
`21`, `28`, `29`. The other 116 have a reserved bit set, or increment and decrement together.

A second harness, [tools/libasm_guide.py](tools/libasm_guide.py), takes its known answers from that guide and from
nothing else. It was committed, at `52c9462`, before its first run. Its criteria, written before that run:

| Criterion | What it asks |
|---|---|
| G-1 | the five examples of page 4-5 assemble to the guide's words |
| G-2 | each of those words, alone in memory, decodes to text that assembles back to the same word |
| G-3 | in each range examined, every word the disassembler writes as source that assembles back to itself is one the guide admits for the TMS32010; the words admitted and not accepted are counted, not judged |

Its one run:

| Range | Words | Admitted by the guide | Accepted by the tool | Admitted and not accepted |
|---|---|---|---|---|
| ADD, shift 8 (`0800` to `08FF`) | 256 | 140 | 137 | `0889`, `0899`, `08A9` |
| SACH, every shift code (`5800` to `5FFF`) | 2,048 | 420 | 411 | the codes `89`, `99`, `A9` with the shifts 0, 1 and 4 |
| LDPK (`6E00` to `6E1F`) | 32 | 2 | 2 | none |
| SST (`7C00` to `7CFF`) | 256 | 28 | 25 | `7C89`, `7C99`, `7CA9` |
| LACK (`7E00` to `7EFF`) | 256 | 256 | 256 | none |

**All three hold.** No accepted word is outside the guide. The fifteen admitted words not accepted are one class:
the indirect codes `09`, `19` and `29`, in which bit 3 holds the pointer and bit 0 is set to no effect. Such a word
is printed with its word and no mnemonic. The five examples had been tried by hand before the harness was written,
to learn the syntax; the harness exists so that the comparison is a program's. Its self-test named two sample words
wrongly in its first draft and was corrected before the run; the rule table was not changed.

## The table's words under the guide

The fifth run measured what the tool does with each of the 34,105 words the table covers. The guide says which of
them the device has. Put together, by a program over the harness's tables and the rules above:

| | Words | The tool |
|---|---|---|
| admitted by the guide | 21,895 | 21,616 are named with the table's mnemonic and assemble back to themselves; 279 are printed without a mnemonic |
| SACH, shift codes other than 0, 1 and 4 | 1,280 | not named |
| LDPK 2 to 31 | 30 | not named |
| SST, direct address 16 to 127 (`7C10` to `7C7F`) | 112 | named `sst 90H` to `sst 0FFH` in comment lines, flagged "Overflow range"; assemble to nothing |
| an indirect code with a reserved bit set, or both modifiers | 10,788 | not named |

The 279 are the three codes in each of the 93 admitted indirect combinations: the thirty instructions with a mode
bit give 98 combinations of their other fields, five of them SACH's unadmitted shift codes.

What the fifth run reported as failures of the tool, read again with the guide:

| Fifth run | By the guide |
|---|---|
| K-1: `SST 100` refused | The vector was composed from the table's 7-bit address field. The device has no such instruction: on the TMS32010, SST's direct address stops at 15. The refusal is right, and the vector was wrong for the device. K-1 stands as measured |
| K-7: 11,707 indirect words not named | 11,428 are not instructions of the device. 279 are, and are lost |
| K-7: SACH with other shifts, and LDPK 2 to 31, not named | Not instructions of the device. The tool is right not to name them |
| K-7: SST `7C00` to `7C7F` named `sst 80H` to `sst 0FFH`, 112 not assembling back | The sixteen the device has, `7C00` to `7C0F`, are named and assemble back. The 112 beyond belong to the TMS320C15 and C17, and are lost: nothing is lost from a TMS32010 image |

## The limitations, stated exactly

Each was measured on the built tools in `-C TMS32010`.

1. **Canonical encoding is not lossless reconstruction.** The assembler gives the manufacturer's word for what it
   accepts: 70 vectors, the guide's five examples, every word it names. The reverse direction loses. Of the 65,536
   words disassembled linearly and assembled again, 54,882 are not at their address with their value. What a round
   trip preserves is 21,616 of the 21,895 words the guide admits.
2. **Direct-address instructions.** On the TMS32010 none is missing: every direct form the guide admits is named and
   assembles back to itself. Two things are not as the manufacturer writes them. The assembler numbers SST's operand
   by its place in page 1, 128 to 143, where the guide numbers it 0 to 15: `SST 5` is refused with "Overflow
   range". And the disassembler prints `7C10` to `7C7F`, SST forms of the TMS320C15 and C17, as `sst 90H` to
   `sst 0FFH` in comment lines; they are not TMS32010 instructions and assemble to nothing. How the tool behaves in
   a mode for those processors was not run.
3. **Indirect encoding information.** Nine of the twelve codes the guide admits are named and round-trip. Three are
   not named: `09`, `19` and `29`. An image that contains one loses the word. The other 116 codes are not
   instructions by the guide, and the tool does not name them. The tool writes the next-pointer operand as `0, ar0`
   where the guide writes `0`; its assembler takes the guide's form as written.
4. **Address displacement during reconstruction.** A word the disassembler writes as a comment takes no place in the
   reassembled image. After the first such word each later instruction stands at a lower address than in the image,
   so a branch's absolute target no longer names its instruction. In the sweep the comments were 43,797 words
   without a mnemonic and 134 named: 112 of SST and the 11 branch instructions, whose second words in the sweep are
   not addresses. The reassembled chunks hold 21,605 words.
5. **Process exit status.** The assembler's is informative: input it refuses gives exit 1 and no output file. The
   disassembler's is not: it exits 0 for an unknown word, for 43,920 of its own errors in one sweep, and for a
   two-word instruction cut short at the end of memory. Judge a disassembly by its text, the `* <file>: error:` lines
   and the words they carry, and a reconstruction by comparing words at addresses.

## What is qualified, and what is not

**Qualified:** `cli/asm` and `cli/dis` built at `ce9ae2cd`, on macOS arm64, in their TMS32010 mode, on the TMS32010
instruction encoding as the datasheet's table and the User's Guide give it. The assembler: 70 vectors, the guide's
five examples, and no accepted word outside the guide in five ranges. The immediates it accepts agree with the
guide's instruction pages. The disassembler: 21,616 words named with the right mnemonic and written as source that
assembles back to the same word; no word outside the table named. The files: a word is two bytes least significant
first at twice its word address in the S-record; the listing counts words in hexadecimal.

**Not qualified, and to be read as untested:**

- **The tool's other architectures:** 68000, Z80, Z8000, 8051. No manufacturer's manual for them is in the record,
  so no vector was written.
- **The tool's other TMS320 modes:** TMS320C15, C17, C20x, C25, C26, C2xx, C3x, C5x. A decoder qualified on the
  TMS32010 says nothing about them.
- **A real image.** The tools were run on files the harnesses wrote, every instruction at address 0 or in a sweep of
  the whole space. Data among code, unreachable code, an image that begins in the middle of an instruction: not run.
- **The rest of the tools:** directives, expressions, macros, symbols, listing options beyond those parsed. The
  tool's own `make test`. Any system but macOS arm64.

## What the assembler accepts, measured

Each line is the tool's behaviour, found by assembling values one at a time, and what the guide states for the
device where it was looked up.

| Field | Width in the table | Accepted by the tool | The User's Guide |
|---|---|---|---|
| ADD, SUB, LAC: shift S | 4 bits | 0 to 15 | 0 to 15 for LAC and SUB, page 4-36 and 4-66 |
| SACH: shift X | 3 bits | 0, 1 and 4; the others are "Illegal constant" | 0, 1 or 4, page 4-59 |
| SACL: shift | none in the table | 0 only | `shift = 0`, page 4-60 |
| LACK: K | 8 bits | 0 to 255 | eight bits, page 4-5 |
| LARK: K | 8 bits | 0 to 255 | 0 to 255, page 4-39 |
| MPYK: K | 13 bits | -4096 to 4095 | -2^12 to 2^12 - 1, page 4-50 |
| LDPK: K | 5 bits | 0 and 1 | one bit, page 4-5 |
| LARP: K | 1 bit | 0 and 1 | one bit, page 4-5 |
| IN, OUT: PA | 3 bits | 0 to 7 | 0 to 7 for IN, page 4-35 |
| branch: address | 12 bits | 0 to 4095 | 0 to 4095 for B, page 4-20 |
| direct address, except SST | 7 bits | 0 to 127 | 0 to 127 for ADD, LAR, LST and SACL |
| SST: direct address | 7 bits | 128 to 143 in the tool's numbering; `SST 0` to `127` refused | 0 to 15 on the TMS32010, page 4-65; 0 to 127 on the TMS320C15 and C17 |

Where the tool's range is narrower than the table's field, the guide gives the narrower one. The one place the tool
differs from the guide is SST's numbering.

## Limits of the TMS32010 qualification

- **One architecture, two documents.** The 68000, Z80, Z8000 and 8051 decoders of the same tool are not exercised.
- **The guide was read for this purpose.** Its pages on addressing, the examples, and the operand lines of the
  instructions above were read. The rest of its 404 pages were not read for this qualification.
- **One count is computed, not measured.** The 21,895, the 21,616 and the 279 come from the fifth run's
  measurements and the guide's rules, by a program. Measured directly: the 2,848 words of the five ranges.
- **The guide gives one instruction set to the family.** The count assumes every instruction of the datasheet's
  table is an instruction of the TMS32010, and differs among the members only in SST's range.
- **LARP and MAR share two words.** The table gives `6880` and `6881` to both; the tool names them LARP, which
  reassembles to the same words.
- **The tool was not run on an image.** Nothing here says how it behaves on a real firmware image, with data mixed
  into code.
- **The harnesses had five runs and one.** Four commits corrected faults of the first harness, and the second's
  self-test was corrected before its run; no criterion changed. The record of every run is kept.
- **Same hand.** The vectors, both harnesses and this record were written in one session, on GLM 5.4. The known
  answers are the documents', read with positions; the reading of sixty rows by one model is the risk. The guide's
  examples were tried by hand before the second harness was written.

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

1. **`libasm`**: the TMS32010 is qualified as above, and no further build is proposed in this round. To exercise
   another of its architectures, a manufacturer's manual must first be in the record, and vectors written from it as
   these were.
2. **The DSP56300 toolkit at `f1b9fcdbd10049aba38ad3a952d2eb2628acfe98`**: deferred by the owner until a DSP56300
   study begins. It needs toolchain 1.99.1, a download whose size was not read. MIT.
3. **The ES5510**: no tool is proposed. There is no ES5510 document in the register; a decoder from a secondary
   source would be a decoder of the emulator's account. If a document is obtained, the decoder is written here
   from it, as `rom_image.py` was. Building MAME for `unidasm` alone is not lightweight and is not proposed.

Not proposed at all: LLVM, for its size and its coverage of the set; the general-purpose tools for processors they
do not have.

## Evidence

All under `firmware-research-sources/tool-sources-r3` in the private record, outside Git, with digests in its
`SHA256SUMS`. [S16](sources.tsv) in the register. The datasheet is [S18](sources.tsv) and the User's Guide is
[S20](sources.tsv), under `manuals/`. The archive and the API records are [S19](sources.tsv), under
`tool-builds/libasm-ce9ae2cd/`, with the five logs of the first harness's runs, the log of the second's, and a note
for each.

| What | Where it was read |
|---|---|
| versions, licences, dependencies and bottle tags of eight formulae; bottle sizes | `formulae.brew.sh/api/formula/<name>.json`; the registry's headers for the arm64_tahoe, arm64_sequoia and arm64_sonoma blobs |
| the MAME formula installs `mame` and nothing else | `Formula/m/mame.rb` at `HEAD` of `homebrew-core` |
| decoder files and test directories | the GitHub API, at the pinned revisions named above, on 2026-12-19 |
| READMEs, licence files, a build script and two test files of three projects | the GitHub API, raw |
| binutils 2.47 decoders | the tree of `opcodes` at tag `binutils-2_47` on sourceware.org |
| the ES5510 decoder and its history | `es5510d.cpp` at `296d447`; the commit list of `src/devices/cpu/es5510`; pull request #14979 |
| the sixty rows of the instruction table, Table 2, and the prose on the accumulator, the shifters and addressing | the datasheet's text layer, with cell positions; pages 4, 6, 7, 8 and 9, rendered and read for the table's one note |
| the indirect field, its five examples, and the operand ranges of ADD, LAC, SUB, IN, B, LARK, LST, SACL, SACH, MPYK and SST | the User's Guide's text layer, pages 3-8, 3-20, 3-25, 4-4, 4-5, 4-15, 4-20, 4-35, 4-36, 4-39, 4-43, 4-50, 4-59, 4-60, 4-65, 4-66, 5-35, 5-47 and 5-48; page 4-5 rendered and read to confirm the five words against the OCR |
| the tool's ranges and its handling of SST | the runs above; `src/asm_tms320.cpp` and `src/table_tms320.cpp` of the archive, read to see its rules, never as known answers |

## Limits of the reading of candidates

- **Nothing else was run.** Every decoder but `libasm`'s TMS32010 has been seen as a file, not as output.
- **The fixture files were counted and named, not read for their provenance.** Where the vectors of `libasm` come
  from was not established; the DSP56300 toolkit states that Motorola's assembler produced its round-trip.
- **Sizes are compressed.** Installed sizes and the size of each dependency were not read.
- **Licences of radare2, Rizin and Capstone are the formula's.** Their licence files were not read; the GitHub API
  reports no licence for radare2 and Capstone.
- **"Not found" is a listing.** Rizin and radare2 keep unit tests elsewhere than the path probed, if at all.
