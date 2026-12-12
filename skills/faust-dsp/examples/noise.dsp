// White noise from -1 to 1. Park-Miller by Schrage's method: no product exceeds 31 bits, where no.noise relies on
// signed overflow wrapping. seed: 1 to 16777215, the integers a float control carries exactly; read at the start.
import("stdfaust.lib");
seed = nentry("seed", 1, 1, 16777215, 1) : int;
next(s) = ba.if(v > 0, v, v + 2147483647)
with {
  low = s % 127773;
  high = int((s - low)/127773 + 0.5);      // "/" is a real division: round the exact quotient back to an integer
  v = 16807*low - 2836*high;
};
process = (ba.if(1 - 1', seed, _) : next) ~ _ : /(2147483647.0) : *(2) : -(1);
