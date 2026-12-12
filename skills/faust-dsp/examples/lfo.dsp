// Triangle from -1 to 1, starting at -1. rate: Hz. sync: a rise above 0.5 restarts the phase.
import("stdfaust.lib");
rate = hslider("rate [unit:Hz]", 1, 0.01, 1000, 0.001);
sync = button("sync") > 0.5;
cycle = 1073741824;                        // an integer phase does not drift; see saw.dsp
restart = (sync & (sync' == 0)) | (1 - 1');  // a rising edge, or the first sample
phase = (((+(int(rate/ma.SR*cycle)) : &(cycle - 1)) * (1 - restart)) ~ _);
process = 1 - 4*abs(phase/float(cycle) - 0.5);
