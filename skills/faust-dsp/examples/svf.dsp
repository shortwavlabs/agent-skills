// State-variable lowpass, safe under audio-rate modulation. The second input moves the cutoff in octaves.
// tan and pow then run on every sample; a slider alone would cost them once per block.
import("stdfaust.lib");
fc = hslider("fc [unit:Hz] [scale:log]", 1000, 20, 20000, 0.1);
q = hslider("q", 0.70710678, 0.5, 20, 0.001);
process(x, octaves) = x : fi.svf.lp(f, q) with { f = max(20, min(0.45*ma.SR, fc*pow(2, octaves))); };
