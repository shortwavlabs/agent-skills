# Faust language

Version 2.95.5. Every `faust` block here compiles and is checked by the repository's suite. The full account is the
[manual](https://faustdoc.grame.fr/manual/syntax/).

- [Arity and composition](#arity-and-composition)
- [Recursion](#recursion)
- [Delays and time](#delays-and-time)
- [Definitions](#definitions)
- [Iteration and lists](#iteration-and-lists)
- [Selection](#selection)
- [Tables](#tables)
- [Controls](#controls)
- [Types and precision](#types-and-precision)
- [Errors and what they mean](#errors-and-what-they-mean)

## Arity and composition

Every expression is a processor with a number of inputs and outputs. `_` is a wire, `!` ends one, `3` is a generator
without inputs. An operator is a processor too: `+` has two inputs, `*(g)` one.

| | Name | Rule |
|---|---|---|
| `A , B` | parallel | inputs and outputs add up |
| `A : B` | sequence | outputs of A = inputs of B |
| `A <: B` | split | inputs of B are a multiple of the outputs of A |
| `A :> B` | merge | outputs of A are a multiple of the inputs of B; wires that meet are summed |
| `A ~ B` | recursion | B's outputs go to the first inputs of A, one sample late |

From tightest to loosest: `~`, then `,`, then `:`, then `<:` and `:>`. Arithmetic binds tighter than all of them, and
`@` and `'` tighter than arithmetic. Use parentheses rather than memory.

```faust
import("stdfaust.lib");
// Mid/side round trip. <: copies the pair, each half keeps what it needs.
encode(l, r) = (l + r)/2, (l - r)/2;
decode(m, s) = m + s, m - s;
// The same routing written with wires: exchange two channels.
swap = route(2, 2, 1, 2, 2, 1);
process = encode : decode : swap;
```

`inputs(e)` and `outputs(e)` give the arity at compile time.

## Recursion

`A ~ B` contains one sample of delay, so a loop is always computable, and **one sample longer than it looks**.

```faust
// An impulse comes back after 100, 200, 300 samples: 99 in the loop and the one of "~".
d = 100;
process = (+ : @(d - 1)) ~ *(0.5) : mem;
```

Several states are easier to read with `letrec`: a quote on the left means the next value.

```faust
// A resonator as a rotation: two states, each computed from the previous values of both.
import("stdfaust.lib");
w = 2*ma.PI*440/ma.SR;
process(x) = s
letrec {
  'c = r*(cos(w)*c - sin(w)*s) + x;
  's = r*(sin(w)*c + cos(w)*s);
  where
  r = 0.999;
};
```

## Delays and time

- `x'` is one sample late, `x@n` n samples, `mem` the processor for one. All delay lines start at 0.
- The amount may vary, but the compiler must be able to bound it, between 0 and a maximum: clip with `max` and `min`.
  It refuses anything else.
- `ma.SR` is the sample rate, **clipped between 50 Hz and 192 kHz**: at 384 kHz every time is wrong by two.
- `ba.time` counts samples from 0 and wraps as a 32-bit integer.

## Definitions

```faust
import("stdfaust.lib");
channel(g) = *(half) : fi.dcblocker with { half = g/2; };  // with: names that are only visible here
chain = environment { pre = 0.5; post = 2; };              // a set of names, used as chain.pre
small = chain[post = 1.5;];                                // a copy with one changed
process = channel(chain.pre), channel(small.post);
```

- `component("x.dsp")` is the `process` of another file, `library("x.lib")` its definitions as an environment. Both
  accept changed definitions: `component("noise.dsp")[seed = 7;]`.
- `import` puts definitions in the current scope. The libraries are meant to be used through the prefixes of
  `stdfaust.lib`.
- Equal expressions are computed once: two channels that name the same slider share one control. For two controls give
  them different labels or put them in different groups.
- Definitions by case: the first match wins, and the recursion runs at compile time.

```faust
factorial(0) = 1;
factorial(n) = n*factorial(n - 1);
process = factorial(5);
```

## Iteration and lists

`par(i, n, e)`, `seq(i, n, e)`, `sum(i, n, e)`, `prod(i, n, e)`; `i` starts at 0 and `n` must be known at compile time,
so a slider cannot choose the number of partials. `(a, b, c)` is a list for `ba.take(i, l)`, which counts from 1, and
`ba.count(l)`.

```faust
import("stdfaust.lib");
partials = (1, 2.76, 5.4, 8.93);
process = sum(i, ba.count(partials), os.osc(220*ba.take(i + 1, partials))/(i + 1))/ba.count(partials);
```

## Selection

`select2(s, a, b)` is `a` when s is 0 and `b` when s is 1; `ba.if(c, yes, no)` is in the other order. **Both branches are
computed on every sample**, so this does not save time and does not protect from a division by zero.

```faust
import("stdfaust.lib");
safe(x) = ba.if(x > 0, log(max(ma.MIN, x)), -100);
process = safe;
```

`enable(x, e)` gives x times e, and while `e` is 0 it **holds the last value** instead of computing x. The recursive states
inside x go on, so it saves only the work after them. It exists in scalar code only: with `-vec` the compiler refuses it.

## Tables

`rdtable(n, content, index)` is filled when the class is initialized; `waveform{...}` supplies the content with its
size. The index is clipped to the table unless compiled with `-ct 0`. `rwtable` is written at run time.

```faust
import("stdfaust.lib");
// A shaper read with linear interpolation. 1025 points for 1024 steps between -4 and 4.
n = 1024;
content = (ba.time/n*8 - 4) : ma.tanh;
shape(x) = a + f*(b - a) with {
  p = (max(-4, min(3.999, x)) + 4)/8*n;
  i = int(p);
  f = p - i;
  a = rdtable(n + 1, content, i);
  b = rdtable(n + 1, content, i + 1);
};
process = shape;
```

`ba.tabulate` does this for a function, with a choice of interpolation.

## Controls

`hslider("label", start, min, max, step)`, `vslider`, `nentry`, `button`, `checkbox`; `hbargraph` and `vbargraph` show a
signal and pass it on. Groups: `hgroup`, `vgroup`, `tgroup`.

- Metadata in the label: `[unit:Hz]`, `[scale:log]`, `[midi:ctrl 1]`, `[style:knob]`. The architecture around the program
  acts on it, or ignores it; the compiler does not.
- A control is read **once per `compute()`**. `si.smoo` smooths it at sample rate, with a time constant of 23 ms: 63% of a
  step after 1087 samples at 48 kHz. For another time use `si.smooth(ba.tau2pole(seconds))`.
- The start, the range and the step are for the interface. Nothing clips the value unless you compile with `-rui`.

```faust
import("stdfaust.lib");
gain = hslider("gain [unit:dB]", 0, -60, 12, 0.1) : ba.db2linear : si.smooth(ba.tau2pole(0.01));
process = *(gain), *(gain);
```

## Types and precision

Signals are `int` or `float`; `int(x)` truncates toward zero, and arithmetic between integers stays integer except `/`.
Integer arithmetic wraps, which noise generators and phase counters use. Internal precision is chosen when compiling:
`-single` (default) or `-double`.

## Errors and what they mean

| Message | Meaning |
|---|---|
| `sequential composition A:B` ... `must be equal` | Arity. Draw it with `-svg`, or check with `outputs(A)` |
| `undefined symbol : process` | The file has no `process`; name another with `-pn` |
| `multiple definitions of symbol` | Two definitions with the same number of arguments: not an overload |
| `possible negative values of ... used in delay expression` | Clip the delay from below: `max(0, d)` |
| `out of domain in sqrt(-1.0f)` | A constant expression is impossible. The same value from a slider gives NaN at run time |
| `path '/...' is already used` | Two different controls with one label in one group |
