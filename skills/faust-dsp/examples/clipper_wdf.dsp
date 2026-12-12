// The circuit of clipper.dsp as a wave digital filter: the diodes at the root, the linear part below. Same output.
// The source is an adaptor above its resistor, not a wd.resVoltage: that one would arrive a sample late. It inverts.
import("stdfaust.lib");
gain = hslider("gain", 1, 0, 200, 0.01);
process(x) = wd.buildtree(diodes : wd.parallel : ((source : resistor), capacitor)) with {
  diodes(i) = wd.u_diodeAntiparallel(i, 2.52e-9, 1.752*0.0258649, 1, 1);
  source(i) = wd.seriesVoltage(i, -gain*x);
  resistor(i) = wd.resistor(i, 2200);
  capacitor(i) = wd.capacitor_Vout(i, 10e-9);
};
