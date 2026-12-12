// Sawtooth from -1 to 1 with a two-sample polyBLEP. freq: Hz, up to a quarter of the rate.
// Same curve as os.polyblep_saw, on an integer phase: a single-precision phase drifts, because rounding adds up in
// one direction. 2^30 is one cycle.
import("stdfaust.lib");
freq = hslider("freq [unit:Hz]", 440, 1, 15000, 0.01);
cycle = 1073741824;
dt = freq/ma.SR;
phase = ((+(int(dt*cycle)) : &(cycle - 1)) ~ _) : mem;
p = phase/float(cycle);
process = 2*p - 1 - os.polyblep(dt, p);
