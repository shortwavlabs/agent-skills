// Delay moved by a sine, read with linear interpolation: 1 sample + base + depth (1 + sin)/2, in milliseconds.
// Linear interpolation dulls the top octave; de.fdelay4 (Lagrange) is flatter and costs five taps.
import("stdfaust.lib");
rate = hslider("rate [unit:Hz]", 5, 0.1, 20, 0.01);
depth = hslider("depth [unit:ms]", 2, 0, 20, 0.01);
base = hslider("base [unit:ms]", 0, 0, 20, 0.01);
cycle = 1073741824;                        // an integer phase does not drift; see saw.dsp
phase = ((+(int(rate/ma.SR*cycle)) : &(cycle - 1)) ~ _) : mem;
d = 1 + 0.001*ma.SR*(base + depth*0.5*(1 + sin(2*ma.PI*phase/cycle)));
process = de.fdelay(8190, min(8190, d));
