import("stdfaust.lib");
nv = 1.752*0.0258649; is = 2.52e-9; r = 1000; gc = 2*100e-9*ma.SR; gl = 1e-5;
process(x) = solve ~ _ : !, _ with {
  solve(z) = 2*v - z, v with {
    rt = 1/(gc + gl); rs = r + rt; p = x - gc*z*rt;
    u = min(p + rs*is, nv*log(1 + max(p, 0)/(rs*is))) : seq(i, 6, newton);
    newton(u) = u - (u + rs*is*(exp(u/nv) - 1) - p)/(1 + rs*is/nv*exp(u/nv));
    v = (gc*z + (x - gc*z*rt - u)/rs)*rt;
  };
};
