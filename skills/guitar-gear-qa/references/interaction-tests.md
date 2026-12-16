# Interaction and display tests

Read at the phase B gate of [the runtime pipeline](runtime-pipeline.md), and again in the plug-in at phase D. The harness (a page script, or the plug-in's test host) records numbers in one JSON report and `scripts/interaction_check.py REPORT.json` does the arithmetic: display content against the display's surface, the page's hit testing against a raycast, the pointer mark's screen angle against the declared direction, the host's gesture events, frames per step, and the focus indicator and tooltip per control. `--help` gives the format, `--example` a report to start from.

What the tool insists on, because each was a real miss:

- **A missing section is NOT CHECKED and fails the run.** `--skip SECTION=REASON` is for a product without that feature.
- **`display`, `hits` and `focus` need a perspective pose at least 20 degrees off the layout camera**, or they are INSUFFICIENT: a page overlay, and a region placed for one camera, pass from that camera. Add stations along the allowed orbit, including its limits.
- **`gestures` needs a scenario ended by each of release, cancel, blur and teardown**, and lists lost capture and a view change when absent. Take the events from the host (the processor's parameter listener), not from the page's own calls.
- **`rotation` is the test of direction.** Metadata and the validator's knob note cannot give it.

Tests a report cannot hold:

- **Every editor size, in a window smaller than the largest.** A page style that clamps the canvas squeezes the picture while page-placed elements stay put: 11 to 35 px apart in one case, with nothing wrong at the sizes that fitted (Measured). Record `display` and `hits` at each size.
- **A capture with each moving part hidden**, over maps baked at rest: a shadow that stays is baked. Decide per part whether it may stay (a soft contact ring, the same at every angle) or must go (a directional shadow). A difference image of a moved pose shows what changes, not what fails to.
- **Trusted input.** A pointer event dispatched in the page captured no pointer in one WebKit, so capture and drags leaving the window went untested there (Version-dependent). Send events through the window from the test host, or have a person do it, and set `trusted` accordingly.

A passing report establishes the arithmetic of the recorded numbers in the harness and WebView that recorded them, not a DAW's automation, a physical pointer, a screen reader or another platform's WebView: record those separately or as NOT CHECKED.
