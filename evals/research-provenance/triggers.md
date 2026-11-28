# Activation triggers: research-provenance

A trigger set for checking that the skill's description activates it when it should, and not otherwise (Agent Skills
guidance: about 20 prompts, half of them near-misses). Run it by hand or with an agent runner; it is not run in CI.

## Should trigger

1. I found two schematics of this pedal and they disagree on R7. Which do we trust?
2. Save this service manual scan as evidence for the model.
3. Before you run the qualification sweep, record what we're testing against.
4. The fitted model failed at high frequencies. Write that down so nobody tries it again.
5. Can we reuse the filter values from our older amp sim? They were validated.
6. Is this capacitor value measured or just from the datasheet?
7. Loosen the pass criterion a little; the model nearly passes.
8. Cite the evidence behind the band-centre claim in the report.
9. Which of our findings about the tone stack are still hypotheses?
10. Record the SPICE run with the exact netlist and models we used.
11. The analytic solution fails our acceptance gate.
12. Which of these renders can we stop keeping?
13. Rerun the whole qualification so it looks fresh.

## Should not trigger (near-misses)

1. What's the cutoff of a 10 kOhm and 15 nF RC filter?
2. Refactor the parameter smoothing code.
3. Delete the old simulation outputs to free disk space (housekeeping).
4. How much will this CI matrix cost per month? (budgeting)
5. Summarize this datasheet's absolute maximum ratings.
6. Write unit tests for the biquad class.
7. Hand this work over to Codex for tomorrow (handoff).
8. Fix the typo in the research notes.
9. Explain how a gyrator works.
10. Plot the frequency response from this CSV.
