# Circuits in Vult

From a reduced circuit to Vult code that agrees with SPICE. Vult has no circuit library and needs none: a circuit is a
few lines of arithmetic once its equations are solved. Choosing what to keep of the circuit, qualifying device models and
setting tolerances belong to `circuit-to-dsp` and `spice-circuit-modeling`; nothing here converts a netlist by itself.

- [Three circuits, checked against SPICE](#three-circuits-checked-against-spice)
- [Equations to code](#equations-to-code)
- [A nonlinear element](#a-nonlinear-element)
- [Rate](#rate)
- [Getting the equations](#getting-the-equations)

## Three circuits, checked against SPICE

| File | Circuit | States |
|---|---|---|
| [rc.vult](../examples/rc.vult) | Resistor that moves at audio rate, capacitor | 1 |
| [sallenkey.vult](../examples/sallenkey.vult) | Two resistors that move together, two capacitors, ideal follower | 2 |
| [clipper.vult](../examples/clipper.vult) | Resistor, capacitor, two antiparallel diodes | 1, and one nonlinear equation |

Reference: ngspice, which an independent Runge-Kutta integration matches within 1 µV. Excitation: 200 Hz and 3 kHz, up
to 8 V into the clipper, the resistors moving over two octaves at 50 Hz. Largest error over 20 ms:

| | 48 kHz | 96 kHz | 192 kHz |
|---|---|---|---|
| RC, peak 0.9 V | 2.9 mV | 0.7 mV | 0.2 mV |
| Sallen-Key, peak 1 V | 1.0 mV | 0.3 mV | 0.07 mV |
| Clipper, peak 0.64 V | 78 mV | 13 mV | 5 mV |

This is the error of the trapezoidal rule at that rate; single precision adds a few µV. Do not put digits into the solver that
the rate does not deliver. The parts matter more still: 10 degrees of temperature move this clipper by 21 mV, 10% of
saturation current by 4 mV, 0.6 ohm in the diode by 2 mV.

## Equations to code

1. **Replace every capacitor** by a conductance `gc = 2 C rate` in series with a voltage `z`, its state. After solving for
   the capacitor's voltage `v`, the next state is `2 v - z`. This is the trapezoidal rule. Keep `z` in volts: the same
   Sallen-Key with states in amperes lost two more digits in single precision.
2. **Write Kirchhoff's current law** at each node whose voltage is unknown, and solve on paper for the few quantities you
   need. All unknowns of one instant are solved together: there is no delay inside the circuit.
3. **One `mem` per capacitor.** Conductances of the capacitors go into `prepare(rate)`, those of the controls where the
   control changes; a resistor that moves at audio rate is computed on every sample.

```vult
// 10 k into 10 nF: g (x - v) = gc (v - z)
fun process(x : real) : real {
  mem z : real;
  mem gc : real;
  val g = 0.0001;
  val v = (g * x + gc * z) / (g + gc);
  z = 2.0 * v - z;
  return v;
}
and prepare(rate : real) { gc = 2.0 * 0.00000001 * rate; }
```

Write small constants in full, as here: they reach the C++ code correctly with both compilers. Circuits need the range of
`float`: in Q16.16 the 10 nF are 0.

## A nonlinear element

It leaves an equation. Reduce it on paper to one unknown: the clipper's is `v + k sinh(v / vd) = p`, with `p` the voltage
the linear part would reach alone. Then:

- Use a **fixed number of Newton steps**, so that the slowest sample costs what every sample costs.
- Start from a bound that depends only on `p`, not from the last sample's result. For positive `p` (the negative side is its
  mirror image) the left side is convex, so Newton's steps come down from above and cannot diverge: five leave 1e-8 V for
  every `p` up to 1 kV. Prove this for your equation and your range, over a grid of `p` and of every `k` the controls and
  the rates can give.
- One `e = exp(v / vd)` gives both hyperbolic functions, as `e - 1.0 / e` and `e + 1.0 / e`. 0.4.15 has no `min` or
  `max`: write them with `if`.
- Check it loud: noise at 200 V.
- A table (`@[table]`) of the solved curve is possible when nothing but `p` moves. Here `k` depends on the rate, so a table
  would hold for one rate. Not tried here.

Cost per sample on one Apple-silicon core with 0.4.15: the RC 9 ns, the Sallen-Key 10, the clipper 84 with
five Newton steps. At 192 kHz that clipper takes 1.6% of the core.

## Rate

At 48 kHz the clipper misses its corners by 78 mV, and what lies above half the rate folds back. A Vult function can run
several times per sample on one state, through a named instance:

```vult
fun step(x : real) : real { mem z : real; z = z + 0.1 * (x - z); return z; }
fun process(x0 : real, x1 : real) : real {       // the input at twice the rate, in order
  val a = circuit:step(x0);
  val b = circuit:step(x1);
  return 0.5 * (a + b);                          // a decimation filter belongs here
}
```

Prepare the step with the rate it really runs at. [drive.vult](../examples/drive.vult) has the interpolation and decimation
filters. Decide the factor by measuring against the reference, not by habit.

## Getting the equations

Vult's author describes one way
([article](https://blog.wolfram.com/2020/07/23/digital-vintage-sound-modeling-analog-synthesizers-with-the-wolfram-language-and-system-modeler/),
2020): draw the circuit in a Modelica tool, let a computer algebra system eliminate every variable but the states, check
the transfer function, and write the remaining differential equations in Vult. What to take from it:

- **Elimination as a step of its own,** so that the model keeps only states, inputs and the output.
- **Checks on the equations,** before there is code: transfer function, limits of the controls.
- **An exponential law for the knob,** which also keeps the resistance away from 0.

And what to change: the article steps the equations forward with Euler's method and says itself that it can be unstable.
Measured against the same references at 48 kHz, that method was 33 mV off on the RC and 32 mV on the Sallen-Key, 11 and 32
times the trapezoidal rule, and the clipper overflowed below 3 MHz. Two lines of algebra buy the difference.

The tools of the article are commercial and not needed. Up to three unknown nodes, paper is enough, and ngspice checks the
result in time and frequency. For more, free computer algebra (SymPy, Maxima) solves the node equations symbolically;
no such tool was used for these examples.
