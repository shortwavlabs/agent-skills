# Visual oracle: case study

Optional reading for [the visual oracle](visual-oracle.md): what happened in one pedal editor (case study B; B2, B3 and B3-O are three successive stages of its runtime asset). Its counts and thresholds are that product's, not expectations for another.

- **B2** optimized against engineering gates first, passed them all, and was rejected by the owner on appearance.
- **B3** established the appearance first and won the owner's acceptance.
- **B3-O** then optimized under a frozen visual oracle without changing a pixel.

Accepted B3 cost more than rejected B2:
- 597,676 against 249,168 triangles;
- about 232 against 102 MiB of decoded textures;
- 1,048–1,161 against 572–587 MB of WebKit helper RSS per editor (the measure used before B3-O; its physical footprint was later measured at about 1.32–1.33 GB).

B3-O then removed about 294 MB per editor (−22 %) with **all 45 oracle views byte-identical**. Fidelity first gave the optimization a fixed target; B2's gates had protected numbers that were not the product.

## What its oracle froze

Recorded by hash:
- the GLB and its derivative `.blend`, build manifest, validation and texel-density reports, wear and look-development read-outs;
- the HDRI;
- camera presets;
- the runtime scene code and the built page bundle;
- the plug-in binaries;
- the three.js and WebView-package versions;
- the machine and OS;
- a table of every rendering setting: lights, probes, environment, tone mapping, exposure, shadow maps, pixel ratio, MSAA.

The frozen copies were 81 files under one digest.

Its 45 views: camera presets at two editor sizes; every control and state (knobs at their limits, toggles, footswitch, LED lit and bypassed); close-ups of the signature materials at the closest zoom. They were byte-identical across 3 fresh host processes before they became the reference.

## Its comparison

- Class B: at most 0.1 % of pixels more than 8 codes off in any channel, the largest connected patch of such pixels at most 16 px, the 99.9th percentile at most 8 codes; a crop sheet above 2 codes.
- The thresholds were self-tested with a probe move that changed 0.96 % of pixels in a 630 px patch, which class B correctly rejects.
- `image_compare.py` matched the product's own comparison tool on 55 real view pairs, with `--mask-colour #45484a` masked from the reference alone (now `--mask-reference-only`). Its default has since changed to count content that appears over the background; those pairs were not run again with it.
- In a later product (case study D) a capture kept the previous view's LED state because the view did not name it, a gate ran with captures missing, and an A/B switch did not switch: the three faults `oracle_check.py captures` and `compare` now refuse.

## Failure patterns the process prevents

| Pattern | Case study |
|---|---|
| Structural gates read as quality | B2 passed the validator, re-import, an 11 µm position audit and host integration, and was rejected (geometry fidelity, `guitar-gear-modeling`) |
| Optimizing before the target exists | B2's 250,000-triangle target damaged knob shading while frames were not geometry-bound |
| An engineering rating standing in for the owner | B2's LED was rated "Improved"; the owner saw a painted red circle |
| A defect blamed on the wrong layer | B3's "missing wear" was lighting and probes, not the materials |
| Evidence from the wrong runtime | Chromium or Cycles images presented as plug-in evidence; locked-screen captures |
| A comparison that did not apply the candidate | see [performance candidates](runtime-qa-performance.md#performance-candidates-that-can-change-appearance) |
