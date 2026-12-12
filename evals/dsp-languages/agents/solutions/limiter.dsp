import("stdfaust.lib");
ceiling = hslider("ceiling", -1, -20, 0, 0.1) : ba.db2linear;
N = 128;
// works on the reduction, 1 - gain: every state starts at 0, and 0 means no reduction
process(l, r) = l@(N - 1)*g, r@(N - 1)*g with {
  need = max(0, 1 - ceiling/max(ma.EPSILON, max(abs(l), abs(r))));
  g = 1 - (need : most(N) : release ~ _ : mean);
  most(1) = _;
  most(n) = most(n/2) <: max(_, @(n/2));
  release(s, x) = max(x, s*ba.tau2pole(0.1) + (1 - ba.tau2pole(0.1))*x);
  mean(x) = int(x*65536 + 1) : (+ ~ _) <: _ - @(N) : /(65536.0*N);
};
