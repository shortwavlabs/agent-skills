#!/usr/bin/env python3
"""Writes, or checks, skills/dsp/references/sources.md from snippet-register.tsv.

  attribution.py           rewrite sources.md
  attribution.py --check   exit 1 if sources.md is not what the register gives

One row for each block of the skill as it was audited: the archive entry it rests on, whom that entry credits (as
the entry gives it; an entry that credits an e-mail address only is said to, and the address is not copied), any
licence or copyright statement in the entry, and what was done to the block. Standard library only.
"""
import csv
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE.parents[1] / "skills" / "dsp" / "references" / "sources.md"

HEAD = """# Sources and Attribution

Where the reference code of this skill comes from, whom it credits, and what was changed. Generated from the audit
register of this repository (`evals/dsp/snippet-register.tsv`); do not edit by hand.

## What is and is not established

- Most reference blocks are **adaptations of entries of the musicdsp.org archive** (source of the site:
  github.com/bdejong/musicdsp, read at revision `d7c8525`): renamed, wrapped in a class, abridged, often translated
  from another language. None is a copy of its entry. The seven biquad coefficient blocks follow the formulas of
  Robert Bristow-Johnson's Audio EQ Cookbook, which the archive carries as a file.
- **Credit** is given below as each entry gives it. Where an entry credits its contributor by e-mail address only,
  the table says so; the entry's page has the address.
- **Two different questions.** *Where a block came from* is answered below with the confidence the register has:
  an entry identified, or unresolved. *What may be done with it* is a separate question that this table does not
  answer. Identifying the entry, crediting its contributor, correcting the code or rewriting it in current C++
  does not settle it.
- **Licence.** The archive states no licence overall. Two of the entries below place their work in the public
  domain in their own words; one carries copyright notices in a comment. The others state nothing. That absence is
  recorded as an absence: no conclusion about rights is drawn here, and none should be read into a disposition.
- **Unresolved provenance.** For {unresolved} of the {total} audited blocks no entry could be tied to the block with
  confidence (marked below). They stay where they were; none was used as the basis of anything new.
- **Independent code.** Everything in `examples/`, and the blocks marked "independent" below, were written for this
  skill from the method, not adapted from the archive. The technical sources for the methods are named in each
  example file and in the decision references, which also say which sources were read and which are only named.
- **Where to start new work.** From `examples/` where one fits: independently written, tested, with a stated
  contract. The reference blocks are for understanding a method and for the cases the examples do not cover.

Dispositions: **keep** (unchanged, passes its check), **correct** (a defect repaired, original attribution kept),
**modernize** (same method, in current C++), **rewrite** (replaced by independent code), **remove** (taken out; the
section says why and what to use). {counts}.

## Blocks

| Block as audited | Archive entry | Credited in the entry | Statement in the entry | Disposition | Now | What was done |
|---|---|---|---|---|---|---|
"""


def text():
    with open(HERE / "snippet-register.tsv", newline="") as f:
        rows = list(csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE))
    cell = lambda s: s.replace("|", "/").strip()
    lines = []
    for r in rows:
        if r["entry"].startswith("files/"):
            entry = "Audio EQ Cookbook (a file of the archive)"
        elif r["entry"]:
            entry = f"[{r['entry']}]({r['entry_url']})"
        else:
            entry = "none identified"
        if r["provenance"] == "unresolved":
            entry += " (unresolved: " + cell(r["match"].split(":", 1)[0]) + ")"
        licence = r["licence_or_copyright_in_entry"]
        licence = "none" if licence in ("", "none stated", "none stated in the file") else cell(licence)[:120]
        now = "removed" if r["final"] == "remove" and r["now"] == r["block"] else ("same" if r["now"] == r["block"] else cell(r["now"]))
        lines.append(f"| `{r['block']}` | {entry} | {cell(r['credited_in_entry']) or 'none'} | {licence} | {r['final']} | {now} | {cell(r['done'])} |")
    order = ["keep", "correct", "modernize", "rewrite", "remove"]
    counts = ", ".join(f"{sum(r['final'] == k for r in rows)} {k}" for k in order)
    head = HEAD.format(unresolved=sum(r["provenance"] == "unresolved" for r in rows), total=len(rows), counts="Of " + str(len(rows)) + ": " + counts)
    return head + "\n".join(lines) + "\n"


if __name__ == "__main__":
    if "--check" in sys.argv:
        same = OUT.exists() and OUT.read_text() == text()
        print("sources.md is what the register gives" if same else "sources.md differs from the register")
        sys.exit(0 if same else 1)
    OUT.write_text(text())
