// tanh(drive x) at twice the rate, between two 31-tap half-band filters. Latency: 15 samples.
// Faust runs at one rate, so each filter is split into its even and odd taps. Every odd tap but the centre one is
// zero, which leaves 16 multiplications per filter.
import("stdfaust.lib");
drive = hslider("drive", 4, 0.1, 100, 0.01);
w(n) = 0.42 - 0.5*cos(2*ma.PI*(n + 1)/32) + 0.08*cos(4*ma.PI*(n + 1)/32);   // Blackman
h(n) = sin(0.5*ma.PI*(n - 15))/(ma.PI*(n - 15))*w(n);                        // n even
even = fi.fir(par(i, 16, h(2*i)));
shape = *(drive) : ma.tanh;
process = _ <: (even : *(2) : shape : even), (@(7) : shape : @(8) : *(0.5)) :> _;
