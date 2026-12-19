# Q-3: from a service manual's page to a model

Begun on 2026-12-19, in a session on GLM 5.4. **Not built, not run.** There is no model, no package for an analyst
and no scorer. What exists is the reading of the manual and the predictions, committed before any model is written.

Q-3 asks, in [qualification](../../../skills/vintage-dsp-modeling/references/qualification.md): given a service
manual's description of a processing element, derive a model; predictions written by hand and committed before any
model runs.

## What exists

| File | What it is |
|---|---|
| `element.md` | what the H3000 Service Manual says of its processing elements, with the page of each statement, and what it does not say |
| `predictions.json.txt` | seven predictions worked out by hand from those statements: the element's cycles per sample at each of the manual's two rates, whether a programme of a given length fits, and after how many samples one that does not fit is a whole sample late |

The manual is a scan with no text layer. Its pages 26 to 28 were rendered and read on 2026-12-19; the pages on the
mailboxes and the shared bus were not located: the scan's printed page numbers do not match its table of contents.

## The model that is to be written

A time budget, and no more than that, is what the pages read can support: cycles per sample as the element's clock
divided by the sample rate; a programme's cycles per second against the clock; the number of samples after which a
programme that overruns is one sample late. Its one assumption, which the manual does not state, is that an element
performs one instruction in one period of its divided-by-four clock. The model is to be named for that: DERIVED from
a document, on an assumption.

## What remains, in order

1. Write the model and run it on the seven predictions. Record each as met or missed, with its cause; a prediction is
   not edited to meet the model.
2. Read the pages on the mailboxes and the shared bus, and add what they state to `element.md`.
3. Write the analyst's task, with the manual's statements and not the predictions; freeze the scorer's answers from
   the model, once it has met the predictions.
4. Run it as the runbook says, in fresh sessions, on GLM 5.4.

## Limits

- **The predictions are arithmetic.** They are the consequences of two numbers the manual gives. They find a slip in
  division and nothing about the device.
- **One hand.** The page was read, the predictions made and the model's assumptions chosen in the session that
  writes this, on the model that will take the task. The divisions were checked with a calculator after they were
  written down; one was wrong by one sample and is corrected, as the file says.
- **Nothing was measured.** The manual's 18.6 MHz is approximate in its own words.
