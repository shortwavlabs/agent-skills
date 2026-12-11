#!/usr/bin/env python3
"""Keep the code in the skill's Markdown identical to this harness, where it is built and tested.

A fenced block is tied to the harness by an HTML comment on the line before its opening fence:

    <!-- harness: sampler/src/Sampler.hpp -->      the whole file, without its "doc:begin"/"doc:end" lines
    <!-- harness: tests/snippets.cpp#config -->     the lines between "// doc:begin config" and "// doc:end config"

Every cpp block in SKILL.md and references/ must be tied.

    python3 sync_docs.py            check: exit 1 on a difference, a missing file or region, or an untied cpp block
    python3 sync_docs.py --write    rewrite the tied blocks from the harness, then check
    RACK_DIR=... python3 sync_docs.py --names
                                    also check that dsp::, simd::, math:: and other qualified names, and component
                                    class names in backticks, exist in the SDK headers or the harness sources (names
                                    the text says do not exist, or are deprecated, are allowed)
"""
import glob, os, re, sys

HARNESS = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HARNESS)
MARKER = re.compile(r"^\s*// doc:(begin|end) [\w-]+\s*$")
TIED = re.compile(r"<!-- harness: (\S+?) -->\n```(\w*)\n(.*?)^```", re.S | re.M)


def expected(ref):
    path, _, region = ref.partition("#")
    full = os.path.join(HARNESS, path)
    if not os.path.isfile(full):
        raise ValueError(f"no file {path}")
    text = open(full).read()
    if not region:
        return "\n".join(l for l in text.splitlines() if not MARKER.match(l)).strip("\n") + "\n"
    m = re.search(rf"^[ \t]*// doc:begin {re.escape(region)}\n(.*?)^[ \t]*// doc:end {re.escape(region)}$", text, re.S | re.M)
    if not m:
        raise ValueError(f"no region {region} in {path}")
    lines = [l for l in m.group(1).splitlines() if not MARKER.match(l)]
    depth = min(len(l) - len(l.lstrip("\t")) for l in lines if l.strip())  # the harness indents with tabs
    return "\n".join(l[depth:] if l.strip() else "" for l in lines).strip("\n") + "\n"


def docs():
    return [os.path.join(SKILL, "SKILL.md")] + sorted(glob.glob(os.path.join(SKILL, "references", "*.md")))


def sync(write):
    problems = []
    for path in docs():
        text = open(path).read()
        name = os.path.relpath(path, SKILL)

        def replace(m):
            try:
                want = expected(m.group(1))
            except ValueError as e:
                problems.append(f"{name}: {e}")
                return m.group(0)
            if m.group(3) != want:
                if not write:
                    problems.append(f"{name}: block tied to {m.group(1)} differs from the harness")
                return f"<!-- harness: {m.group(1)} -->\n```{m.group(2)}\n{want}```"
            return m.group(0)

        new = TIED.sub(replace, text)
        tied = {m.start(2) - 3 for m in TIED.finditer(new)}  # offsets of tied opening fences
        for m in re.finditer(r"^```cpp$", new, re.M):
            if m.start() not in tied:
                problems.append(f"{name}:{new[:m.start()].count(chr(10)) + 1}: cpp block not tied to the harness")
        if write and new != text:
            open(path, "w").write(new)
            print(f"updated {name}")
    return problems


def names():
    rack = os.environ.get("RACK_DIR")
    if not rack:
        return ["--names needs RACK_DIR"]
    # Names the harness itself defines (SnapshotBuffer, AsyncLoader...) count as known too.
    sources = glob.glob(os.path.join(rack, "include", "**", "*.hpp"), recursive=True) + \
        [p for p in glob.glob(os.path.join(HARNESS, "**", "*.[ch]pp"), recursive=True) if "/tests/" not in p]
    headers = "\n".join(open(p, errors="replace").read() for p in sources)
    problems = []
    absent = re.compile(r"\b(no|No|There is no)\b `|deprecated")
    component = ("Light", "Knob", "Port", "Screw", "Switch", "Button", "Slider", "Bezel", "Latch", "Rogan", "Davies",
                 "Trimpot", "CKSS", "CKD6", "NKK", "TL1105", "PB61303", "Filter", "Trigger", "Generator", "Limiter",
                 "Divider", "Buffer", "FFT")
    for path in docs():
        text = open(path).read()
        name = os.path.relpath(path, SKILL)
        candidates = [(m.start(), m.group(2)) for m in
                      re.finditer(r"\b(dsp|simd|math|string|settings|asset|system|app)::([A-Za-z_]\w*)", text)]
        if not name.endswith("manifest-reference.md"):  # its capitalized words are module tags
            candidates += [(m.start(), m.group(1)) for m in re.finditer(r"`([A-Z]\w+)(?:<[^`]*>)?`", text)
                           if any(k in m.group(1) for k in component) and not m.group(1).endswith("Id")
                           and not re.fullmatch(r"[A-Z0-9_]+", m.group(1))]
        for pos, word in candidates:
            if re.search(rf"\b{re.escape(word)}\b", headers):
                continue
            a, b = text.rfind("\n\n", 0, pos), text.find("\n\n", pos)
            if not absent.search(text[a if a >= 0 else 0: b if b >= 0 else len(text)]):
                problems.append(f"{name}:{text[:pos].count(chr(10)) + 1}: {word} is not in the SDK headers")
    return problems


if __name__ == "__main__":
    args = sys.argv[1:]
    if args and args[0] in ("-h", "--help"):
        print(__doc__)
        sys.exit(0)
    found = sync("--write" in args) if "--write" in args else []
    found += sync(False)
    if "--names" in args:
        found += names()
    for p in found:
        print("PROBLEM", p)
    print(f"{len(docs())} files checked: {'ok' if not found else f'{len(found)} problems'}")
    sys.exit(1 if found else 0)
