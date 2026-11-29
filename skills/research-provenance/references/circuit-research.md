# Worked examples: circuit research

Typical situations in analog-circuit research for audio products (pedals, equalizers, preamps), and how the register
records them. Values are illustrative, not results.

## Contents
- [Two schematic revisions disagree](#two-schematic-revisions-disagree)
- [A datasheet and a measurement disagree](#a-datasheet-and-a-measurement-disagree)
- [A value read from a photograph](#a-value-read-from-a-photograph)
- [A SPICE reference run](#a-spice-reference-run)
- [Qualifying a model against held-out evidence](#qualifying-a-model-against-held-out-evidence)
- [A failed experiment](#a-failed-experiment)
- [Reusing an earlier product's work](#reusing-an-earlier-products-work)

## Two schematic revisions disagree

An early production drawing shows 0.047 uF for one band's capacitor; a later reissue schematic shows 0.033 uF.

```bash
python3 $P source add docs/drawing-1977.pdf --type schematic --title "Production drawing" \
          --origin "owner's archive" --revision "dated 1977"                                   # S1
python3 $P source add docs/reissue.pdf --type schematic --title "Reissue schematic" \
          --origin "https://example.com/reissue.pdf" --no-copy --notes "licence forbids a copy" # S2
python3 $P finding add --class documented --basis S1 --label VERIFIED --statement "C12 is 0.047 uF (1977 drawing)"
python3 $P finding add --class documented --basis S2 --label VERIFIED --contradicts F1 \
          --statement "C12 is 0.033 uF (reissue)"
```

Both stay open. A measurement of an original unit resolves it (next section, or an LCR reading registered as a
measurement source), then the reissue value is superseded with the reason "differs from original production". The
reissue is not wrong as a document: it documents another circuit.

## A datasheet and a measurement disagree

The datasheet states a typical slew rate; a bench capture of the actual part in circuit shows a lower one.

- The datasheet value is **documented** (basis: the datasheet, with its revision).
- The capture is a **measurement** source; the measured value is **measured**, with limitations ("one part, one
  supply voltage, room temperature").
- They do not necessarily contradict: "typical" is not a guarantee. Record the contradiction only if the claims are
  incompatible; otherwise record the measured finding with its limitation and keep both.

## A value read from a photograph

A resistor's colour bands read from a board photograph: **inferred**, with the photograph as its basis and the reading
as a premise. Limitations: lighting, faded bands, a possible later repair. It does not become documented by being
written down, and it does not become measured until someone measures the part.

## A SPICE reference run

The SPICE reference (`spice-circuit-modeling`) is a run: the netlist and model libraries are configuration and inputs
by digest, and the simulator version is recorded explicitly.

```bash
python3 $P run start --purpose exploratory --question "Frequency response of band 3 at full boost" \
          --config spice/eq.cir --input spice/models --input S1 --tool "ngspice-47" \
          --estimate wall_hours=0.001:0.01 --basis "a 3 s pilot" --class evidence --slug band3-ac \
          -- ngspice -b -r out/band3.raw spice/eq.cir
# run it (or `budget.py run` to measure it), then:
python3 $P run finish <run id> --status completed --verdict pass --output out/band3.raw --cost wall_hours=0.002
python3 $P finding add --class measured --basis <run id> --status accepted --label VERIFIED \
          --statement "The SPICE reference puts band 3's centre at 1.02 kHz"
```

"Measured" here means measured from the reference simulation, which models the documented circuit. Its limitations
say so: a SPICE result is evidence about the netlist and models, not about a physical unit.

## Qualifying a model against held-out evidence

A DSP model is fitted against the SPICE reference, then qualified. Qualifying it against the same reference output
proves only that the fit converged. Freeze the criteria (commit them), and qualify against evidence not used in the
fit: a bench capture of an original unit, or a reference at settings not used for fitting.

```bash
git add criteria/band-model.md && git commit -m "Freeze band-model criteria"
python3 $P run start --purpose qualification --question "Does the band model meet its criteria?" \
          --criteria criteria/band-model.md --held-out S7 --qualifies F12 --slug band-model-qual \
          -- python3 tools/compare.py --model build/model --capture S7
```

`check` reports the run if any of its inputs appears in F12's lineage.

## A failed experiment

A cheaper solver is tried and diverges above 20 kHz. Finish the run as `failed` with its verdict and keep the
manifest; record the accepted negative result ("the explicit solver diverges above 20 kHz at 48 kHz sample rate")
with that run as its basis; reject the hypothesis that motivated it, with the reason. The next agent does not try it
again blind.

## Reusing an earlier product's work

An earlier product implemented a similar circuit. Its DSP code is not circuit evidence: register it as a `code`
source if it is consulted, and anything taken from it is **inferred** at best, with limitations ("implementation
choices, not the original circuit"). Start the new model from the original circuit evidence (drawings, measurements
of original units), and `cite` any earlier finding before building on it: it reads as REPORTED until its sources and
runs re-verify.
