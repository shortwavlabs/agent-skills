# Circuits in Faust

From a reduced circuit to Faust code that agrees with SPICE, by nodal equations or by wave digital filters. Choosing what
to keep of the circuit, qualifying device models and setting tolerances belong to `circuit-to-dsp` and
`spice-circuit-modeling`; nothing here converts a netlist by itself.

- [Three circuits, checked against SPICE](#three-circuits-checked-against-spice)
- [Equations to code](#equations-to-code)
- [Wave digital filters](#wave-digital-filters)
- [What goes wrong with wdmodels](#what-goes-wrong-with-wdmodels)
- [Networks that are not series-parallel](#networks-that-are-not-series-parallel)
- [Which formulation](#which-formulation)
- [Rate](#rate)

## Three circuits, checked against SPICE

| File | Circuit | Method |
|---|---|---|
| [rc.dsp](../examples/rc.dsp), [rc_wdf.dsp](../examples/rc_wdf.dsp) | Resistor that moves at audio rate, capacitor | Nodal; wave digital |
| [sallenkey.dsp](../examples/sallenkey.dsp) | Two resistors that move together, two capacitors, ideal follower | Nodal |
| [clipper.dsp](../examples/clipper.dsp), [clipper_wdf.dsp](../examples/clipper_wdf.dsp) | Resistor, capacitor, two antiparallel diodes | Nodal with Newton; wave digital |

Reference: ngspice, which an independent Runge-Kutta integration matches within 1 µV. Excitation: 200 Hz and 3 kHz, up
to 8 V into the clipper, the resistors moving over two octaves at 50 Hz. Largest error over 20 ms:

| | 48 kHz | 96 kHz | 192 kHz |
|---|---|---|---|
| RC, peak 0.9 V | 2.9 mV | 0.7 mV | 0.2 mV |
| Sallen-Key, peak 1 V | 1.0 mV | 0.3 mV | 0.07 mV |
| Clipper, peak 0.64 V | 78 mV | 13 mV | 5 mV |

This is the error of the trapezoidal rule at that rate. Single precision adds at most 3 µV, and the choice between nodal and
wave digital nothing. Do not put digits into the solver that the rate does not deliver. The parts matter more still:
10 degrees of temperature move this clipper by 21 mV, 10% of saturation current by 4 mV, 0.6 ohm in the diode by 2 mV.

## Equations to code

1. **Replace every capacitor** by a conductance `gc = 2*C*ma.SR` in series with a voltage `z`, its state. After solving for
   the capacitor's voltage `v`, the next state is `2*v - z`. This is the trapezoidal rule. Keep `z` in volts: the same
   Sallen-Key with states in amperes lost two more digits in single precision.
2. **Write Kirchhoff's current law** at each node whose voltage is unknown, and solve on paper for the few quantities you
   need. All unknowns of one instant are solved together: there is no delay inside the circuit.
3. **One state, one line:** a function from the old states to the new states and the output, closed with `~`.

```faust
import("stdfaust.lib");
// 10 k into 10 nF: g (x - v) = gc (v - z)
g = 1/10000;
gc = 2*10e-9*ma.SR;
process(x) = step ~ _ : !, _ with {
  step(z) = 2*v - z, v with { v = (g*x + gc*z)/(g + gc); };
};
```

`~` gives `step` its own first output one sample late, which is what a state is. For two states use `step ~ (_, _)`, as in
`sallenkey.dsp`.

**A nonlinear element** leaves an equation. Reduce it on paper to one unknown: the clipper's is
`v + k*sinh(v/vd) = p`, with `p` the voltage the linear part would reach alone. Then:

- Use a fixed number of Newton steps with `seq(i, 5, newton)`. Faust has no loop that stops on a condition, and a fixed
  count gives every sample the same cost.
- Start from a bound that depends only on `p`, not from the last sample's result. For positive `p` (the negative side is its
  mirror image) the left side is convex, so Newton's steps come down from above and cannot diverge: five leave 1e-8 V for
  every `p` up to 1 kV. Prove this for your equation and your range, over a grid of `p` and of every `k` the controls and
  the rates can give.
- Check it loud: noise at 200 V.

**Explicit steps** (the next state from the present slope) look simpler and are not an option here: on the RC they were ten
times worse than the trapezoidal rule at the same rate, and on the clipper they overflow below 3 MHz.

## Wave digital filters

`wdmodels.lib` builds the same trapezoidal model from a tree of components, without solving the network by hand:

```faust
import("stdfaust.lib");
process(x) = wd.buildtree(source : wd.series : (resistor, capacitor)) with {
  source(i) = wd.u_voltage(i, -x);           // minus: the series adaptor inverts
  resistor(i) = wd.resistor(i, 10000);
  capacitor(i) = wd.capacitor_Vout(i, 10e-9);
};
```

- **The tree:** one root, written `u_...`: an ideal source, a switch or **the one nonlinear element**. Below it `wd.series`
  and `wd.parallel`, and components at the leaves. Each is a function of `i`, which the builder supplies.
- **Output:** the component whose voltage or current you want, in its version `_Vout` or `_Iout`.
- **Controls and audio:** arguments of the components, as `x` above. Never a bare `_`.
- A resistor may move at audio rate: the suite does it. A capacitor or inductor that moves changes the stored energy in
  this formulation; not tested here.

Nodal and wave digital versions of the RC agree within 1e-15 V in double precision, those of the clipper within 4e-9 V.

## What goes wrong with wdmodels

Found by comparing with the nodal version, sample by sample, in Faust 2.95.5:

| Trap | Measured | Do |
|---|---|---|
| `wd.series` and `wd.seriesVoltage` invert the voltage | The RC came out as -v | Negate the source, and check the sign with a step |
| A source in a leaf (`wd.resVoltage`) arrives **one sample late**, while resistors move at once | Clipper: 0.57 V of error at 48 kHz; none after shifting by one sample | `wd.seriesVoltage` above a `wd.resistor` ([clipper_wdf.dsp](../examples/clipper_wdf.dsp)) |
| The diode pairs differ | Against Newton: `u_diodeAntiparallel(i, is, vt, 1, 1)` 2e-11 V, `u_diodePair` 4e-6 V, `u_diodeAntiparallel_omega` 2.4e-3 V at 0.4 of the cost | Choose by your tolerance. `vt` is the emission coefficient times the thermal voltage |
| `wd.u_sixportPassive` does not compile in a tree | It passes one argument too few to its node | Write the junction, below |
| The introduction asks for contact before commercial use | Each function declares the STK-4.3 licence | Keep the notice; ask the author if in doubt |

## Networks that are not series-parallel

A bridge has no series or parallel pair to start from. Wave digital filters need a junction with as many ports as elements
(an R-type adaptor), and its matrix is **the nodal solution of the network, at every change of a resistance**. A loaded
bridged T, with the source's resistance:

```faust
import("stdfaust.lib");
process(x) = wd.buildtree(junction : (c1, across, c2, shunt, load, (source : inner))) with {
  c1(i) = wd.capacitor(i, 10e-9);            // in - mid
  across(i) = wd.resistor(i, 100000);        // in - out
  c2(i) = wd.capacitor(i, 10e-9);            // mid - out
  shunt(i) = wd.resistor(i, 4700);           // mid - ground
  load(i) = wd.resistor_Vout(i, 100000);     // out - ground
  source(i) = wd.seriesVoltage(i, -x);       // in - ground, with
  inner(i) = wd.resistor(i, 600);            // its resistance
  junction(i) = wd.u_genericNode(i, scatter);
  // b = 2 v - a, with the node voltages of the six ports as sources a behind their resistances.
  scatter(ra, rb, rc, rd, re, rf, a, b, c, d, e, f) =
    2*(v1 - v2) - a, 2*(v1 - v3) - b, 2*(v2 - v3) - c, 2*v2 - d, 2*v3 - e, 2*v1 - f
  with {
    y11 = 1/ra + 1/rb + 1/rf; y22 = 1/ra + 1/rc + 1/rd; y33 = 1/rb + 1/rc + 1/re;
    y12 = -1/ra; y13 = -1/rb; y23 = -1/rc;
    i1 = a/ra + b/rb + f/rf; i2 = c/rc + d/rd - a/ra; i3 = e/re - b/rb - c/rc;
    m11 = y22*y33 - y23*y23; m12 = y13*y23 - y12*y33; m13 = y12*y23 - y13*y22;
    m22 = y11*y33 - y13*y13; m23 = y12*y13 - y11*y23; m33 = y11*y22 - y12*y12;
    det = y11*m11 + y12*m12 + y13*m13;
    v1 = (m11*i1 + m12*i2 + m13*i3)/det;
    v2 = (m12*i1 + m22*i2 + m23*i3)/det;
    v3 = (m13*i1 + m23*i2 + m33*i3)/det;
  };
};
```

It agrees with nodal analysis to 12 digits from 100 Hz to 10 kHz. But the junction already contains the work that the
nodal method needs, so for such a network the nodal method is shorter. Active networks, such as `sallenkey.dsp`, also need
junctions for op-amps or controlled sources; the library has none.

## Which formulation

| | Nodal, by hand | Wave digital |
|---|---|---|
| One or two nodes | Shortest, at the same cost | Good: reads like the circuit |
| Series-parallel with one nonlinear element | One equation to solve | **Good:** the library brings the diodes |
| Bridge, op-amp, shared return | **Yes** | Needs a junction of your own |
| Two or more nonlinear elements | Several equations; see `circuit-to-dsp` | Not with this library, unless they combine into one |
| Trying values and topologies | New algebra each time | **Good** |

Cost per sample on one Apple-silicon core, single precision: the RC 6 to 7 ns either way, the Sallen-Key 8, the clipper 81
with five Newton steps and 66 as a wave digital filter. At 192 kHz that clipper takes 1.6% of the core.

## Rate

The table above is the reason to run a nonlinear circuit faster than the host: at 48 kHz the clipper misses its corners by
78 mV, and what lies above half the rate folds back. Two ways:

- **Around the generated class:** `init(4*rate)`, interpolate, `compute(4*n, ...)`, filter and decimate, as any C++
  oversampler does. `ma.SR` is clipped at 192 kHz, which ends this at 4 times 48 kHz.
- **Inside Faust,** if the circuit is one function from state to state: chain it. This is not possible with
  `wd.buildtree`, which closes its own loop. Four steps per sample, for the RC:

```faust
import("stdfaust.lib");
// x0 to x3: the input at four times the rate, in order. The outputs likewise.
g = 1/10000;
gc = 2*10e-9*(4*ma.SR);
step(x, z) = 2*v - z, v with { v = (g*x + gc*z)/(g + gc); };
process(x0, x1, x2, x3) = four ~ _ : !, _, _, _, _ with {
  four(z) = step(x0, z) : (step(x1), _) : (step(x2), _, _) : (step(x3), _, _, _) : _, ro.cross(4);
};
```

Its outputs are those of the plain version at 192 kHz, to the last digits. The four inputs come from a polyphase
interpolator and the outputs go to a decimator; `drive.dsp` has both for a factor of two.

Decide the factor by measuring against the reference, not by habit. The integrator, the rate and the tolerances are
decisions of the circuit project (`circuit-to-dsp`), not of the language.
