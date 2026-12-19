# FX16: a synthetic fixed-point signal processor

Original design of this study, written to exercise a reverse-engineering method. It is **not** the instruction set
of any product, and nothing here describes real hardware. An analyst receives this manual and a ROM file, nothing
else. Section 9 defines the test bench; the programmes that drive it are not part of the manual.

## 1. Overall structure

Harvard architecture: a program space of up to 65,536 words of 24 bits and a data space of 65,536 words of 16 bits.
Word addresses count words; they are not byte offsets.

| Unit | Width | Role |
|---|---|---|
| `R0`…`R7` | 16 bits | General registers. `R0`…`R3` also address memory (section 4) |
| `A` | 40 bits, signed | Accumulator; binary point between bits 15 and 16 |
| `SR` | bits 0–4 defined | Status: bit 0 `SA`, bit 1 `C`, bit 2 `Z`, bit 3 `N`, bit 4 `V` |
| `X`, `Y` | 16 bits | Scratch registers |
| `B0`…`B3`, `M0`…`M3` | 16 bits | Base and modulus of the circular buffer owned by `R0`…`R3` |
| return stack | 8 entries | Return addresses of `JSR` |

A 16-bit memory word is a two's-complement fraction of 15 fraction bits: `0x7FFF` is 1 − 2⁻¹⁵ and `0x8000` is −1.
In `A`, the value 1.0 is the integer 2³¹; a data word `x` loaded into `A` is the signed value of `x` times 2¹⁶, and
the product of two data words `x` and `y` occupies `A` as the integer 2·x·y. Bits 32–39 are guard bits.

## 2. Instruction format

One instruction is one 24-bit word:

```text
 23            17 16 15             8 7              0
 o o o o o o o   a   x x x x x x x x   d d d d d d d d
 opcode        A     source operand    destination operand
```

`a` is 1 only where section 3 says so. Some instructions are followed by one 24-bit **extension word**; it belongs to
the instruction in front of it and is never an instruction itself.

### Operand fields (8 bits)

| Bits 7–6 | Meaning |
|---|---|
| `00` | Register `0000`…`0111`: `R0`…`R7`; `1000`: `A`; `1001`: `SR`. Codes `1010`…`1111` are invalid |
| `01` | Immediate, unsigned, 0–63 (the low six bits) |
| `10` | Special register, by the six-bit index of section 6. Indices not listed there are invalid |
| `11` | `11000000`…`11111101` invalid; `11111110` (0xFE) a long immediate that follows as an extension word (low 16 bits used, high 8 bits must be 0); `11111111` (0xFF) no operand |

Bits 5–4 of a register code are the addressing mode; they apply to `R0`…`R3` only. With any other register code they
are invalid unless both are 0.

| Bits 5–4 | Text | Access |
|---|---|---|
| `00` | `Rn` | The register itself |
| `01` | `(Rn)+` | Memory at address `Rn`, then `Rn` is incremented (section 4) |
| `10` | `(Rn)-` | Memory at address `Rn`, then `Rn` is decremented (section 4) |
| `11` | `(Rn)` | Memory at address `Rn`; `Rn` unchanged |

An immediate, or the code 0xFE, is never valid in a destination field. An instruction whose source field is 0xFF has
no source operand; one whose destination field is 0xFF has no destination operand.

## 3. Instructions

`x` is the source operand, `d` the destination operand, `y` a second source read from the destination field. "16-bit
operation" means: both operands and the result are 16-bit words, flags as in section 5. "s16" is the signed value
of a 16-bit word.

| Opcode | `a` | Text | Operation |
|---|---|---|---|
| `0000001` | 0 | `MOVE x, d` | `d = x` |
| `0000010` | 0 | `ADD x, d` | `d = d + x`, 16-bit |
| `0000010` | 1 | `ADD x, A` | `A = A + s16(x)·2¹⁶`; destination field must be 0x00 |
| `0000011` | 0 | `SUB x, d` | `d = d − x`, 16-bit |
| `0000011` | 1 | `SUB x, A` | `A = A − s16(x)·2¹⁶`; destination field must be 0x00 |
| `0000100` | 0 | `AND x, d` | `d = d AND x`, bitwise |
| `0000101` | 0 | `OR x, d` | `d = d OR x`, bitwise |
| `0000110` | 0 | `LSR d` | `d = d >> 1`, a zero enters bit 15 |
| `0000111` | 0 | `ASL d` | `d = d << 1`, bit 15 is lost |
| `0001000` | 0 | `NEG d` | `d = 0 − d` |
| `0001001` | 0 | `CMP x, d` | Flags from `d` against `x`; nothing is written |
| `0001010` | 0 | `MAC x, y` | `A = A + 2·s16(x)·s16(y)` |
| `0001011` | 0 | `MPY x, y` | `A = 2·s16(x)·s16(y)` |
| `0001100` | 0 | `MACP Rn, Rm` | `A = A + 2·s16(M[Rn])·s16(M[Rm])`, then `Rn` and `Rm` are each incremented as `(Rn)+` is. Both fields must be `R0`…`R3` in mode `00` |
| `0010000` | 0 | `STR d` | `d = (A + 2¹⁵) >> 16`, keeping 16 bits: round half up |
| `0010001` | 0 | `STA d` | `d = A >> 16`, keeping 16 bits: truncate toward minus infinity |
| `0010010` | 0 | `SAT` | `A` limited to −2³¹…2³¹−1; `V` set if it was limited |
| `0010011` | 0 | `CLR` | `A = 0` |
| `0010100` | 0 | `RND` | `A = (A + 2¹⁵)` with its low 16 bits cleared |
| `0100000` | 0 | `JMP addr` | Next instruction is the one at word address `addr`; one extension word |
| `0100001` | 0 | `JSR addr` | Return address pushed; next instruction at `addr`; one extension word |
| `0100010` | 0 | `RTS` | Return address popped; no extension word |
| `0100100` | 0 | `BEQ addr` | Branch if `Z` = 1 |
| `0100101` | 0 | `BNE addr` | Branch if `Z` = 0 |
| `0100110` | 0 | `BLT addr` | Branch if `N` = 1 |
| `0100111` | 0 | `BGE addr` | Branch if `N` = 0 |
| `0101000` | 0 | `BVS addr` | Branch if `V` = 1 |
| `0101001` | 0 | `BVC addr` | Branch if `V` = 0 |
| `0101010` | 0 | `BCS addr` | Branch if `C` = 1 |
| `0101011` | 0 | `BCC addr` | Branch if `C` = 0 |

Rules that make an encoding invalid:

- Any opcode not in the table, including `0000000` and all with bit 6 set (`101xxxxx` to `111xxxxx`).
- `a` = 1 with any instruction except `ADD` and `SUB`; with `a` = 1, a destination field other than 0x00.
- `LSR`, `ASL`, `NEG`, `STR`, `STA`: a source field other than 0xFF.
- `MOVE`, `ADD`, `SUB`, `AND`, `OR`, `CMP`, `MAC`, `MPY`: a source field of 0xFF.
- `MACP`: a field that is not `R0`…`R3` in mode `00`.
- `SAT`, `CLR`, `RND`, `RTS` and every branch and jump: any operand field other than 0xFF.
- A branch or jump whose extension word has a non-zero high byte, or that is the last word of program space.
- A long immediate (0xFE) as the last word of program space.
- An immediate, 0xFE or 0xFF where an operand must be written.
- A destination of `A` or `SR` in `ADD`, `SUB`, `AND`, `OR`, `LSR`, `ASL`, `NEG`, `STR` or `STA` (`A` is written
  by `ADD` and `SUB` with `a` = 1, by `MOVE`, `MAC`, `MPY`, `MACP`, `CLR`, `RND` and `SAT`; `SR` only by `MOVE`).
  `CMP` reads its second operand, so `CMP x, A` compares the high word of `A`.

`LSR`, `ASL`, `NEG`, `STR` and `STA` are written with one operand in the text, in the destination field.

### Text form

The listing of an instruction is its text, with these spellings: registers `R0`…`R7`, `A`, `SR`; memory operands
`(R0)`, `(R0)+`, `(R0)-`; an immediate `#5`; a long immediate `#0x0200` (four hexadecimal digits, the prefix `0x`);
special registers by the names of section 6; an address `0x0021` in the same form as a long immediate. A comma and
one space separate operands. Examples: `MOVE ADC, R4`, `MAC (R1)+, R5`, `STR (R2)+`, `JSR 0x0040`, `RTS`.

## 4. Memory addressing of `R0`…`R3`

For `(Rn)+`: the access is at address `Rn`; afterwards `Rn = Rn + 1`, and if `Mn` is not 0 and `Rn` is now at or
above `Bn + Mn`, then `Rn = Bn`. For `(Rn)−`: the access is at address `Rn`; afterwards `Rn = Rn − 1`, and if `Mn`
is not 0 and `Rn` is now below `Bn`, then `Rn = Bn + Mn − 1`. Addresses are 16 bits and wrap at 65,536. `Mn` = 0
means no circular buffer. `Bn` and `Mn` are read at the moment of the update. Programmes keep `Bn + Mn` at or below
65,536; what happens otherwise is not defined.

An instruction that reads a memory destination and writes it back (`ADD`, `SUB`, `AND`, `OR` with `d` of the form
`(Rn)…`) makes **one** access: it takes the address once, and the update, if any, happens once, after the write.
`CMP`, `MAC`, `MPY` and `MACP` only read; each of their operands is updated by its own access.

## 5. Flags and the accumulator rules

After an instruction that writes `A` (`ADD`, `SUB` with `a` = 1, `MAC`, `MPY`, `MACP`, `MOVE` to `A`, `RND`, `CLR`,
`SAT`):

1. If `SA` = 1 and `A` is above 2³¹−1 or below −2³¹, `A` is limited to that bound and `V` is set.
2. If `SA` = 0 and `A` is above 2³⁹−1 or below −2³⁹, `V` is set; then `A` is reduced modulo 2⁴⁰ into −2³⁹…2³⁹−1.
3. `Z` = (`A` is 0); `N` = (bit 39 of `A`). `C` is unchanged.

After a 16-bit operation that writes a register or memory: `Z` = (result is 0); `N` = bit 15 of the result. `C` is
set by `ADD` (sum of the unsigned values at least 65,536), `SUB` (unsigned `d` below unsigned `x`), `ASL` (the bit
shifted out of bit 15) and `LSR` (the bit shifted out of bit 0), and unchanged otherwise. `V` is set when the signed
result of `ADD`, `SUB`, `ASL` or `NEG` does not fit in 16 bits, and unchanged otherwise. `V` stays set until `SR` is
written.

`CMP x, d`: `Z` = (`d` equals `x`), `N` = (`d` below `x` as signed values), `C` = (`d` below `x` as unsigned values).
`V` is unchanged.

Reading `A` as a 16-bit operand gives bits 16–31 of `A`. A write to `SR` sets `SA` and the four flags from bits 0–4
of the value written and clears the other bits; it is the one 16-bit write that sets no flags by itself. Reading `SR`
gives its five bits. `STR`, `STA` and `MOVE` change no flags except as said for a 16-bit operation; `Z` and `N`
follow the 16-bit result of `MOVE`, `ADD`, `SUB`, `AND`, `OR`, `LSR`, `ASL`, `NEG`.

## 6. Special registers

| Index | Name | Read | Write |
|---|---|---|---|
| 0 | `ADC` | The input sample of the frame (section 9) | Ignored |
| 1 | `DAC` | 0 | Emits an output sample |
| 2 | `FRAME` | 1 while a frame is pending (section 9), else 0 | Ignored |
| 3 | `PARAM` | Value in the parameter mailbox | Value in the parameter mailbox |
| 4 | `PARAMSEL` | Index of the parameter in the mailbox | Index of the parameter in the mailbox |
| 5 | `PFLAG` | 1 if the mailbox was written since the last read of `PFLAG`, else 0; a read clears it | Ignored |
| 6, 7 | `X`, `Y` | The register | The register |
| 8…11 | `B0`…`B3` | The register | The register |
| 12…15 | `M0`…`M3` | The register | The register |

## 7. Reset

The program counter is the entry address (section 8). `A`, every register, `SR`, the stack pointer and all data
memory are 0. The first input sample is pending.

## 8. ROM image

Program space comes first as 24-bit words, most significant byte first. Data ROM follows as 16-bit words, most
significant byte first, and is mapped to the **top** of data space: with `n_d` words, word `k` is at data address
65536 − `n_d` + `k`. Words 0–3 of program space are a header:

| Word | Content |
|---|---|
| 0 | Entry address, a word address in program space |
| 1 | `n_p`, the number of words in program space, header included |
| 2 | `n_d`, the number of words in data ROM |
| 3 | 0 |

The header is consistent when the file has 3·`n_p` + 2·`n_d` bytes and the entry is below `n_p`. A header may be
wrong: the analyst decides whether to trust it from the bytes.

## 9. Frame-synchronous input and output

Work is organised in frames. A frame is pending when an input sample is ready. Reading `ADC` takes that sample and
ends the pending state; writing `DAC` emits one output sample and makes the next input sample ready, if there is
one, so a new frame is pending from the write to the next read of `ADC`. A programme that never reads `FRAME` sees
the same samples. What a programme does between two writes of `DAC` is its per-frame work; the number of
instructions it executes there is its schedule.

The mailbox (`PARAMSEL`, `PARAM`) is written by the control side between frames and never by the programme under
test in the fixtures of this study, except `PARAMSEL`.
