# Vult language

What both compilers accept, unless a version is named. Every `vult` block here is compiled with `vultc` 0.4.15 and with
v1 by the repository's suite; "v1 only" blocks with v1. Upstream's own
[language reference](https://github.com/vult-dsp/vult/wiki/Language-Reference) is shorter and partly outdated: it
documents `log` as a print function and large arrays as initialized.

- [Types and literals](#types-and-literals)
- [Expressions and statements](#expressions-and-statements)
- [Functions, state and contexts](#functions-state-and-contexts)
- [Arrays](#arrays)
- [Tags](#tags)
- [Builtin functions](#builtin-functions)
- [Modules](#modules)
- [What only v1 has](#what-only-v1-has)

## Types and literals

| Type | Literals | Notes |
|---|---|---|
| `int` | `3`, `-1` | 32 bits; overflow is undefined in C++, so mask or bound it |
| `real` | `1.0`, `1e-5`, `1.` | `float`, or Q16.16 with `-real fixed`. Never mixed with `int`: convert with `real(i)`, `int(x)` |
| `bool` | `true`, `false` | Operators `&&`, `\|\|`; negation is the function `not(b)`, there is no `!` |
| `fix16` | `1.5x` | Fixed point beside floating point |
| `unit` | `()` | A function without a result |
| `array(real, 8)` | `[1.0, 2.0]` | The length is part of the type |
| tuples | `a, b` | Return several values; take them with `val l, r = f(x);` |

`int(x)` truncates in floating point and **rounds down in fixed point**: `int(-1.7)` is -1 and -2. `%` works on `real`
and takes the sign of the left side: `-1.25 % 1.0` is -0.25.

## Expressions and statements

```vult
fun examples(x : real, n : int) : real {
  val y = if x > 0.0 then x else -x;            // an if-expression needs its else
  val i = 0;
  val sum = 0.0;
  while (i < n) {
    sum = sum + y / real(i + 1);
    i = i + 1;
  }
  if (sum > 4.0) {                              // a condition needs its parentheses
    sum = 4.0;
  } else if (sum < 0.5) {
    sum = 0.0;
  }
  val wrapped = (n + 5) & 7;                    // also | ^ << >>
  return sum + real(wrapped);
}
```

- Operators: `+ - * / %`, `== <> < > <= >=`, `&& ||`, `& | ^ << >>`. Both sides must have the same type.
- A `val` can be assigned again. It is local to the call and starts at 0 when no value is given.
- The result of a call must be used: `_ = f(x);` discards it. 0.4.15 also wants this for functions that return nothing
  when the call has a context name: `_ = left:clear();`.
- Comments: `// line`, `/* block, /* nested */ too */`.

## Functions, state and contexts

`mem` variables live in the function's context and start at 0. A function with `mem`, or one that calls such a
function, is active: each call site owns an instance.

```vult
fun counter() : int {
  mem n : int;
  n = n + 1;
  return n;
}
and restart() { n = 0; }                        // chained with "and": the same context

fun demo() : int {
  val a = counter();                            // an instance of its own
  val b = first:counter();                      // the instance named "first"
  val c = second:counter();
  val d = first:counter();                      // "first" again: 2 after the first run of demo
  _ = second:restart();
  return a + b + c + d;
}
```

- Any function of a chain may declare the `mem`, and all of them see it.
- `mem n = n + 1;` declares and assigns, **on every call**. `mem p = 0.5;` therefore resets `p` each time.
- Names are static text. For voices, let the host hold one context per voice, or name each one; only v1 has arrays of
  instances.
- A name reaches through modules and chained functions, so a setter must be called with every name in use:
  [effect.vult](../examples/cmake/effect.vult).
- Functions must be defined before use. Recursion compiles; do not use it on an audio thread.
- 0.4.15 rejects functions called from C++ whose parameter types it cannot infer. Annotate them.

```vult
external read_adc(channel : int) : real "read_adc";   // calls read_adc(int) in your C++

fun control() : real {
  mem smooth : real;
  smooth = smooth + 0.01 * (read_adc(0) - smooth);
  return smooth;
}
```

0.4.15 declares external functions `extern "C"`, v1 as C++: give the definition the matching linkage.

## Arrays

```vult
fun delay(x : real, samples : int) : real {
  mem buffer : array(real, 4096);
  mem w : int;
  buffer[w] = x;
  val r = (w - samples + 4096) % 4096;          // samples from 0 to 4095, or it reads outside
  w = (w + 1) % 4096;
  return buffer[r];
}
and clear() {
  val i = 0;
  while (i < size(buffer)) {
    buffer[i] = 0.0;
    i = i + 1;
  }
  w = 0;
}
and start() @[init] { clear(); }
```

- `mem` arrays of fewer than 1000 elements are cleared by `_init`. **From 1000 elements, 0.4.15 generates no
  initialization**: the contents are whatever the memory held. The loop above is the remedy, not decoration.
- Indices are not checked in either version.
- 0.4.15 also has `get(a, i)` and `set(a, i, v)`, which many upstream examples use. v1 removed them: write `a[i]`.

## Tags

**`@[init]`** marks a function of the chain that runs once, after the memory is zeroed. It may call other functions of
the chain. Without it, coefficients are 0 until the first setter.

**`@[table]`** replaces a function of one `real` by a table with second-order interpolation, filled at compile time:

```vult
fun shape(x : real) : real @[table(size = 128, min = -4.0, max = 4.0)] {
  return tanh(x);
}

fun process(x : real) : real { return shape(clip(x, -4.0, 4.0)); }
```

Clip the input: outside `min..max` 0.4.15 extrapolates and v1 holds the edge. Measured largest errors: `sin` over one
cycle with 128 segments 5.9e-5, `exp` over 0 to 1 with 16 segments 3.1e-4. A table must not depend on the sample rate,
because it is computed before the rate is known. On a desktop processor measure first: `tanf` may be as fast.

**`@[wave(channels = 1, file = "ir.wav")]`** on an `external` function embeds 16- or 24-bit PCM samples. It is
documented upstream and was not tested here.

## Builtin functions

| | 0.4.15 | Notes |
|---|---|---|
| `abs exp sin cos tan tanh floor sqrt clip` | float, fixed | `clip(x, low, high)`. Fixed `sin`, `cos`, `tanh` have [wrong ranges](fixed-point.md#functions) |
| `log log10 pow sinh cosh` | float | Fixed: `log` and `pow` **compile and return nonsense** |
| `real int fix16 not size` | all | v1 also has `bool` |
| `eps pi samplerate` | all | `eps()` is 1e-18, or one step in fixed point |
| `random irandom` | all | `rand()` of the C library: shared, seeded nowhere, not for audio |
| `min max atan` | none | v1 has them. For 0.4.15 write `min` and `max` with `if` |
| `round exp2` | none | Nor in v1: `floor(x + 0.5)`, `exp(0.6931472 * x)` |

`samplerate()` is a fixed number with `-samplerate 48000`. Without the option the generated code calls
`float_samplerate()` or `fix_samplerate()`, **which you must define**, and which serves the whole program. A `prepare`
function that takes the rate avoids both limits.

## Modules

A file is a module: `Svf.process(x, o)` calls `process` of `svf.vult`, found beside the calling file or through
`-i folder`. The generated names have the same prefix, `Svf_process`, whatever `-o` says. A module called `string.vult`
or `math.vult` generates a `string.h` or `math.h` that hides the system's: choose `-o` so that it cannot.

## What only v1 has

Enumerations (names starting with a capital are reserved for them), records, `constant`, `iter` loops, `match`, strings,
arrays of any length as parameters, arrays of instances, `-split-files`, and generated functions that save and restore
the state.

```vult
// v1 only
type pole {
  val a : real;
  val y : real;
}

fun lowpass(x : real) : real {
  mem p : pole;
  p.a = 0.1;
  p.y = p.y + p.a * (x - p.y);
  return p.y;
}

fun bank(x : real) : real {
  mem voices : array(lowpass_type, 4);
  val sum = 0.0;
  iter (i, size(voices)) {
    sum = sum + voices[i]:lowpass(x);
  }
  return sum;
}
```

Moving a 0.4.15 file to v1: replace `get` and `set`, rename variables that start with a capital, and change the C++ side
([generated names](code-generation.md#generated-names)). 20 of 224 upstream files need it.
