# From Vult to a running program

- [Options](#options)
- [Generated names](#generated-names)
- [Build rules](#build-rules)
- [Around the kernel](#around-the-kernel)
- [Hosts and platforms](#hosts-and-platforms)
- [Measured cost](#measured-cost)
- [Licences](#licences)

## Options

| | `vultc` 0.4.15 | `vult` v1 |
|---|---|---|
| C++ | `-ccode` | `-code cpp` |
| Other languages | `-jscode`, `-luacode`, `-javacode prefix` | `-code js`, `lua`, `java`, `julia`, `python`, `zig` |
| Fixed point | `-real fixed` | `-real fixed` |
| Search path, output | `-i folder` (repeatable), `-o prefix` | the same |
| Fixed sample rate | `-samplerate 48000` | the same |
| Check only, list files | `-check`, `-deps` (one line of paths) | the same |
| Host templates | `-template pd`, `-template teensy` | `-template pd` |

`-real double` is listed by the help of 0.4.15 and rejected when used. JavaScript and Lua output, and the templates, need
five functions in the module (`process`, `noteOn`, `noteOff`, `controlChange`, `default`); without them 0.4.15 writes
nothing for JavaScript and Lua, and still exits 0.

## Generated names

For `onepole.vult` with `process`, `prepare`, `set_fc`, `clear`, whatever `-o` says:

| | 0.4.15 | v1 |
|---|---|---|
| Files | `out.h`, `out.cpp`, `out.tables.h` | the same, and the runtime |
| Context | `Onepole_process_type` | `Onepole_process_type` |
| Initialize | `Onepole_process_init(ctx)` | `Onepole_process_type_init(ctx)` |
| Call | `float y = Onepole_process(ctx, x);` | the same |
| Two results | `Echo_process(ctx, l, r);` then `Echo_process_ret_0(ctx)`, `Echo_process_ret_1(ctx)` | then the fields `ctx.Echo_process_ret_0`, `ctx.Echo_process_ret_1` |

The context is passed by reference, so the result is C++ and not C. Every function of an `and` chain takes the same
context type.

**Two 0.4.15 headers do not fit in one C++ file** when both modules return two values: each defines
`_tuple___real_real__`. Compile one root module that uses both, or keep each header in its own `.cpp`. v1 does not have
the problem.

## Build rules

[examples/cmake](../examples/cmake) is a complete project without an audio framework: `vultc` runs at build time, only
when a `.vult` file changed, and the program checks what a host relies on.

- **An exit status of 0 from 0.4.15 proves nothing.** It is 0 after a syntax error, and the old files stay. Delete, run,
  then check the status and that all three files are there and not empty: [vultc.cmake](../examples/cmake/vultc.cmake).
  Whether they are complete, only the C++ compiler tells.
- **A failed generation must leave no files.** Otherwise they are newer than the sources, and the next build takes them.
- It does not rewrite a file whose contents are the same, so timestamps alone do not show that it ran.
- Name every `.vult` file that takes part, imported modules included, as a dependency of the generated files.
- Pin the compiler and stop on another version, at each generation and not only when the project is configured. Write
  version, options and the digests of the sources into the output.
- Pin the runtime by digest: it comes from the repository and not from the npm package, and no version is written in it.
  For v1, pin the binary the same way, because each build of the prerelease says `v1-dev`.
- The generated files belong to the build folder. If machines without `vultc` must build, commit them, marked as
  generated, with the same header, and check in CI that they can be regenerated.
- Compile the runtime (`vultin.cpp`) once, with the same `-real` assumption everywhere. 0.4.15's runtime shifts negative
  numbers left, undefined before C++20: compile fixed-point code as C++20.
- Never ship or call the compiler at run time. Vult has no just-in-time path, and needs none.

## Around the kernel

What Vult leaves to the host, as done in [effect.hpp](../examples/cmake/effect.hpp):

| Concern | There |
|---|---|
| Ownership | One context per instance and channel group, on the heap, behind `std::unique_ptr`. No globals: the generated code has none, except the tables, which are constant |
| Preparation | Allocate and initialize outside the audio thread. 0.4.15's `_init` needs as much stack as the context is large. Before it there is no context: `process` gives silence, and a sample rate that is none is refused |
| Names | A setter that is missing from the module or renamed is an error of the C++ compiler, so it cannot reach the host |
| Sample rate | `prepare(rate)` again, then the parameters, then `clear()`. The parameters survive because the host keeps them |
| Parameters | `std::atomic<float>` per parameter, read once per block, checked for range and NaN before the setter |
| Smoothing | In the kernel, where zipper noise matters ([gain.vult](../examples/gain.vult)); a setter alone jumps |
| Events in a block | Apply at their frame. The result does not depend on the block length |
| Audio-rate modulation | An extra input of `process` |
| Latency | A constant the host reports; the bypass path is delayed by the same amount and faded |
| Saved state | The parameters, never the bytes of the context: its layout changes with the compiler and the source |
| Denormals | Feedback that decays to silence can become very slow on x86. Set flush-to-zero for the audio thread |

0.4.15 and large contexts where the stack is small: zero the memory yourself and call the `@[init]` function, which
gives the same bytes as `_init` for a module without instances of other modules:

```cpp
static Echo_process_type echo;          // 1.5 MB, not on the stack
std::memset(&echo, 0, sizeof echo);
Echo_start(echo);                       // the function tagged @[init]
```

## Hosts and platforms

| Target | What is there | State |
|---|---|---|
| Any C++ host | The wrapper above | Tested on macOS, Apple silicon |
| VCV Rack | [RackPlayground](https://github.com/vult-dsp/RackPlayground) shows the build rule; its licence is not stated, so do not copy it. Rack signals are volts: divide audio by 5 and multiply back; take the rate from `args.sampleRate`; contexts per polyphony channel | Not built here |
| Pure Data | `-template pd` writes an external; needs the five functions and `m_pd.h` | Generated, not compiled here |
| Teensy Audio | `-template teensy` **works only for a module without inputs and with one output**. With an input the generated `update()` does not pass it, and with two outputs it uses an undeclared variable: neither compiles. Output at exactly 1.0 overflows the 16-bit conversion | Compiled against a stub |
| Teensy, effects | Write the `AudioStream` class by hand around the plain `-ccode` output; blocks are 128 samples of `int16_t` | Not built here |
| Daisy, Cortex-M | Plain `-ccode`; see [devices](fixed-point.md#qualifying-on-a-device) | Not run here |
| Browser | 0.4.15 `-jscode`; upstream's demonstration uses the deprecated `ScriptProcessorNode` | Not tested |

## Measured cost

Nanoseconds per frame, one instance, blocks of 64 at 48 kHz, `-O2`, Apple M5 Max, median of five runs. The C++ column is the same
algorithm by hand in single precision, not optimized further.

| Kernel | C++ | Vult 0.4.15 | Vult v1 |
|---|---|---|---|
| `gain` | 2.0 | 4.0 | 3.9 |
| `width` | 1.4 | 1.1 | 0.8 |
| `onepole` | 3.4 | 3.4 | 3.4 |
| `biquad` | 5.5 | 5.4 | 5.1 |
| `svf` | 6.1 | 9.3 | 9.5 |
| `saw` | 5.6 | 1.6 | 0.8 |
| `adsr` | 1.5 | 1.7 | 1.8 |
| `lfo` | 4.4 | 1.4 | 1.4 |
| `noise` | 4.4 | 5.0 | 5.0 |
| `echo` | 4.6 | 5.1 | 2.0 |
| `vibrato` | 4.5 | 4.2 | 4.3 |
| `drive` | 37.2 | 61.3 | 61.5 |
| `string` | 4.6 | 9.9 | 5.0 |
| `reverb` | 3.3 | 3.5 | 2.7 |
| `rc` | 6.8 | 8.5 | 4.7 |
| `sallenkey` | 11.7 | 10.2 | 13.4 |
| `clipper` | 125.7 | 84.2 | 84.1 |

Read it as "the same order as plain C++", not as a ranking. Where the columns differ, the code differs: the Vult
oscillators count in integers, the C++ ones do not. Vult generates one sample at a time through a struct, which keeps
compilers from vectorizing; a kernel that must be faster than this is one to write by hand. Block times stayed under
0.5% of the period at the 99th percentile for every kernel. Nothing here says anything about another processor.

## Licences

| Component | Licence |
|---|---|
| Vult compilers, runtime, upstream examples | MIT, Leonardo Laguna Ruiz; keep the notice when you copy the runtime or an example. Logo and artwork excluded |
| Fixed-point runtime functions | Based on libfixmath, MIT |
| Generated code | Your program, translated; it needs the runtime's notice because it includes the runtime |
| RackPlayground, teensy-vult-example, vult-webaudio | No licence stated at the revisions read: read them, do not copy |
| Examples in this skill | This repository's licence; written for it, not derived from upstream's |
