"""The MIDIverb's processing architecture as a public emulator documents it; original microcode runs on it.

Source: MAME, src/mame/alesis/midiverb.cpp at commit 296d44749f3d5e111552d823318c9368128d83f5 (BSD-3-Clause),
sha256 cc8f05ed3359ad4729f4c8f59ad571da3fa4ea0227eaf28bef4f62acad1fab29, read on 2026-12-18. Its author says the
driver is based on two videos and is an educational tool: a secondary source, not a measurement of hardware.

What the driver models, as this file restates it:

  - 128 instructions per sample, each two bytes: a 2-bit opcode and a 14-bit offset delta.
  - A 16-bit accumulator A, a 16-bit register R and 16384 words of 16-bit delay memory.
  - One value is on the bus at each instruction: the input sample at instruction 0, R for STPOS, the complement of
    R for STNEG, otherwise the memory word at the current address; a write with nothing driving the bus writes 0.
  - ADDHF (0) reads memory and adds half of what it read; LDHF (1) clears A and writes the bus to memory;
    STPOS (2) writes R to memory; STNEG (3) writes the complement of R.
  - Outside the three converter slots every instruction also does A = A + half(bus), R = A, modulo 2^16.
  - The right converter is written at instruction 0x60, the left at 0x70.
  - After each instruction its delta is added to the memory address, modulo 16384.

Three candidate halving rules are provided because the driver's formula is not symmetric for negative values and
the hardware's rule is not known. No microcode of the device is used or reproduced: microcode.py is original.
Standard library only.
"""
SIZE, SLOTS = 16384, 128
IN, OUT_R, OUT_L = 0x00, 0x60, 0x70
ADDHF, LDHF, STPOS, STNEG = 0, 1, 2, 3
CLOCK, CYCLES_PER_INSTRUCTION, INSTRUCTIONS_PER_SAMPLE = 6_000_000, 2, 128
RATE = CLOCK / CYCLES_PER_INSTRUCTION / INSTRUCTIONS_PER_SAMPLE     # 23437.5 samples per second


def s16(v):
    v &= 0xFFFF
    return v - 0x10000 if v & 0x8000 else v


def half_toward_zero(v):
    """Half, toward zero: the rule a magnitude truncation would give."""
    return v >> 1 if not v & 0x8000 else (0x10000 - ((0x10000 - v) >> 1)) & 0xFFFF


def half_as_documented(v):
    """The driver's formula: ((sign << 15) | (v >> 1)) + sign."""
    sign = v >> 15 & 1
    return (((sign << 15) | (v >> 1)) + sign) & 0xFFFF


def half_floor(v):
    """Half, toward minus infinity: an arithmetic shift."""
    return (s16(v) >> 1) & 0xFFFF


HALVES = {"toward_zero": half_toward_zero, "documented": half_as_documented, "floor": half_floor}


def run(words, inputs, half="documented"):
    """words: 128 (opcode, delta) pairs. Returns the left and right outputs and the number of cells written."""
    halve = HALVES[half] if isinstance(half, str) else half
    ram, a, r, offset, written = [0] * SIZE, 0, 0, 0, set()
    left, right = [], []
    for x in inputs:
        for pc, (op, delta) in enumerate(words):
            bus = 0
            if pc == IN:
                bus = x & 0xFFFF
            if op == STPOS:
                bus = r
            if op == STNEG:
                bus = ~r & 0xFFFF
            if not (op & 2 or pc == IN):
                bus = ram[offset]
            if op & 2 or pc == IN:
                ram[offset] = bus
                written.add(offset)
            if pc == OUT_R:
                right.append(s16(bus))
            if pc == OUT_L:
                left.append(s16(bus))
            if op & 1:
                a = 0
            if pc not in (IN, OUT_R, OUT_L):
                a = (a + halve(bus)) & 0xFFFF
                r = a
            offset = (offset + delta) % SIZE
    return {"left": left, "right": right, "cells": len(written)}


def self_test():
    """The restated model against values worked out from the driver's code by hand."""
    if (half_toward_zero(0xFFFC), half_toward_zero(0xFFFD), half_toward_zero(7)) != (0xFFFE, 0xFFFE, 3):
        raise RuntimeError("toward zero: -4 -> -2, -3 -> -1, 7 -> 3")
    # the driver's rule halves odd negative values toward zero and even negative values one further
    if (half_as_documented(0xFFFC), half_as_documented(0xFFFD), half_as_documented(0xFFFE), half_as_documented(0x8000)) != (0xFFFF, 0xFFFF, 0, 0xFFFF):
        raise RuntimeError("documented: -4 -> -1, -3 -> -1, -2 -> 0, -32768 -> -1")
    if (half_floor(0xFFFF), half_floor(0xFFFC)) != (0xFFFF, 0xFFFE):
        raise RuntimeError("floor: -1 -> -1, -4 -> -2")
    # slot 0 stores the input; slots 1 to 0x5F are 95 reads of it, each adding half; 0x60 outputs R.
    # 95 x 4096 = 389120, which is 61440 modulo 2^16, or -4096. The left output reads the stored word.
    words = [(ADDHF, 0)] * SLOTS
    words[IN], words[OUT_R] = (LDHF, 0), (STPOS, 0)
    out = run(words, [8192, 8192], "toward_zero")
    if out["right"] != [-4096, -4096] or out["left"] != [8192, 8192]:
        raise RuntimeError("95 half-adds of 8192 give -4096 at a STPOS output slot: %r" % out)
    print("machine: self-test passed")


if __name__ == "__main__":
    self_test()
