#!/usr/bin/env python3
"""Catalogue the firmware archive from a saved copy of its index page. Metadata only: it opens no archive.

    python3 evals/dsp/inventory.py INDEX.html            write archive-inventory.csv beside this file, print a summary
    python3 evals/dsp/inventory.py INDEX.html --check    compare with the committed CSV; exit 1 if it differs
    python3 evals/dsp/inventory.py --self-test           the parsing rules against small fixtures

INDEX.html is the page named in sources.tsv (S1), saved by hand; it is not committed. Its SHA-256 must be the one
recorded in sources.tsv, or the run stops: another copy of the page is another inventory.

Everything this derives from a file name (manufacturer, device, version, category, what the archive holds) is an
inference from that name and says so in `basis`. Processor, memory and year columns are `unknown` unless devices.tsv
has a row with a cited source for the device. Standard library only.
"""

from __future__ import annotations

import csv
import hashlib
import html
import io
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "archive-inventory.csv"
DEVICES = HERE / "devices.tsv"
SOURCES = HERE / "sources.tsv"

# Longest alias wins. Matching is on the name in lower case with "_" and "-" read as spaces, and also with every
# separator removed, so "Korg01rw" and "EnsoniqZRv300" are found (marked low). A name that matches nothing keeps its
# first word, marked "first word": often a real small maker, sometimes a model name.
MANUFACTURERS = {
    "Access": ["access"], "ADA": ["ada"], "Akai": ["akai", "mpc60"], "Alesis": ["alesis", "microverb", "qs6.2"],
    "AMS": ["ams", "dmx 15 80"], "ARP": ["arp"], "ART": ["art"], "Behringer": ["behringer"], "Boss": ["boss"],
    "Böhm": ["bohm", "boehm", "dr bohm"], "Casio": ["casio"], "Clavia": ["clavia", "nord"], "Crumar": ["crumar", "lem crumar"],
    "Digitech": ["digitech"], "Doepfer": ["doepfer"], "Dynacord": ["dynacord", "dynachord", "auslese"],
    "E-mu": ["e mu", "emu", "emulator", "emax", "proteus", "sp12"], "Elka": ["elka", "synthex"],
    "Ensoniq": ["ensoniq", "kpc2", "sqr", "zr76"], "Eventide": ["eventide", "h3000", "h3000se", "h3500"],
    "Fairlight": ["fairlight"], "Generalmusic": ["generalmusic", "gem"], "Kawai": ["kawai", "sx240"],
    "Korg": ["korg"], "Kurzweil": ["kurzweil", "kurz", "k2000roms", "kurzsetup"], "Lexicon": ["lexicon"],
    "Line 6": ["line6"], "Linn": ["linn", "linndrum"], "Moog": ["moog"],
    "MOTU": ["motu", "mark of the unicorn", "moto midi"], "Novation": ["novation", "super bass station"],
    "Oberheim": ["oberheim", "ob xa", "matrix 1000", "stock dmx", "standard dmx"], "Peavey": ["peavey"],
    "PPG": ["ppg", "palm product"], "Quasimidi": ["quasimidi"],
    "Roland": ["roland", "pg 1000", "jp8000", "jp8080", "u 20 firmware", "dj 70", "dj70"],
    "Sequential": ["sequential", "sci", "prophet", "sixtrack"], "Siel": ["siel"], "Simmons": ["simmons"],
    "Solton": ["solton"], "Sony": ["sony"], "TC": ["tc"], "Waldorf": ["waldorf", "microwave"],
    "Yamaha": ["yamaha", "yahama", "dx7", "rex50", "psr2000roms"], "Zoom": ["zoom"],
}

# What kind of device, from words in the name. Checked in this order; the first that matches wins.
CATEGORIES = [
    ("documentation", r"\b(schematic|service manual|manuals?\b|changelog|auslese)"),
    ("effects processor", r"verb|midifex|\bwedge\b|\blexicon\b|eventide|h3000|h3500|h949|\bart\b|\bams\b|dmx 15|"
                          r"\bada\b|digitech|\bboss\b|srv ?2000|dep 5|sde ?330|gx 700|spx|yamaha rev ?[57]\b|rex ?50|deq7|"
                          r"dsr 1000|sony|\bzoom\b|drv 1000|korg a2|korg sas|ensoniq dp|behringer (dsp|rev|v amp|lx|dcx)|"
                          r"line6|\btc\b|quantec|ursa ?major|\bbel\b|electrospace|klark|drp20|dls 300|rocktron|"
                          r"ceq28|orban|\bdbx\b|drawmer|viscount efx|audio centron|gallien|vocalist|jamman|vortex"),
    ("drum machine", r"drum|\btr \d|\bdmx\b|\bdx\b|linn|\bhr16|\bsr16|\bd4\b|\bdm5|dm pro|\brx ?\d|\bry30|\bxr10|"
                     r"\br ?8\b|r100|\br50\b|ddd|kr ?55|cr 78|sp ?12|sp1200|\btom\b|sds9|rz 1|airbase|xbase|procussion|"
                     r"mpc|percus"),
    ("sampler", r"\bs\d{3,4}|\bs \d{2,4}|cd ?3000|\bz4|emax|emulator|\besi|\beps|asr|mirage|fz 1|dss 1|dsm 1|"
                r"prophet (2000|2002|3000)|\ba[345]000|fairlight|\bw 30\b|mks 100|\bsp 700|x7000|dpx|akai s|sampler"),
    ("sequencer or MIDI utility", r"mmt8|\bmc ?\d|\bqx\d|\bq ?80|\bmsb\b|midi ?(express|timepiece|temp|sport|bay)|mtp|"
                                  r"unitor|studio (64|128)|fcb1010|bcf2000|bcr2000|pc1600|datadisk|sequencer|"
                                  r"doctor click|portman|kenton|pg ?(200|1000)|drehbank|regelwerk|control ?(24|freak)"),
]

# What the archive holds, from words in the name. Inferred: no archive was opened.
CONTENTS = [
    ("documentation", r"schematic|service manual|\bmanuals?\b|changelog|\bdoc\b|auslese"),
    ("programmable logic dump", r"\b(pals?|gals?|plds?|pal\d+\w*|epm\d+)\b"),
    ("sample ROM", r"sound ?roms?|\bpcm\b|wave ?roms?|waveform|sample ?roms?|sounds? eprom|\bwav(hi|lo|es)\b|voice ?rom|"
                   r"cymbals|chip data"),
    ("preset or parameter ROM", r"preset|cartridge|factory reset|setup|pattern rom|program roms"),
    ("disk image", r"disks? image"),
    ("bootloader", r"\bboot\b"),
    ("third-party firmware", r"\bcfw\b|\(cfw|tauntek|gligli|vailixi|vimana|oled|patched|grey matter|gray ?matter|"
                             r"\be!|kiwi|musitronics|newcode|mansell"),
    ("source code", r"(?<!moog )\bsource$|unrelease"),
    ("vendor update bundle", r"firmware_updates|update kit|flash update|via midi"),
]

VERSION = re.compile(
    r"(?:\b(?:os ?)?v(?:er(?:sion)?)?\.? ?(\d+(?:[. ]\d{1,2}){0,3}[a-z]?)\b)"   # v1.04, Version 1.2, OSv2.00, V2_0
    r"|(?:\brev(?:ision)?\.? ?([a-z0-9]+(?:\.\d+)?)\b)"                       # Rev 2.0, Rev K
    r"|(?:(?<![\w.])(\d{1,2}\.\d{1,2}[a-z]?)(?![\w.]))", re.I)                 # a bare 2.14
NOISE = re.compile(
    r"\b(eproms?|eeproms?|firmware|roms?|os|bin|hex|update|latest|version|unknown|various|the|and|for|with|from|"
    r"files?|set|image|dump|original|verified|fixed|corrected|binary|binaries|mcu|cpu|ic ?u?\d+\w*|u\d+|"
    r"sounds?|voice|board|control|main|schematics?|manuals?|service|pcm|waveroms?|extra|low|high|upper|lower|"
    r"factory|card|kit|bios|mask|"
    r"(am|tms|hn|nec ?d|m|at|w|msm|nm|mbm|cat)?2[79][cef]?\d{2,4}\w*)\b", re.I)


def clean(name: str) -> str:
    name = re.sub(r"(\.(zip|rar|7z|bin))+_?$", "", name, flags=re.I)
    return re.sub(r"[\s_\-]+", " ", name).strip().lower()


def manufacturer(name: str):
    """(manufacturer, rest of the name, confidence)."""
    low = clean(name)
    squeezed = low.replace(" ", "")
    best = None
    for maker, aliases in MANUFACTURERS.items():
        for alias in aliases:
            if low == alias or low.startswith(alias + " "):
                cand = (len(alias), maker, low[len(alias):].strip(), "medium")
            elif squeezed.startswith(alias.replace(" ", "")) and len(alias) >= 4:
                cand = (len(alias) - 0.5, maker, squeezed[len(alias.replace(" ", "")):], "low")
            else:
                continue
            if best is None or cand[0] > best[0]:
                best = cand
    if best:
        return best[1], best[2], best[3]
    first, _, rest = low.partition(" ")
    return first, rest, "first word"


def version(name: str) -> str:
    found = [None, None, None]                      # an explicit v wins over "rev", and that over a bare number
    for m in VERSION.finditer(clean(name)):
        for i, g in enumerate(m.groups()):
            if g and found[i] is None:
                found[i] = g
    best = next((g for g in found if g), None)
    return best.replace(" ", ".") if best else "unknown"


def device_key(rest: str) -> str:
    rest = re.sub(r"[\(\[].*?[\)\]]", " ", rest)
    rest = VERSION.sub(" ", rest)
    rest = NOISE.sub(" ", rest)
    rest = re.sub(r"\b\d{2}[ ./]\d{2}[ ./]\d{2,4}\b|\b(19|20)\d{6}\b", " ", rest)
    return re.sub(r"[^a-z0-9]+", "", rest)[:24]


def first_match(table, text: str, default: str) -> str:
    for label, pattern in table:
        if re.search(pattern, text, re.I):
            return label
    return default


def size_kb(text: str):
    m = re.match(r"([\d.]+)\s*(bytes|KB|MB|GB)", text.strip(), re.I)
    if not m:
        return None
    return round(float(m.group(1)) * {"bytes": 1 / 1024, "kb": 1, "mb": 1024, "gb": 1048576}[m.group(2).lower()], 2)


def parse(page: str):
    """Rows of the folder listing, and the contributor credits of the dated update tables above it."""
    cut = page.find("easyfolderlisting")
    if cut < 0:
        raise SystemExit("no folder listing in this page")
    listing = re.findall(r'<a\s+href="([^"]+)">(.*?)</a>\s*</td>\s*<td[^>]*>([^<]*)</td>', page[cut:], flags=re.S)
    credits = {}
    date = "unknown"
    for m in re.finditer(r"(\d\d/\d\d/\d{4})|<tr>\s*<td>(.*?)</td>\s*<td>(.*?)</td>", page[:cut], flags=re.S):
        if m.group(1):
            date = m.group(1)
        else:
            strip = lambda s: html.unescape(re.sub(r"<[^>]+>", "", s)).strip()
            credits.setdefault(clean(strip(m.group(2))), (strip(m.group(3)) or "unknown", date))
    return [(html.unescape(name).strip(), size) for _, name, size in listing], credits


def load_devices():
    rows = []
    with DEVICES.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            rows.append((re.compile(row["match"], re.I), row))
    return rows


FIELDS = ["filename", "size_kb", "manufacturer", "manufacturer_confidence", "device_key", "version", "category",
          "contents_from_name", "contributor", "listed_in_update", "entries_same_device", "same_device_and_version",
          "year", "control_processor", "audio_dsp", "memory", "firmware_relation", "evidence", "confidence", "basis"]


def build(page: str):
    listing, credits = parse(page)
    devices = load_devices()
    rows = []
    for name, size in listing:
        maker, rest, conf = manufacturer(name)
        low = clean(name)
        row = {
            "filename": name, "size_kb": size_kb(size) if size_kb(size) is not None else "unknown",
            "manufacturer": maker, "manufacturer_confidence": conf, "device_key": device_key(rest) or "unknown",
            "version": version(name), "category": first_match(CATEGORIES, low, "instrument or other"),
            "contents_from_name": first_match(CONTENTS, low, "unknown"),
            "contributor": credits.get(low, ("unknown", "unknown"))[0],
            "listed_in_update": credits.get(low, ("unknown", "unknown"))[1],
            "year": "unknown", "control_processor": "unknown", "audio_dsp": "unknown", "memory": "unknown",
            "firmware_relation": "unknown", "evidence": "none", "confidence": "low",
            "basis": "file name only",
        }
        for pattern, dev in devices:
            if pattern.search(low):
                for k in ("year", "control_processor", "audio_dsp", "memory", "firmware_relation"):
                    row[k] = dev[k]
                row["evidence"], row["confidence"] = dev["source"], dev["confidence"]
                row["basis"] = "file name; hardware columns from devices.tsv"
                break
        rows.append(row)
    same_device, same_version = {}, {}
    for r in rows:
        k = (r["manufacturer"], r["device_key"])
        same_device[k] = same_device.get(k, 0) + 1
        same_version[k + (r["version"],)] = same_version.get(k + (r["version"],), 0) + 1
    for r in rows:
        k = (r["manufacturer"], r["device_key"])
        r["entries_same_device"] = same_device[k]
        r["same_device_and_version"] = "yes" if r["version"] != "unknown" and same_version[k + (r["version"],)] > 1 else "no"
    return rows


def render(rows) -> str:
    out = io.StringIO()
    w = csv.DictWriter(out, FIELDS, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return out.getvalue()


def summary(rows) -> str:
    def count(key):
        c = {}
        for r in rows:
            c[r[key]] = c.get(r[key], 0) + 1
        return sorted(c.items(), key=lambda kv: (-kv[1], kv[0]))
    known = [r["size_kb"] for r in rows if r["size_kb"] != "unknown"]
    lines = [f"entries: {len(rows)}",
             f"device keys (manufacturer + normalized model): {len({(r['manufacturer'], r['device_key']) for r in rows})}",
             f"manufacturer names: {len({r['manufacturer'] for r in rows})}, of which matched to no alias: "
             f"{len({r['manufacturer'] for r in rows if r['manufacturer'] not in MANUFACTURERS})}",
             f"listed size: {sum(known) / 1024:.1f} MB over {len(known)} entries; {len(rows) - len(known)} without a size",
             f"entries with a contributor credit: {sum(r['contributor'] != 'unknown' for r in rows)}",
             f"entries with a sourced hardware row: {sum(r['evidence'] != 'none' for r in rows)}",
             f"same device and version more than once: {sum(r['same_device_and_version'] == 'yes' for r in rows)}"]
    for key in ("category", "contents_from_name"):
        lines.append(key + ": " + "; ".join(f"{k} {v}" for k, v in count(key)))
    lines.append("largest manufacturers: " + "; ".join(f"{k} {v}" for k, v in count("manufacturer")[:15]))
    return "\n".join(lines)


def expected_digest() -> str:
    for line in SOURCES.read_text(encoding="utf-8").splitlines():
        if line.startswith("S1\t"):
            m = re.search(r"sha256:([0-9a-f]{64})", line)
            if m:
                return m.group(1)
    raise SystemExit("sources.tsv has no S1 row with a sha256")


def self_test() -> int:
    failures = []

    def expect(what, got, want):
        if got != want:
            failures.append(f"{what}: got {got!r}, wanted {want!r}")

    expect("alias", manufacturer("Lexicon_PCM70_V2_0.zip")[:2], ("Lexicon", "pcm70 v2 0"))
    expect("squeezed alias", manufacturer("Korg01rw_rack-fw62.zip")[0::2], ("Korg", "low"))
    expect("model alias", manufacturer("H3000 High Tide.zip")[0], "Eventide")
    expect("no alias", manufacturer("Quantec qrs.zip")[0::2], ("quantec", "first word"))
    expect("version v", version("Alesis MIDIVerb 4 v103 EPROM Firmware.zip"), "103")
    expect("version dotted", version("ADA MP-1 2.01.zip"), "2.01")
    expect("version underscores", (version("Lexicon_PCM70_V2_0.zip"), device_key("pcm70 v2 0")), ("2.0", "pcm70"))
    expect("v before rev", version("JLCooper-MSB-Plus-Rev2-v2.01-_2732A_.zip"), "2.01")
    expect("version none", version("Yamaha SPX90.zip"), "unknown")
    expect("same device", device_key("midiverb 4 v103 eprom firmware"), device_key("midiverb 4 (1.04) [27c256]"))
    expect("different device", device_key("pcm70 v2 0") == device_key("pcm80 v1.00"), False)
    expect("category", first_match(CATEGORIES, clean("Roland SRV-2000 - Version 1.2"), "x"), "effects processor")
    expect("contents", first_match(CONTENTS, clean("Roland TR-707 sound ROMs"), "x"), "sample ROM")
    expect("a model called Source", first_match(CONTENTS, clean("Moog Source - v3.3"), "unknown"), "unknown")
    expect("contents default", first_match(CONTENTS, clean("Yamaha SPX90"), "unknown"), "unknown")
    expect("size", (size_kb("717 bytes"), size_kb("1.5 MB"), size_kb("?")), (0.7, 1536.0, None))
    page = ('<p>01/02/2020:</p><table><tr><td>Maker_Thing_v1.zip</td><td>A. Person</td></tr></table>'
            '<table class="easyfolderlisting"><tr><td><a  href="x/Maker_Thing_v1.zip">Maker_Thing_v1.zip</a></td>'
            '<td>2 KB</td></tr><tr><td><a  href="x/Other.zip">Other.zip</a></td><td>? </td></tr></table>')
    listing, credits = parse(page)
    expect("listing", listing, [("Maker_Thing_v1.zip", "2 KB"), ("Other.zip", "? ")])
    expect("credit", credits, {"maker thing v1": ("A. Person", "01/02/2020")})
    for line in failures:
        print("FAIL", line)
    print(f"self-test: {'failed' if failures else 'passed'}")
    return 1 if failures else 0


def main(argv) -> int:
    if argv == ["--self-test"]:
        return self_test()
    if not argv or argv[0].startswith("-") or argv[1:] not in ([], ["--check"]):
        print(__doc__)
        return 2
    data = Path(argv[0]).read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    if digest != expected_digest():
        print(f"this page is sha256:{digest}, and sources.tsv records another: not the catalogued copy")
        return 1
    rows = build(data.decode("utf-8", errors="replace"))
    text = render(rows)
    if argv[1:] == ["--check"]:
        same = OUT.exists() and OUT.read_text(encoding="utf-8") == text
        print("archive-inventory.csv is " + ("what this page gives" if same else "NOT what this page gives"))
        return 0 if same else 1
    OUT.write_text(text, encoding="utf-8")
    print(summary(rows))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
