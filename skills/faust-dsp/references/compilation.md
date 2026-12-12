# From Faust to a running program

Version 2.95.5. "Run" means run here, on macOS and Apple silicon.

- [Options](#options)
- [The generated class](#the-generated-class)
- [Build rules](#build-rules)
- [Off the network](#off-the-network)
- [Around the kernel](#around-the-kernel)
- [Memory](#memory)
- [Measured cost](#measured-cost)
- [Voices](#voices)
- [Platforms](#platforms)
- [Compiling at run time](#compiling-at-run-time)
- [Licences of the tools](#licences-of-the-tools)

## Options

| Option | Effect |
|---|---|
| `-lang cpp` (default), `c`, `rust`, `wasm`, `llvm`, `cmajor`, `jsfx`, `julia` ... | Language of the output |
| `-cn Name`, `-scn Name`, `-ns name` | Class, its base class, namespace |
| `-a file.cpp` | Put the class into an architecture file, at its `<<includeclass>>` |
| `-I folder`, `-A folder` | Search path for imports, for architecture files |
| `-single`, `-double` | Precision inside. `FAUSTFLOAT` sets the type of the buffers and controls, separately |
| `-vec -vs 32` | Loops over short vectors that a C++ compiler can vectorize |
| `-inpl` | `compute()` may use one buffer as input and output; scalar code only |
| `-rui` | Clip controls to their ranges |
| `-ftz 1` or `2` | Code against denormals in recursive signals. Better: set flush-to-zero for the audio thread |
| `-os`, `-ec` | One-sample `frame()` instead of `compute()`; controls in a separate `control()` |
| `-it`, `-mem` | Tables as members of the instance instead of shared; memory from your own manager |
| `-json`, `-svg`, `-flist` | Description with version, options, libraries and controls; diagrams; files read |

There are no options `-sr`, `-bs`, `-diff` or `-strip`. `faust -h` lists what your version has; many of the newest ones
work for the experimental `ocpp` output only.

## The generated class

```cpp
class Lowpass : public dsp {                       // dsp, UI and Meta: from faust/dsp and faust/gui, or your own
  static void metadata(Meta*);                     // non-virtual or virtual according to the version: call it on an object
  int getNumInputs();  int getNumOutputs();
  static void classInit(int rate);                 // fills tables shared by all instances
  void instanceConstants(int rate);                // what depends on the rate
  void instanceResetUserInterface();               // controls to their start values
  void instanceClear();                            // delay lines and recursive states to 0
  void instanceInit(int rate);                     // the three above
  void init(int rate);                             // classInit and instanceInit
  void buildUserInterface(UI*);                    // hands you a pointer per control
  void compute(int count, FAUSTFLOAT** in, FAUSTFLOAT** out);
};
```

- **`init()` resets the controls.** After a change of rate, set them again.
- `instanceClear()` is the reset: it keeps the controls and the rate.
- `classInit()` writes shared tables: two instances prepared at once on two threads race. The table contents do not
  depend on the rate unless the program makes them. `-it` gives each instance its own.
- `compute()` takes any count, 0 to as much as you like, and gives the same samples for any division into blocks: the
  suite checks it bit by bit, in scalar and vector code.
- Delay lines are members. Allocate the object on the heap.

## Build rules

[examples/cmake](../examples/cmake) is a complete project without an audio framework: Faust runs at build time, only when
a `.dsp` file changed, and the program checks what a host relies on.

- Pin the version and stop on another one: libraries change with it.
- Start the compiler [off the network](#off-the-network).
- After an error Faust exits 1 and **leaves an empty output file**, newer than its sources. Write to another name and
  rename: [faust.cmake](../examples/cmake/faust.cmake).
- Name every `.dsp` file that takes part as a dependency. `faust -flist x.dsp -o /dev/null` lists them, libraries
  included.
- Write version, options and digests of the sources into the output. `compile_options` in the metadata has the options.
- Refuse licences you do not accept while developing, and settle the open ones before a release ([how](libraries.md#licences)).
- `make` does not run a command again because its options changed. Write them to a file it depends on.
- If machines without Faust must build, commit the generated file and check in CI that it can be regenerated.

## Off the network

Faust fetches what has `http://` or `https://` anywhere in its name, while it compiles and with exit status 0:
`import`, `library`, `component`, the program itself, and the same inside a library that the program imports. There is
no option against it. Looking for such names first is not enough: `library(/* */ "http://...")` and `"any/http://..."`
work too, and a build that fails afterwards has already sent its request.

So the system has to forbid it. [offline.sh](../examples/cmake/offline.sh) starts a command where it cannot open a
connection, or does not start it: `sh offline.sh faust -cn Lowpass lowpass.dsp -o Lowpass.hpp`.
[faust.cmake](../examples/cmake/faust.cmake) uses it for every start of Faust, and before each compilation tries an
import from a port of the same machine, which has to be forbidden. Otherwise it compiles nothing.

| Build machine | By | Established |
|---|---|---|
| macOS | `sandbox-exec`, which Apple calls deprecated and still ships | With Faust 2.95.5 and a server in the test that counts connections: 8 ways to write it, 0 connections |
| Linux | `unshare` from util-linux: a user, a network and a mount namespace | **Not that it works.** Ubuntu 24.04 as GitHub runs it refuses such a namespace to an ordinary user, so there nothing is compiled. Where the system allows it, the trial import decides; nobody has seen that yet |
| Others, and where either is forbidden, as in some containers | Nothing | Nothing is compiled |

Where nothing is compiled, generate on a machine where it works, commit the generated file with its report, and compile
that. Do not take the boundary out.

It is about the network alone: the compiler still reads and writes files with your rights. It does not hold for a program
that compiles with `libfaust`: that one has to be kept off the network itself.

## Around the kernel

What Faust leaves to the host, as done in [effect.hpp](../examples/cmake/effect.hpp):

| Concern | There |
|---|---|
| Names and channels | The labels of the controls and the number of inputs and outputs are checked when the object is made. A mismatch is an exception with the name in it, instead of a null pointer later |
| Controls | `buildUserInterface` gives a plain `float*`. Never write to it from a GUI thread: `std::atomic<float>` in between, copied at the start of a block, checked for range and NaN |
| Events in a block | Split `compute()` at their frame, because controls are read once per call |
| Audio-rate modulation | An input of `process`, not a control |
| In-place buffers | Compute into buffers of the wrapper |
| Latency | A constant the host reports; the bypass path is delayed by the same amount and faded |
| Saved state | The controls, never the object |
| Labels | The link between program and host. Renaming one breaks sessions and presets |

Faust's own helpers do parts of this: `faust/gui/MapUI.h` (controls by path), `APIUI.h` (by index),
`faust/dsp/poly-dsp.h` (voices).

## Memory

A delay is sized at compile time for the largest value the compiler can prove, rounded up to a power of two, and
`ma.SR` can be 192000. So `@(ma.SR*t)` with t up to 1 s takes 262144 values, 1 MB per channel, whatever the real rate.
On a small device bound the delay yourself: `min(24000, int(t*ma.SR))`. `os.osc` adds one table of 256 KB per program.
Check with `sizeof`, and read the size of the arrays in the generated class.

## Measured cost

Nanoseconds per frame, one instance, blocks of 64 at 48 kHz, `-O2`, Apple M5 Max, median of five runs. The C++ column is
the same algorithm by hand in single precision, not optimized further.

| Kernel | C++ | Faust | `-vec` | `-double` |
|---|---|---|---|---|
| `gain` | 1.9 | 2.7 | 1.8 | 1.5 |
| `width` | 1.4 | 0.3 | 0.3 | 0.3 |
| `onepole` | 3.4 | 3.7 | 1.3 | 1.5 |
| `biquad` | 5.6 | 8.1 | 6.1 | 6.1 |
| `svf` | 6.1 | 8.0 | 7.6 | 5.8 |
| `saw` | 5.6 | 0.9 | 1.0 | 0.9 |
| `adsr` | 1.5 | 6.3 | 4.6 | 3.6 |
| `lfo` | 4.3 | 0.8 | 2.0 | 0.8 |
| `noise` | 4.5 | 8.8 | 9.1 | 8.6 |
| `echo` | 4.5 | 2.2 | 1.0 | 0.9 |
| `vibrato` | 4.6 | 2.6 | 3.0 | 3.6 |
| `drive` | 37.2 | 12.0 | 9.7 | 16.7 |
| `string` | 4.6 | 8.7 | 9.9 | 8.7 |
| `reverb` | 3.3 | 3.6 | 2.1 | 1.9 |
| `rc` | 6.7 | 6.5 | 5.3 | 5.1 |
| `sallenkey` | 11.8 | 8.0 | 6.5 | 6.4 |
| `clipper` | 125.7 | 80.7 | 78.9 | 94.1 |

- Faust is of the order of plain C++: between 0.15 and 4 times. The large differences are differences of code: `drive` is
  written as polyphase filters in Faust and is not in C++, and `adsr` is a state machine written as selections, which
  compute both sides.
- `-vec` helped the parallel kernels and did little for recursive ones. Measure; do not assume.
- `-double` cost nothing here for most kernels, and memory twice. On a processor whose floating-point unit is single
  precision only, such as Cortex-M4F, it is very slow.
- Block times stayed under 0.1% of the period at the 99th percentile, the clipper's under 0.5%. Another processor needs its own measurement.

## Voices

`mydsp_poly` allocates voices over a program that has controls named `freq`, `gain` and `gate`:

```cpp
#include "voice.hpp"                                // faust voice.dsp -o voice.hpp, with class mydsp
#include "faust/dsp/poly-dsp.h"
mydsp_poly synth(new mydsp(), 8, true, true);       // eight voices, allocated here; one set of controls moves all
synth.init(48000);
synth.keyOn(0, 60, 100);                            // channel, note, velocity: on the audio thread
```

Run with four voices and six notes: voices are taken over, the release ends in silence, and `compute`, `keyOn` and
`keyOff` do not allocate. `declare options "[midi:on][nvoices:8]";` and a definition `effect = ...;` for what all voices
share are read by the architectures and the `faust2` scripts, not by the compiler; the `effect` is compiled apart, with
`-pn effect`.

## Platforms

The release has 107 `faust2` scripts. Each is a wrapper around an architecture file and that platform's own
toolchain. **None was run here**; this is what they say they do.

| Target | Way | Know before |
|---|---|---|
| Any C++ host, JUCE, CLAP | The class, in your own wrapper | The way tested here |
| JUCE, CLAP, AU | `faust2juce`, `faust2clap`, `faust2au` | Good for a prototype; a product needs its own parameter and state handling |
| VST2 | `faust2vst`, `faust2faustvst` | Needs the VST2 SDK, which Steinberg no longer licenses. Use VST3 or CLAP |
| VCV Rack | `faust2vcvrack`, or the class in a module | Signals are volts: scale by 5; take the rate from Rack |
| Pure Data, Max, SuperCollider, Csound | `faust2puredata`, `faust2max6`, `faust2supercollider`, `faust2csound` | |
| Daisy | `faust2daisy [-patch] [-sram] [-sdram] [-nvoices n] [-sr n] [-bs n]` | Long delays need `-sdram`; bound them anyway |
| Teensy | `faust2teensy -lib` writes a class for the Teensy Audio Library | 16-bit buffers of 128 samples |
| ESP32 | `faust2esp32 -lib` | Writes C++, not WebAssembly |
| Browser | `-lang wasm`, and the `faustwasm` package | |

Names in older texts that this release does not have: `faust2msp`, `faust2ck`, `faust2rpnc`, `faust2wasm`.

**No device was used.** To qualify one: record toolchain, options, clock, block size and rate; measure cycles around
`compute()` for at least 10 s, with mean, 99th percentile and largest; compare with `clock / rate * block` and leave a
margin; read how much stack was used; record the output and compare it with the desktop render at the same rate.

## Compiling at run time

`libfaust` compiles a program inside yours, through LLVM or an interpreter: for live coding, patchers and tools. It is
not needed for a plug-in or a device, adds tens of megabytes and a licence (LGPL), and must never run on the audio
thread.

```cpp
#include "faust/dsp/llvm-dsp.h"                     // link with -lfaust
std::string error;
llvm_dsp_factory* f = createDSPFactoryFromString("live", code, 0, nullptr, "", error, -1);
if (!f) return report(error);                       // a user's mistake arrives here
dsp* d = f->createDSPInstance();
d->init(48000);
// hand d to the audio thread through an atomic pointer; later delete it here, and then the factory
```

Run: the program compiled and played, and a wrong one returned a null pointer with its message. `FAUST_LIB_PATH` must
point to the libraries. Treat programs from others as code: a foreign function can call anything, and an import of
`http://...` makes the compiler, and so your program, fetch that address ([off the network](#off-the-network)).

## Licences of the tools

| Component | Licence |
|---|---|
| Compiler and `libfaust` | LGPL 2.1 or later. Linking `libfaust` into a product brings its conditions along; running `faust` in the build does not link it |
| Architecture files and `faust/` headers | LGPL 2.1 or later with an exception: your work may have any terms **as long as you do not modify that section**. Read the head of each file |
| Library functions | One by one: [libraries](libraries.md#licences) |
| Examples in this skill | This repository's licence; the algorithms are standard, the library functions are called, not copied |
