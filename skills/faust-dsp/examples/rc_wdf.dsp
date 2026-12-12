// The circuit of rc.dsp as a wave digital filter: a tree of components, the source at its root. Same trapezoidal rule,
// same output. The minus sign undoes the inversion of the series adaptor.
import("stdfaust.lib");
r = hslider("r [unit:ohm]", 4700, 100, 1000000, 1);
process(x, octaves) = wd.buildtree(source : wd.series : (resistor, capacitor)) with {
  source(i) = wd.u_voltage(i, -x);
  resistor(i) = wd.resistor(i, r/pow(2, octaves));
  capacitor(i) = wd.capacitor_Vout(i, 10e-9);
};
