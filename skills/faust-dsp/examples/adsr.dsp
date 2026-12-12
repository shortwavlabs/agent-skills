// Gated envelope, 0 to 1. attack: seconds to the peak (an exponential aimed at 1.2). decay, release: seconds to fall
// by 60 dB. en.adsr is the library's version, with straight segments; both take seconds, not milliseconds.
import("stdfaust.lib");
attack = hslider("attack [unit:s]", 0.01, 0, 10, 0.001);
decay = hslider("decay [unit:s]", 0.1, 0, 10, 0.001);
sustain = hslider("sustain", 0.5, 0, 1, 0.01);
release = hslider("release [unit:s]", 0.2, 0, 10, 0.001);
gate = button("gate") > 0.5;

k(drop, seconds) = 1 - exp(log(1/drop)/max(1, seconds*ma.SR));
process = env letrec {
  'env = ba.if(gate, ba.if(peaked, env + k(1000, decay)*(sustain - env), ba.if(done, 1, rise)), env - k(1000, release)*env);
  'peaked = gate & (peaked | done);
  where
  rise = env + k(6, attack)*(1.2 - env);   // 1.2/(1.2 - 1) = 6
  done = rise >= 0.9999;                   // not 1: rounding would move the peak by a sample
};
