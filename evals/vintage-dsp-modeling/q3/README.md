# Q-3: from a service manual's page to a model

Begun on 2026-12-19, in a session on GLM 5.4. **Deferred the same day, in the closing phase.** There is no model,
no package for an analyst and no scorer. What exists is the reading of the manual, extended by the closing phase's
one bounded search, and the predictions, committed before any model is written and unchanged since.

Q-3 asks, in [qualification](../../../skills/vintage-dsp-modeling/references/qualification.md): given a service
manual's description of a processing element, derive a model; predictions written by hand and committed before any
model runs.

## What exists

| File | What it is |
|---|---|
| `element.md` | what the H3000 Service Manual says of its processing elements, with the page of each statement; what it does not say; and, from the closing phase, the pages 30, 36 and 37 that had not been located, a discrepancy between two of the manual's pages, and what the TMS32010's own guide says of an instruction's length |
| `predictions.json.txt` | seven predictions worked out by hand from those statements: the element's cycles per sample at each of the manual's two rates, whether a programme of a given length fits, and after how many samples one that does not fit is a whole sample late. Frozen on 2026-12-19, on the 4.65 MHz of page 27 |

The manual is a scan of 62 pages with no text layer. Pages 26 to 28 were rendered and read before the predictions
were written. The search of the closing phase located pages 30, 36 and 37 by reading the scan in order: its printed
page numbers do not match its table of contents.

## Why it is deferred

The owner's brief for the closing phase asked for one bounded search for the missing documentation and for the
TMS320C1x User's Guide, and for the study to be deferred, its questions recorded, if the necessary sources could not
be located. The search found the manual's missing pages within the scan, and found the User's Guide, SPRU013. It did
not find what a model needs in order to be more than a time budget:

- **Which clock an element runs at.** Page 27 says about 18.6 MHz; page 30 says 18.35 MHz. Both are in the manual and
  neither is withdrawn.
- **How a programme reaches an element.** Page 30 says a reset is asserted whenever the Brain loads one through the
  application ROMs, and that the boot ROMs hold a short routine that loads address and data. In what order, and what
  the element runs meanwhile, no page read says.
- **When a value written by the Brain reaches an element's audio.** Pages 36 and 37 name the mailboxes and every
  read and write line. The handshake between a write and the element's next sample is not stated on them.
- **How the three elements divide the work.** Page 27 requires them to run on the same clock cycle; no page read
  says which element processes which sample.
- **Which overflow mode the element's programmes set.** That is in the programmes, and an image is not authorized in
  this round.

These are on the [research agenda](../../../skills/vintage-dsp-modeling/references/research-agenda.md) now. They do
not block the closing of the development phase, and this record does not resume the study.

## What the search changed

**A discrepancy that matters.** On 4.65 MHz a programme of 105 cycles fits in a 44.1 kHz sample; on 4.5875 MHz it
does not. The frozen predictions stand as committed. What they become on the other clock was worked out by hand
here, and no model was run on either:

| Prediction | On 4.65 MHz, frozen | On 4.5875 MHz, by hand |
|---|---|---|
| P1: cycles per sample at 44.1 kHz | 105.44: 105 whole, 19,500 left over each second | 104.02: 104 whole, 1,100 left over |
| P2: cycles per sample at 22.05 kHz | 210.88: 210 whole, 19,500 left over | 208.05: 208 whole, 1,100 left over |
| P3: the clock divided by four | 4,650,000 Hz | 4,587,500 Hz |
| P4: a programme of 105 cycles at 44.1 kHz | fits | does not fit; 104 cycles fits |
| P5: a programme one cycle too long | 106 cycles: one sample late after 190 samples | 105 cycles: after 107 |
| P6: a programme of 210 cycles at 22.05 kHz | fits | does not fit; 208 cycles fits |
| P7: a programme one cycle too long | 211 cycles: after 1824 samples | 209 cycles: after 219 |

**The assumption has a source, and a limit.** The predictions assume that an element performs one instruction in one
period of its divided-by-four clock. The User's Guide states that clock's relation to the crystal and shows one
instruction begun in each of its periods; and its summary table gives two cycles to each branch, to CALA, RET, IN
and OUT, and three to TBLR and TBLW. A model counts each instruction's cycles. The frozen predictions are arithmetic
on cycles and are unaffected. Details are in [element.md](element.md).

## What a resumption needs

1. A clock: a note on the schematic, the crystal's marking, or a measurement on a unit. Until then, two time budgets,
   one per clock, each named for its page.
2. The handshake of the mailboxes, from the manual if a page states it, or from the Brain's programme: which needs
   an image, and authorization for it.
3. Then the model, counting cycles per instruction, run on the frozen predictions, each recorded as met or missed.
   A prediction is not edited to meet the model.
4. The analyst's task and the scorer, frozen from the model once it has met the predictions.

## Limits

- **The predictions are arithmetic.** They are the consequences of two numbers the manual gives. They find a slip in
  division and nothing about the device.
- **One hand.** The pages were read, the predictions made and the model's assumptions chosen in the session that
  writes this, on the model that will take the task. The divisions were checked after they were written down; one of
  the frozen seven was wrong by one sample and is corrected, as the file says. The right-hand column of the table
  above was checked the same way, and each value is as worked out.
- **Nothing was measured.** Both of the manual's clocks are its own: one approximate in its words, one exact in its
  words, and 1.4% apart.
