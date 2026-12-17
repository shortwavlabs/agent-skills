# Interaction and display tests

Read at the phase B gate of [the runtime pipeline](runtime-pipeline.md), and again in the plug-in at phase D. The harness (a page script, or the plug-in's test host) records numbers in one JSON report and `scripts/interaction_check.py REPORT.json` does the arithmetic (displays, hit regions, rotation direction, host gestures, frames, focus and tooltips). `--help` gives the format, `--example` a report to start from.

Write the `expected` declaration first, from the product's control contract, in a file passed with `--expected`: its displays, and each control with its parameter and whether it is rotary and keyboard-adjustable. The tool holds the measurements to it: every declared control needs a pointer gesture, every keyboard-adjustable one a keyboard value change with its gesture and a focus measurement, every rotary a direction test. The verdict is PASS, FAIL or INCOMPLETE: nothing failed but coverage is missing (a section absent, the layout camera alone, no part in front of a display, an ending never exercised, no trusted input). Only what the product cannot have is declared away, with `--not-applicable ITEM=REASON`; what was merely not tested stays INCOMPLETE.

Measure the display from the screen (pixels that change with its content), take gesture events from the host's parameter listener, not from the page's own calls, and take the expected rotation direction from the panel or the manual, not from the export's metadata. Add stations along the allowed orbit, including its limits.

Tests a report cannot hold:

- **Every editor size, in a window smaller than the largest.** A page style that clamps the canvas squeezes the picture while page-placed elements stay put: 11 to 35 px apart in one case, with nothing wrong at the sizes that fitted (Measured). Record `display` and `hits` at each size.
- **A capture with each moving part hidden**, over maps baked at rest: a shadow that stays is baked. Decide per part whether it may stay (a soft contact ring, the same at every angle) or must go (a directional shadow). A difference image of a moved pose shows what changes, not what fails to.
- **Whether the display's content sits on its surface.** Agreement of the two boxes is necessary, not sufficient: a flat overlay can match a box. Look at the oblique and the occluded captures, and orbit.
- **Trusted input.** A pointer event dispatched in the page captured no pointer in one WebKit, so capture and drags leaving the window went untested there (Version-dependent). Send events through the window from the test host, or have a person do it.

A passing report establishes the arithmetic of the recorded numbers in the harness and WebView that recorded them, not a DAW's automation, a physical pointer, a screen reader or another WebView: record those separately.
