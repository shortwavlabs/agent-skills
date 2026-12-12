// Gain with a 10 ms one-pole ramp. The state starts at 0, so the first block fades in.
import("stdfaust.lib");
gain = hslider("gain", 1, 0, 4, 0.001);
process = _ * (gain : si.smooth(ba.tau2pole(0.01)));
