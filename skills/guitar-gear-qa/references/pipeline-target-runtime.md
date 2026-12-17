# Runtime pipeline: the early target-runtime check and the oracles

Part of [the runtime pipeline](runtime-pipeline.md). Read during phase A, as soon as a page renders, and when deciding which oracle a comparison belongs to.

## Early target-runtime check

Do this during phase A, as soon as a page renders, and before any iteration aimed at production performance:

- load the phase-A page in the **target platform's WebView** (a minimal shell is enough);
- confirm that it renders, and that every glTF extension and image format the asset needs is supported there;
- record the WebView and OS versions, and the web-content process's physical memory footprint after load and after it settles.

It is a smoke test and a first baseline, not a qualification. Its purpose is to meet an order-of-magnitude problem (memory, an unsupported feature, a different image-decoding path) while it is cheap to change course. **A measurement made in a desktop browser supports no claim about the target WebView's memory or frame time.** How to measure a WebView is in `juce-plugin`'s WebView memory reference.

## The oracles

| Oracle | Frozen at | Used for |
|---|---|---|
| **Browser harness** | A, extended at B | Comparing phase-C candidates rendered in the same harness |
| **Target WebView** | D (earlier if the early check can capture repeatably) | Qualification, and any later change judged in the plug-in |
| **Real host** (optional) | D, beside the target-WebView one | What the installed plug-in shows in a host; rarely repeatable enough to replace it |

Each is frozen with its own provenance and is never compared with another. The [visual oracle](visual-oracle.md#the-plan-views-as-data) reference says what to declare, freeze and compare.
