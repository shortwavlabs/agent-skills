// Stereo width in mid/side. width: 0 mono, 1 unchanged, 2 wider.
width = hslider("width", 1, 0, 2, 0.01);
process(l, r) = m + s, m - s with { m = 0.5*(l + r); s = 0.5*(l - r)*width; };
