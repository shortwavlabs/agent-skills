// RC lowpass computed from its circuit: r ohms and 10 nF. The second input halves r per octave. Signals are volts.
// Trapezoidal rule: the capacitor is a conductance gc in series with a voltage z, the only state.
import("stdfaust.lib");
r = hslider("r [unit:ohm]", 4700, 100, 1000000, 1);
gc = 2*10e-9*ma.SR;
process(x, octaves) = step ~ _ : !, _ with {
  g = pow(2, octaves)/r;
  step(z) = 2*v - z, v with { v = (g*x + gc*z)/(g + gc); };
};
