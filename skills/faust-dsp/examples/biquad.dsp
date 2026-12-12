// Second-order lowpass from the library. fi.resonlp takes (cutoff in Hz, Q, gain); Q is the gain at the cutoff.
import("stdfaust.lib");
fc = hslider("fc [unit:Hz] [scale:log]", 1000, 20, 20000, 0.1);
q = hslider("q", 0.70710678, 0.5, 20, 0.001);
process = fi.resonlp(fc, q, 1);
