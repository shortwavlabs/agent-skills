#!/usr/bin/env python3
"""Fills, or checks, the columns of snippet-register.tsv that come from the archive the skill's code was adapted from.

  provenance.py ARCHIVE           rewrite those columns from the archive's entries
  provenance.py ARCHIVE --check   exit 1 if they differ from what the entries give

ARCHIVE is the `source` folder of the musicdsp.org repository (github.com/bdejong/musicdsp) at the revision recorded
as S7 in sources.tsv. It is not in this repository. For each row with an `entry`, this reads that entry and sets:
entry_url, entry_code_in, credited_in_entry, sources_named_in_entry, licence_or_copyright_in_entry, comments and
comments_about_errors. The other columns are written by hand and are left alone. E-mail addresses are never copied:
where an entry credits its contributor by address only, the column says so and the entry's page has it. Links are
not copied either: the entry has them.
Standard library only. No network.
"""
import csv
import pathlib
import re
import sys

REGISTER = pathlib.Path(__file__).resolve().parent / "snippet-register.tsv"
SITE = "https://www.musicdsp.org/en/latest/"
SOURCES = re.compile(r"https?://|\bpaper\b|\bAES\b|JAES|DAFx|ICMC|\bbook\b|thesis|article|based on|taken from|posted by|quoted from|"
                     r"by [A-Z][a-z]+ [A-Z]|Stilson|Smith|Dattorro|Zoelzer|Zölzer|Bristow|Chamberlin|Huovilainen|Tomisawa|Moorer|Schroeder", re.I)
LICENCE = re.compile(r"licen[sc]e|copyright|public domain|freeware|\bGPL\b|\bLGPL\b|\bBSD\b|\bMIT licen|\(c\) *(19|20)\d\d|©", re.I)
ERRORS = re.compile(r"\bbug|\berror|\bwrong|mistake|incorrect|\bfix|should be|correction|typo|doesn'?t work|does not work|unstable|blows? up|not correct", re.I)


def clean(line):
    line = re.sub(r"https?://\S+", "(link, in the entry)", re.sub(r"\s+", " ", line).strip())
    return re.sub(r"\S*@\S*", "(address)", line)[:150]


def facts(archive, entry):
    text = (archive / (entry + ".rst")).read_text(errors="replace")
    cut = text.find("\nComments\n")
    body, comments = (text[:cut], text[cut:]) if cut > 0 else (text, "")
    credit = re.search(r"\*\*Author or source:\*\*(.*)", body)
    credit = credit.group(1).strip() if credit else ""
    lines = [l for l in body.splitlines()[2:] if "Author or source" not in l]
    named = [clean(l) for l in lines if SOURCES.search(l) and "download:" not in l]
    parts = re.split(r"\n- \*\*Date\*\*", comments)[1:]
    where = lambda t, name: [f"{name}: {clean(l)}" for l in t.splitlines() if LICENCE.search(l)]
    licence = where(body, "entry") + where(comments, "comment")
    return {
        "entry_url": SITE + entry + ".html",
        "entry_code_in": ", ".join(sorted(set(re.findall(r"\.\. code-block:: *(\S+)\n(?: +:linenos:\n)? +:caption: code", body)))) or "none",
        "credited_in_entry": "not credited" if not credit else "by e-mail address only (not copied)" if "@" in credit and " " not in credit else clean(credit),
        "sources_named_in_entry": " / ".join(named[:3]) or "none",
        "licence_or_copyright_in_entry": " / ".join(licence[:3]) or "none stated",
        "comments": str(len(parts)),
        "comments_about_errors": str(sum(bool(ERRORS.search(p)) for p in parts)),
    }


def main():
    args = [a for a in sys.argv[1:] if a != "--check"]
    if len(args) != 1 or not pathlib.Path(args[0]).is_dir():
        print(__doc__, file=sys.stderr)
        return 2
    archive = pathlib.Path(args[0])
    with open(REGISTER, newline="") as f:
        reader = csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE)
        names, rows = reader.fieldnames, list(reader)
    different = 0
    for r in rows:
        if r["entry"] and not r["entry"].startswith("files/"):
            for k, v in facts(archive, r["entry"]).items():
                different += r[k] != v
                r[k] = v
    if "--check" in sys.argv:
        print("the archive columns are what the entries give" if not different else f"{different} cells differ from the entries")
        return 1 if different else 0
    with open(REGISTER, "w", newline="") as f:
        f.write("\t".join(names) + "\n")
        for r in rows:
            f.write("\t".join(r[n] for n in names) + "\n")
    print(f"{sum(bool(r['entry']) for r in rows)} rows with an entry; {different} cells changed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
