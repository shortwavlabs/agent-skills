# Renderer measurement, procedure 2

Written on 2026-12-16, after the first qualification run and **before any run of this procedure**. Procedure 1 is what `README.md` reports as the first results; those results and `limits.tsv` stay as they are. This procedure changes how the footprint is read and how long is waited. It changes no limit and no expectation, and it is run identically for the sound editor and for the defective variants.

It is bounded: it is run as written. If the sound editor still does not get a PASS from `renderer_check.py`, the renderer's qualification is reported as partial. There is no procedure 3 in this pass.

## A reading

The footprint is sampled once a second by `process_footprint.py`, as before.

- **Membership.** At every mark the shell records which processes are its own at that moment: itself and the helpers WebKit reports for its views. A process it named earlier and no longer names is recorded as exited only when the system confirms that no such process exists.
- **A complete sample** holds a readable footprint for every member at that mark. A sample that lacks a member, or holds one that could not be read, is not a smaller footprint: it is not used.
- **A reading at a mark** is the median of the complete samples in a window that ends at the mark. It needs at least 3 complete samples, the newest no older than 2.5 s at the mark. Otherwise the reading is unknown, the report that needs it is not written, and the row is NOT MEASURED.
- A process that left between two marks without a confirmed exit makes the later reading unknown.

## Memory attribution (one editor)

After the idle series and the orbit, as before: wait 10 s. Then for each class, in the order model textures, environment, context and drawing buffers: mark, free the class, hold 20 s, mark. After the last class: hold 60 s more, mark `final`.

- Windows: 5 s at each class mark, 8 s at `final`.
- Freed by a class = the reading before it minus the reading after its hold.
- Released later = the reading after the last hold minus the `final` reading. It is reported as released later and attributed to no class.
- The per-process readings at every mark are kept as evidence (`release-sequence.tsv` in the run's folder).
- The inventory's estimates are not changed. What freeing does not account for stays unexplained.

## Open and close

10 cycles, as before. Each: open, 300 ms, dispose, settle 6 s, mark (window 4 s). After the last: settle 30 s more, mark `final` (window 8 s).

## Context loss

15 losses instead of 5, in one living page. Each: lose the context, wait for the loss, hold 400 ms, restore, wait for the restoration, capture the three views, settle 6 s, mark (window 4 s). After the last: settle 60 s more, mark `final` (window 8 s).

- **A loss counts only when it was observed.** Listeners of the measuring page, not of the editor, must see exactly one `webglcontextlost` and one `webglcontextrestored` in the cycle, and the context must report itself lost in between and not lost afterwards. If any cycle is not observed in this way the report is not written. Views and parameters that match without an observed loss show nothing.
- The plan given to `renderer_check.py` says 15 context-loss cycles and 10 open-close cycles. Its rule is unchanged: the reading after the last cycle against the reading after the second, limit 24 MB.

## What is reported beside the checker's verdict, and judged by nobody

- The `final` reading against the reading after the second cycle. Memory above the second cycle's reading that is gone at `final` was awaiting reclamation; memory still there at `final` is retained, and is called unexplained unless a measurement says what holds it.
- The lowest and highest per-cycle readings from the third cycle on.
- The result of procedure 1's own criterion on this run's data: the fifth cycle against the second.
