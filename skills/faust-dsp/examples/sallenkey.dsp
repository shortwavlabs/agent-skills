// Sallen-Key lowpass around an ideal follower: two resistors of r ohms, 100 nF and 10 nF, so q is 1.58 and the cutoff
// 5033 Hz at 1 kilohm. The second input halves r per octave. Signals are volts.
// Trapezoidal rule, one state per capacitor. The two node equations are solved on paper: no sample of delay is left in
// the feedback through the follower.
import("stdfaust.lib");
r = hslider("r [unit:ohm]", 10000, 500, 1000000, 1);
g1 = 2*100e-9*ma.SR;
g2 = 2*10e-9*ma.SR;
process(x, octaves) = step ~ (_, _) : !, !, _ with {
  g = pow(2, octaves)/r;
  step(z1, z2) = 2*d - z1, 2*v - z2, v with {
    d = (g*(x - z2) + g1*z1)/(2*g + g1 + g*g/g2);    // across the 100 nF
    v = z2 + d*g/g2;                                 // across the 10 nF: the output
  };
};
