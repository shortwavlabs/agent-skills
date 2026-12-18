# Static and dynamic analysis

## Disassembly

Start recursive descent at the entry and keep three sets apart: instructions, extension words, and words that do not
decode. An extension word belongs to the instruction in front of it and is never an instruction itself. A word that
does not decode is reported once, with its address, and the next word is still decoded, with its reachability marked
unknown. Control that leaves program space is a truncation, reported once. Every word is settled once; a worklist that
re-queues an undecodable address does not terminate.

A linear sweep over everything after a header lists data as code. Use it as a hypothesis and say so. Keep the listing,
the unreachable words and the errors: a listing is compared word for word, and it catches what outputs do not. One
qualification passed every output sample while rendering the accumulator form of an instruction as a register write.

## Control flow and schedule

Audio programmes are usually organised in frames. Find the poll of the frame or converter flag and take the
instructions between two output writes as the per-frame kernel. The number of instructions per frame is the schedule.
A frame with more instructions at a fixed interval is a control-rate task; the interval is its period. Record the
instruction count of every frame, the first frame of each count and the intervals between them.

Record every write to a status, mode or configuration register in a trace, not only reads of data. A control task that
switches saturation or rounding is otherwise invisible: in one qualification both traces showed the control task
running every eighth frame and nothing more, the analyst called the programme a plain FIR filter, and a model built on
that description first left the emulator at the tick that read the new mode.

Recording the write is not enough. An emulator must leave in the flags what the manual says a write leaves: one
analyst's emulator set no flags on a write of an output register, and nineteen programmes still agreed on every output
and every memory access, because each read the frame flag before it tested any other. Two arithmetic vectors that
write the status word to the output register exposed it, through the recorded source of a flag at the next read;
nothing else did.

Describe instructions as expressions of what a frame read, and check each expression against the emulator on every
frame before reporting it. The checks are not a formality: in one such pass a negated word was evaluated as the word
itself, and the flag derived from it was wrong for every non-zero input until a frame-by-frame check refused it.

A static call graph is a hypothesis. Instructions actually executed, with original inputs through a validated model,
are observations. Distinguish the two in every record.

## Data flow

Follow one frame from input through state to output. When two structures give the same trace, only the kernel's data
flow tells them apart. In one qualification a feedback comb and a feed-forward echo had identical traces, the same
addresses read and written with the same delay; in the comb the register that held the stored accumulator was written
back to memory, in the echo the input register was. Do not call a structure feedback from its impulse response alone.

Some structures cannot be told apart at all from inputs and outputs. Two forms of a one-pole filter gave identical
outputs at ten amplitudes; two data-ROM words and one subtraction in the kernel separated them. Say when a conclusion
rests on the listing and not on behaviour.

## Memory addressing and circular buffers

For every address, record whether it is read, whether it is written, the delay between a read and the last write to
that address, and the interval between rewrites. Three kinds follow:

- **State:** read and written back in every frame.
- **A delay line:** rewritten as a pointer goes round, read a fixed time after the write.
- **A table:** written once, then only read. By its use, coefficients.

Check the addressing rules against the manual: a base and a modulus on an address register make post-increment wrap;
a read-modify-write to memory makes one access and one update; the order of the read and the update decides whether a
tap is one sample later than it looks. An address register whose modulus is one behaves linearly, and nothing will
show that it is circular.

## Audio input and output

Establish the sample cadence from the converter or serial interface documentation, not from the processor clock. A
programme that never reads a frame flag sees the same samples as one that does; one that never writes an output has no
audio path, and an algorithm must not be inferred for it. Note which writes produce output, in which order, and for
which channel.

## DSP instruction semantics

Write down, from the manual, and test each on an original vector:

- Operand widths and where the binary point is; what value stands for 1.0.
- The product of two operands: where it lands in the accumulator, and whether it is doubled or shifted.
- Accumulator width and guard bits; what reading the accumulator as an operand gives.
- Every rounding rule and every saturating rule, and which flag selects them.
- Flag rules for each instruction, including the one write that sets none.

Small rules have audible consequences. An accumulator limited to 1 − 2⁻¹⁵ and then rounded half up stores −32768. A
16-bit store wraps while the accumulator is still right. A negation by a one's-complement store is off by one, and a
value rebuilt from two halves has lost its last bit, so the complement of a rebuilt odd value is off by two.

## Fixed-point arithmetic in loops

State the arithmetic of a loop as an integer recurrence before measuring it. Then compare the programme with that
recurrence, and the recurrence with the ideal real-number filter. Three behaviours to expect:

- **The tail.** A rule that rounds toward zero ends every tail at exact silence. One that rounds toward minus
  infinity keeps a residue of −1 forever, and a loop with a one's-complement negation can alternate between 0 and −1.
- **The fixed point.** A truncating recurrence approaches its own fixed point from one side and can settle a step
  away: 2000 + half of 3999 is 3999, where the ideal is 4000.
- **Overflow.** An accumulator that wraps turns overdrive into a large limit cycle. Where saturation is wanted it has
  to be built, and a saturating accumulator that is then rounded can wrap in the store.

Coefficients built from shifts give a grid of decay times: each halving of the loop gain costs instructions and memory.
When every instruction changes the accumulator, a programme has to compute, store and read back, and every store is a
cost. Address arithmetic that wraps modulo the memory size makes delay length free in instructions.
