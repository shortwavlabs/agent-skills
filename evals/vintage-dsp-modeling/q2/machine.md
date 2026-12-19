# The machine, as its datasheet states it

Every statement here is taken from one public document: Texas Instruments, *TMS320C1x Digital Signal Processors*,
SPRS009C, January 1987, revised July 1991. A page number follows each. Where the document is silent, this file says so
and adds nothing.

## Words and memory

- The ALU operates on 16-bit words taken from the data RAM (page 4). A word is a two's-complement integer from -32768
  to 32767.
- In direct addressing, seven bits of the instruction word and a 1-bit data page pointer form the data memory
  address: 128 words to a page (page 6).

## The accumulator

- All 'C1x devices contain a 32-bit ALU and accumulator for double-precision, two's-complement arithmetic (page 4).
- The accumulator is divided into a high-order word, bits 31 through 16, and a low-order word, bits 15 through 0.
  Instructions are provided for storing both words in memory (page 4).
- The instruction set has an overflow mode, which `SOVM` sets and `ROVM` resets, and a flag, which `BV` branches on
  (pages 8 and 9). A reset leaves the overflow mode register unchanged (page 80).

## The shifters (page 4)

- **The ALU barrel shifter** performs a left shift of 0 to 16 places on data memory words loaded into the ALU. It
  extends the high-order bit of the data word and zero-fills the low-order bits.
- **The accumulator parallel shifter** performs a left shift of 0, 1 or 4 places on the entire accumulator and places
  the resulting high-order accumulator bits into data RAM.

## The multiplier (page 4)

- A 16 by 16-bit two's-complement multiplication with a 32-bit result, in a single instruction cycle.
- The 16-bit T register stores the multiplicand and the P register stores the 32-bit product. The multiplicand and the
  multiplier come from data memory; the multiplier can come from the `MPYK` instruction word instead.

## The operations, as the instruction table describes them (Table 3, pages 7 to 9)

| Operation | The table's description |
|---|---|
| `LAC` | Load accumulator with shift |
| `ADD`, `SUB` | Add to accumulator with shift; subtract from accumulator with shift |
| `SACH` | Store high-order accumulator bits with shift |
| `SACL` | Store low-order accumulator bits |
| `LT` | Load T register |
| `MPY` | Multiply with T register, store product in P register |
| `MPYK` | Multiply T register with immediate operand; store product in P register |
| `APAC`, `SPAC` | Add P register to accumulator; subtract P register from accumulator |
| `PAC` | Load accumulator from P register |
| `ZAC` | Zero accumulator |
| `LACK` | Load accumulator immediate |
| `DMOV` | Copy contents of data memory location into next higher location |

## What the document does not say

- **What the overflow mode does.** It is named, and nothing in the document says what becomes of a result that passes
  beyond the accumulator's range, in either mode.
- **Anything about rounding.** The high-order word that the parallel shifter places in data RAM is the accumulator's
  shifted bits 31 to 16. No operation of the table adds a half before a store.
- **When a written value takes effect.** Nothing in the document says when a value written into data memory by
  something other than the programme is seen by the programme.

## How this task's machine is fixed

The machine is one page of data memory, 128 words. Before each sample the programme receives the input word in
address 0. A programme is a list of operations, run once in order for every sample; `OUT` takes the word at its
address as that sample's output. Memory is zero at the start except where a stimulus gives initial values. Every
number is an integer; there are no converters and no clock but the sample.
