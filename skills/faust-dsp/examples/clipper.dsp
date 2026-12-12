// Diode clipper computed from its circuit: 2.2 kilohm into two antiparallel diodes beside 10 nF. Signals are volts.
// The trapezoidal rule leaves one equation in one unknown, v + k sinh(v/vd) = p. For v > 0 its left side is convex, so
// Newton's method comes down to the root from any upper bound; from this one, five steps leave at most 1e-8 V for p up to 1 kV.
import("stdfaust.lib");
gain = hslider("gain", 1, 0, 200, 0.01);
vd = 1.752*0.0258649;                      // emission coefficient, thermal voltage at 27 degrees
g = 1/2200;
gc = 2*10e-9*ma.SR;
k = 2*2.52e-9/(g + gc);                    // both saturation currents into the linear part
solve(p) = ma.signum(p)*(top : seq(i, 5, newton)) with {
  a = abs(p);
  top = min(a, vd*log(a/k + sqrt(a/k*a/k + 1)));
  newton(v) = v - (v + k*(e - 1/e)/2 - a)/(1 + k/vd*(e + 1/e)/2) with { e = exp(v/vd); };
};
process(x) = step ~ _ : !, _ with {
  step(z) = 2*v - z, v with { v = solve((g*gain*x + gc*z)/(g + gc)); };
};
