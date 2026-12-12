// One-pole lowpass with unity gain at DC. fc: Hz, accurate while it is well below half the rate.
import("stdfaust.lib");
fc = hslider("fc [unit:Hz] [scale:log]", 1000, 1, 20000, 0.1);
process = si.smooth(exp(-2*ma.PI*fc/ma.SR));
