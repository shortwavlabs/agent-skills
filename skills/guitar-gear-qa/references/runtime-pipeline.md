# Runtime graphics pipeline: phases, gates and evidence

The one order of work for taking an accepted Blender master to an interactive real-time editor in a plug-in WebView. This reference owns the **order, the gates and the evidence**. Techniques stay in their own references, named here in words because each skill can be installed alone: runtime export and geometry fidelity (`guitar-gear-modeling`), runtime PBR (`guitar-gear-materials`), runtime presentation and lighting (`guitar-product-render`), the Three.js/WebView editor and WebView memory (`juce-plugin`), and, in this skill, [runtime QA](runtime-qa.md) and the [visual oracle](visual-oracle.md).

## Rules

1. **Fidelity before optimization.** Never optimize an export whose appearance has not been accepted.
2. **One phase at a time.** A phase ends with its exit evidence, recorded in a [milestone manifest](pipeline-milestones.md#milestone-manifest).
3. **Acceptance belongs to the owner.** Record their words. Never infer it from silence, a passing check or an earlier phase.
4. **A different architecture is a proposal, not a fix.** Pre-rendered frames, sprites, a 2D fallback or another renderer change the product. Put the evidence and the options to the owner, and keep working inside the approved architecture until they decide.
5. **Reuse before writing.** Start from the skills' maintained tools and from accepted implementations you are allowed to read. Take their method, not their constants.
6. **Diagnose by measurement, one variable at a time.** A feature missing from the export is a suspect, not a cause.
7. **Evidence holds for the runtime it came from.** A desktop browser is not the target WebView, and neither is the installed plug-in in its host ([verification levels](pipeline-milestones.md#what-each-level-of-verification-establishes)).
8. **Keep what failed.** Rejected candidates and disproved explanations stay in the record with their evidence.

## The four phases

| Phase | Goal | Enter when | Exit evidence | Acceptance |
|---|---|---|---|---|
| **A** Full-quality GLB and visual acceptance | The best real-time rendering of the master, unoptimized: full visible geometry, adequate texel density, lighting calibrated to the master's intent | The master is accepted and identified by digest | Asset validators pass; the page renders in a browser harness with the production scene code; the browser oracle is frozen; the [early target-runtime check](pipeline-target-runtime.md#early-target-runtime-check) is recorded | Owner, of the look. Say which runtime they saw |
| **B** Interaction and dynamic displays | Controls, hit targets, states, and displays that belong to the model | A is accepted | Every control and state exercised; `interaction_check.py` passes, with displays checked in an oblique view and during orbit; the oracle extended with the state views | Owner, where the result is visible |
| **C** Controlled optimization | Lower measured cost with the accepted look intact | A and B are accepted; the oracle is frozen; a profile **on the target WebView** names a cost worth reducing | A ledger: one change per candidate, comparison class declared first, measured benefit, comparison result, ACCEPT or REJECT | Owner, for any visible change |
| **D** Production integration and qualification | The editor in the real plug-in, in its hosts | A and B are accepted, and C is done or skipped with the reason recorded | The target-WebView oracle frozen from the plug-in; automation, state restore, offline loading; open/close and multi-instance lifecycle; memory per instance | Owner, in the plug-in |

The path is A → B → C → D. Only C may be skipped, with the reason recorded (the accepted asset already meets its measured budgets in the target WebView): A → B → D. Phase D's full integration is not needed for the early check below.

## Read next, only what the task needs

| When | Read |
|---|---|
| Phase A, as soon as a page renders; deciding which oracle a comparison belongs to | [The early target-runtime check and the oracles](pipeline-target-runtime.md) |
| The task is a change to an editor whose earlier phases are accepted | [Entering a later phase](pipeline-changes.md): what each kind of change invalidates and what to repeat |
| Closing a phase, relying on an earlier acceptance, or stating what a result establishes | [Milestone manifests and verification levels](pipeline-milestones.md) |

## Older orderings

The six phases of the [visual oracle](visual-oracle.md#the-six-steps-inside-the-phases) reference are steps inside these phases, and the numbered implementation sequence in `juce-plugin`'s Three.js reference lists the engineering tasks of A, B and D. Its early steps that embed the page and connect one parameter in a host are a thin slice made to learn early; they serve the early target-runtime check and are not phase D. Where either seems to disagree with this page about order or gates, this page decides.
