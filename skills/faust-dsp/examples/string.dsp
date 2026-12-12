// Plucked string: one period of noise into a tuned loop with a two-point average (Karplus-Strong).
// freq: Hz. t60: seconds for the fundamental to fall by 60 dB; higher partials fall faster. pluck: a rise starts it.
import("stdfaust.lib");
freq = hslider("freq [unit:Hz]", 220, 20, 4000, 0.01);
t60 = hslider("t60 [unit:s]", 2, 0.1, 20, 0.01);
pluck = button("pluck") > 0.5;
noise = component("noise.dsp")[seed = 1;];

period = ma.SR/freq;
left = ba.if(pluck & (pluck' == 0), int(period), max(0, _ - 1)) ~ _;
d = max(1, min(16382, period - 0.5));      // the average adds half a sample
damp(v) = 0.5*exp(-6.907755279/(freq*t60))*(v + v');
process = noise*(left > 0) : (+ ~ (de.fdelay(16382, d - 1) : damp));
