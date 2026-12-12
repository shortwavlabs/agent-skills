// Four-line feedback delay network with a Hadamard matrix, wet only. t60: seconds to fall by 60 dB.
// The matrix loses nothing, so the line gains alone set the decay. Lines of 30 to 50 ms: a small, bare room.
import("stdfaust.lib");
t60 = hslider("t60 [unit:s]", 1.5, 0.1, 20, 0.01);
len(i) = int(ba.take(i + 1, (1447, 1801, 2017, 2383))*ma.SR/48000 + 0.5);
gain(i) = exp(-6.907755279*len(i)/(t60*ma.SR));
lines = par(i, 4, de.delay(16383, len(i) - 1) : *(gain(i)));
matrix = ro.hadamard(4) : par(i, 4, *(0.5));
network = (si.bus(8) :> lines) ~ matrix;   // the matrix output is added to the four inputs
process(l, r) = l, r, l, r : network : par(i, 4, mem) : (_, _, _, _ <: ((_, !, _, !) :> *(0.5)), ((!, _, !, _) :> *(0.5)));
