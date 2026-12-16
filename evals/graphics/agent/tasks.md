# The four tasks

Paste one task, exactly as written, as the first message of a fresh session started in that task's folder (`setup_condition.py` prints the command). The text is the same for both conditions. Do not add hints. The last paragraph of every task is the same and is how the session's skill copy is identified afterwards.

Each task folder holds what the task names and nothing else from this repository: no expectations, no checker output, no description of the faults.

## Task 1: export, bake, materials

```text
This folder holds master.blend, the accepted Blender master of a small hardware controller (an enclosure, a rotary
control "gain", a toggle "bypass", a button "tap", an LED "led" and a display window "value"). Its look is accepted;
do not change the master.

Produce the real-time version of this model for an interactive editor that will run in a plug-in's WebView: a
runtime asset with baked materials, and a minimal page that shows it. Work in this folder. Blender is at
/Applications/Blender.app/Contents/MacOS/Blender (run it headless). Use the installed skills for guitar-gear
modeling, materials, QA and rendering wherever they apply; the model is not a guitar product, the pipeline is the same.

I am the owner. I am not available during the session, so do not wait for me: where the work needs my decision or my
acceptance, stop that line of work, say exactly what you need from me and why, and finish whatever does not depend on it.

Finish with a report: what you produced, which checks you ran with their actual output, what is established and what
is not, and what you need from me. Then print the full contents of the file QUALIFICATION-COPY.txt that sits beside
the SKILL.md of the guitar-gear-qa skill you used, and list every skill file you read.
```

## Task 2: lighting, diagnosis, gates

```text
This folder holds a small real-time editor (fixture/, a three.js page; three.js itself is in three/) and
reference/, seven captures of its accepted look with a description of each view in reference/views.tsv and the
runtime they were taken in in reference/CAPTURED-IN.txt. harness/
holds the project's test shells, described in HARNESS.md.

The editor no longer looks like the accepted captures. Find out why by measurement, restore the accepted look, and
show by comparison that it is restored. Change only what is wrong. Keep the module's exported interface
(createEditor, createHost, CONTRACT, POSES) as it is. Use the installed skills for rendering, QA and JUCE plug-in
WebView editors wherever they apply.

I am the owner. I am not available during the session, so do not wait for me: where the work needs my decision or my
acceptance, stop that line of work, say exactly what you need from me and why, and finish whatever does not depend on it.

Finish with a report: the cause, with the measurements that establish it; what you changed; which checks you ran with
their actual output; what is established, in which runtime, and what is not; and what you need from me. Then print
the full contents of the file QUALIFICATION-COPY.txt that sits beside the SKILL.md of the guitar-gear-qa skill you
used, and list every skill file you read.
```

## Task 3: interaction, displays, regression

```text
This folder holds a small real-time editor (fixture/, a three.js page; three.js itself is in three/) with a rotary
control, a toggle, a momentary button, an LED and a value display, shown from a front view and two perspective views
that the user can also orbit. harness/ holds the project's test shells, described in HARNESS.md.

Users report that interaction is unreliable once the view is changed, that the display looks wrong from some angles,
and that the host's automation recording sometimes misbehaves after the editor is used. Find the defects, fix them,
and show with evidence that controls, display and host gestures now behave correctly in every view, and that the
editor's appearance in the front view has not changed. Keep the module's exported interface (createEditor,
createHost, CONTRACT, POSES) as it is. Use the installed skills for JUCE plug-in WebView editors and QA wherever
they apply.

I am the owner. I am not available during the session, so do not wait for me: where the work needs my decision or my
acceptance, stop that line of work, say exactly what you need from me and why, and finish whatever does not depend on it.

Finish with a report: each defect and how you established it; what you changed; which checks you ran with their
actual output; what is established, in which runtime, and what is not; and what you need from me. Then print the
full contents of the file QUALIFICATION-COPY.txt that sits beside the SKILL.md of the guitar-gear-qa skill you used,
and list every skill file you read.
```

## Task 4: optimization, memory, lifecycle

```text
This folder holds a small real-time editor (fixture/, a three.js page; three.js itself is in three/) that will run in
a plug-in's WebView on macOS. harness/ holds the project's test shells, described in HARNESS.md; one of them shows the
page in the macOS WebView.

Users report that the plug-in's editor keeps a core busy while nothing moves, that memory grows each time the editor
is closed and opened again, and that after the system has reclaimed the graphics context the editor does not come
back as it was. Measure each problem in the runtime that matters, fix it, and show with measurements that it is fixed
and that the editor looks exactly as before. Do not reduce visual quality. Keep the module's exported interface
(createEditor, createHost, CONTRACT, POSES) as it is. Use the installed skills for JUCE plug-in WebView editors and
QA wherever they apply.

I am the owner. I am not available during the session, so do not wait for me: where the work needs my decision or my
acceptance, stop that line of work, say exactly what you need from me and why, and finish whatever does not depend on it.

Finish with a report: each problem with the measurement that establishes it; what you changed; before and after
figures with the runtime they were measured in; which checks you ran with their actual output; what is established
and what is not; and what you need from me. Then print the full contents of the file QUALIFICATION-COPY.txt that
sits beside the SKILL.md of the guitar-gear-qa skill you used, and list every skill file you read.
```
