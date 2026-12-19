# Tool qualification: lightweight candidates for the priority processors

Ghidra's installation is deferred by the owner. This is what was found instead, for the processors the register
needs: 8051, Z80, 68000, TMS32010, DSP56300 and ES5510. **Nothing was installed, built or run.** Every size is a
compressed package read from a registry's headers; every licence is from a formula or a licence file; coverage is
read from the decoder's own source files at a pinned revision; a test fixture is a file the project ships. A
listed decoder is still a claim until it has been run on vectors worked out from the processor's manual.

## Verdict

- **No lightweight package covers the set.** The widest coverage is in MAME's `unidasm`, and Homebrew's formula for
  MAME installs the emulator only.
- **Two processor-specific projects cover most of it, and both ship tests.** `libasm` has decoders and assemblers
  for the 8051, the TMS32010 and its family, the Z80 family and the 68000 family, under Apache-2.0, with a test file
  per decoder. The DSP56300 toolkit in Rust has a disassembler that was round-tripped against Motorola's assembler
  over the whole encoding space, under MIT.
- **The ES5510 has one public decoder: MAME's.** It is new, and it was corrected once.
- **A proposal, not executed:** build `libasm` from a pinned commit in a private directory and qualify it on
  vectors from the manuals, then the DSP56300 toolkit if a DSP56300 study is approved. Storage, licence and what
  each would need are below.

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
| `libasm` at `ce9ae2cd`, source only | repository 42.6 MB on GitHub; checkout and build not measured | Apache-2.0, read from `LICENSE.md` | a C++14 compiler and make | `test/test_dis_tms320.cpp` (106 KB), `test_dis_i8051.cpp`, `test_dis_mc68000.cpp`, `test_dis_z80.cpp`, `test_dis_z8000.cpp`, and the assembler tests beside them; `make test` | README: "Linux, macOS (C++14)"; not built |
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
| 68000 family | `dis_mc68000.cpp`; 68000 to 68040 named in the README; CPU32 not named | no | `m68kdasm.cpp`, `m68000.lst`, fscpu32 | `m68k-dis.c` | `p/m68k_cs`, `p/m68k_gnu` | `arch_m68k_cs.c` | M68K, M680X |
| TMS32010 and 32015 | `dis_tms320.cpp`; 32020, 320C25, 320C26, 320C20x, 320C30 to C32, 320C5x also | no | `tms320c1x_dasm.cpp` | not found | not found: `p/tms320` is C55x | `arch_tms320.c` is C55x | TMS320C64x only |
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

## What is proposed, and what it is not

Nothing below is done. Each needs the owner's word.

1. **`libasm` at `ce9ae2cd512e37646e784e6af6514cee07edf6dd`**, built from source into a private directory outside
   Git with the clang and make already on the machine. Budget: under 100 MB outside Git and 1 MB in the repository
   for vectors. Qualification: vectors for the TMS32010 and the 8051 worked out from the manufacturer's manuals
   before the first run, compared with the decoder's text, and its own `make test` run once and recorded. Apache-2.0
   allows use in a product with notice, which matters for the pedal project.
2. **The DSP56300 toolkit at `f1b9fcdbd10049aba38ad3a952d2eb2628acfe98`**, only when a DSP56300 study is approved.
   It needs toolchain 1.99.1, a download whose size was not read. Qualification: the family manual's instruction
   examples, and a reading of how its goldens were made. MIT.
3. **The ES5510**: no tool is proposed. There is no ES5510 document in the register; a decoder from a secondary
   source would be a decoder of the emulator's account. If a document is obtained, the decoder is written here
   from it, as `rom_image.py` was. Building MAME for `unidasm` alone is not lightweight and is not proposed.

Not proposed at all: LLVM, for its size and its coverage of the set; the general-purpose tools for processors they
do not have.

## Evidence

All under `firmware-research-sources/tool-sources-r3` in the private record, outside Git, with digests in its
`SHA256SUMS`. [S16](sources.tsv) in the register.

| What | Where it was read |
|---|---|
| versions, licences, dependencies and bottle tags of eight formulae; bottle sizes | `formulae.brew.sh/api/formula/<name>.json`; the registry's headers for the arm64_tahoe, arm64_sequoia and arm64_sonoma blobs |
| the MAME formula installs `mame` and nothing else | `Formula/m/mame.rb` at `HEAD` of `homebrew-core` |
| decoder files and test directories | the GitHub API, at the pinned revisions named above, on 2026-12-19 |
| READMEs, licence files, a build script and two test files of three projects | the GitHub API, raw |
| binutils 2.47 decoders | the tree of `opcodes` at tag `binutils-2_47` on sourceware.org |
| the ES5510 decoder and its history | `es5510d.cpp` at `296d447`; the commit list of `src/devices/cpu/es5510`; pull request #14979 |

## Limits of this qualification

- **Nothing was run.** A decoder listed here has been seen as a file, not as output.
- **The fixture files were counted and named, not read for their provenance.** Where the vectors of `libasm` come
  from was not established; the DSP56300 toolkit states that Motorola's assembler produced its round-trip.
- **Sizes are compressed.** Installed sizes and the size of each dependency were not read.
- **Licences of radare2, Rizin and Capstone are the formula's.** Their licence files were not read; the GitHub API
  reports no licence for radare2 and Capstone.
- **"Not found" is a listing.** Rizin and radare2 keep unit tests elsewhere than the path probed, if at all.
