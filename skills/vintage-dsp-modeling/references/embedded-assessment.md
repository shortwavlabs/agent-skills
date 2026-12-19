# Embedded Assessment

A procedure for saying what an emulation of a vintage digital machine costs on a target, and what may be claimed
before anything is measured. **It has not been exercised.** No emulation of a vintage machine was timed on any
hardware, desktop or embedded, and no Daisy Seed has been measured. The counting part is arithmetic on a machine's
documented schedule. The measuring part is the `dsp` skill's method for resource budgets, applied to an emulation.

| On this page | Label |
|---|---|
| The schedules of the machines, as documents give them | REPORTED |
| Any cost of emulating one, on any processor | NONE |
| A measurement on embedded hardware | NONE |

No hardware performance is claimed. A number obtained on a desktop is reported as a desktop number and converted to
nothing.

## 1. What an emulation does, per sample of the device

An emulator of a fixed-schedule machine executes the machine's steps whatever processor it runs on. For each sample
the device produces, the host:

1. reads the input converter, as the device's converter would code it;
2. executes the schedule: for each step, decode the instruction, update the accumulator and registers, make the
   step's access to delay memory, and update the address;
3. writes the output converters;
4. moves the samples between the device's rate and the host's, where the two differ.

The device's steps per sample are fixed. The host's time per step is not: it depends on the instruction, on whether
the memory access hits a cache, and on what else the host is doing.

## 2. Count before measuring

Counting is exact, costs nothing, and is the only statement about cost that can be made before the hardware exists.

| Resource | What to count | The Alesis MIDIverb, from its documented schedule |
|---|---|---|
| Steps per sample of the device | The schedule | 128 instructions, three of them fixed slots: the input read and the two output writes |
| Memory accesses | One per step that reads or writes delay memory | Up to 128 per sample |
| The machine's state | Its registers and its delay memory | A 16-bit accumulator, a 16-bit register, a 14-bit address; 16,384 words of 16 bits, which is 32,768 bytes |
| The programme store | The programme words | 128 words of two bytes for one programme; 64 programmes, 16,384 bytes |
| Rate conversion | A buffer and an interpolator, where the host's rate differs from the device's | The device runs at 23,437.5 samples per second; what the host runs at is the project's decision |
| The host's own | Block buffers, stacks, everything else that runs | Count on the target |

The general table of what is budgeted, and how to count per sample, per block and in memory, is in the `dsp` skill's
reference on resource budgets.

## 3. The reference comes first

An integer reference model on the desktop, with frozen vectors, is the oracle for the target's arithmetic. Without it
a number from the target cannot be said to be right. Build it and [grade](../scripts/grade.py) it before any target
work: see [modeling](modelling.md).

## 4. Numerical fidelity on the target

- **An integer model is expected to be identical to the reference, bit for bit, on the same frozen vectors.** That is
  the claim to test, not to assume. Word sizes, the compiler's treatment of a signed shift and of signed overflow,
  and optimization flags can each change a sample. The `dsp` skill's fixed-point reference has the C++ rules.
- **A floating-point model** is compared within a tolerance fixed beforehand, per sample. Report the largest
  difference and where it falls.
- Run the same vectors on the desktop and on the target and compare the outputs with `scripts/grade.py`. Record the
  compiler, its version, the flags and the hardware with the result.

## 5. Emulation overhead

The host's cost is per emulated instruction, and it differs by instruction.

- Time each class of instruction on the target: for the MIDIverb, each of its four opcodes. Report the least and the
  greatest cost per class.
- Multiply the schedule by the cost of its costliest step, and add the per-sample overhead, for a first bound. Replace
  it by a measurement.
- Keep the device's timing and the host's apart. The MIDIverb's two cycles per instruction at 6 MHz describes the
  original logic. It says nothing about a host, and a host's figure is not expressed in the device's cycles.

## 6. Worst-case execution time

Audio has a deadline every block. An emulation that is fast on average and slow sometimes fails sometimes.

- **From the structure.** A fixed schedule gives a fixed count of steps. Add every path that is not fixed: an
  instruction whose host cost depends on data, a cache miss on the delay memory, a parameter change handled in the
  same block as audio, an interrupt.
- **From a measurement.** Time many blocks and keep the largest. Feed the costliest case: the programme with the
  costliest mix of instructions, silence after a loud signal where the model is floating point, a parameter change
  during audio. Run with interrupts on, as they will be.
- **Report** the largest time per block on the target, the build, and the input that gave it.

## 7. Memory

- Read the target's linker map: the programme, the tables, the machine's state, and the stack's high-water mark. The
  audio path should use no heap.
- The device's own memory is a lower bound on the emulation's state: 32,768 bytes for the MIDIverb's delay memory.
  Whether a target holds it is read from that target's documentation, not assumed.

## 8. Real-time constraints

- Each block must be processed within its duration. The budget is the block's duration less everything else that runs
  in it: the converter driver, other processing, interrupts.
- The share of the budget the emulation may take is a project decision. Write it down with its reason.
- Test it by counting missed deadlines over a long run at the real block size, with the costliest programme.

## 9. Desktop against embedded

| Question | A desktop run can say | Only the target can say |
|---|---|---|
| Is the arithmetic right? | Yes, against the frozen vectors, bit for bit | The same vectors, the same comparison; here is where it counts |
| Which of two candidates is cheaper? | Yes, as a ranking between candidates | The ranking can change: confirm it |
| How fast in absolute terms? | No. Report nanoseconds and name the desktop | Yes, with the build recorded |
| Cache behaviour, memory wait states | No | Yes |
| Does it fit in memory? | No | Yes, from the linker map |
| Converters, clocks, their interrupts | No | Yes |

Run the same frozen vectors in both places and compare them bit for bit. Report the two results separately, each with
its label.

## 10. What to write down with every figure

The hardware and its revision; its clock; the compiler and its version; the flags; the block size and the host's
sample rate; the device's rate; the programmes run; the stimuli; the least, a typical and the largest time per block;
memory by category; the date; who ran it. Unknown is written as unknown.

## 11. Gates

- No performance claim until a measurement exists on the named hardware.
- A desktop figure is reported as a desktop figure.
- Counted, assumed and measured are kept apart in every table.
- A budget that is not met is reported, with the number.

## EPROM: what this means now

EPROM is an experimental programmable pedal for the Electro-Smith Seed3 kit, discussed outside the research
repository. The Daisy Seed will provide a physical qualification platform when there is something to run on it.
Nothing has been measured on it, and this skill states no specification of it: its clock, memory and audio block
size are read from its documentation when a budget is first drawn.

What can be prepared before any hardware is connected:

1. The integer reference model, with frozen vectors.
2. The counting sheet for the machine emulated: steps, memory accesses, state, programme store.
3. The list of measurements above, each with its stimulus.
4. The record of section 10, as a template.
