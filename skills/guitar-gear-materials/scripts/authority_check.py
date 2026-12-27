#!/usr/bin/env python3
"""Check that this skill's mirrors of Blender Components are the pinned bytes.

    python3 authority_check.py [--components PATH]     compare each mirror with its pinned digest, and with the checkout's file when one is given
    python3 authority_check.py --self-test             the same check without a checkout: what the repository's validator runs

Blender Components holds the authoritative copy of each file listed in blender_components_pin.json. A mirror here that
no longer has the pinned digest was edited in the wrong place: make the change in Blender Components, then copy the
file and update the pin.
"""
import hashlib, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__)); PIN = json.load(open(os.path.join(HERE, "blender_components_pin.json"), encoding="utf-8"))
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()


def check(root=None):
    bad = []
    for name, rec in sorted(PIN["mirrors"].items()):
        here = os.path.join(HERE, name)
        if not os.path.isfile(here): bad.append(f"{name}: the mirror is missing"); continue
        if sha(here) != rec["sha256"]: bad.append(f"{name}: differs from the pinned digest; change {rec['authority']} in Blender Components first, then mirror it and update the pin")
        if root:
            there = os.path.join(root, rec["authority"])
            if not os.path.isfile(there): bad.append(f"{name}: {rec['authority']} is not in the checkout")
            elif sha(there) != sha(here): bad.append(f"{name}: differs from the checkout's {rec['authority']} (is the checkout at the pinned commit?)")
    return bad


def main(argv):
    root = argv[argv.index("--components") + 1] if "--components" in argv and argv.index("--components") + 1 < len(argv) else None
    bad = check(root); wrong = len(PIN["commit"]) != 40 or not PIN["mirrors"]
    for b in bad: print("FAIL", b)
    if wrong: print("FAIL the pin names no full commit or no mirror")
    print(("authority_check self-test:" if "--self-test" in argv else "authority_check:"), "FAIL" if bad or wrong else "PASS", f"({len(PIN['mirrors'])} mirror(s) against {PIN['commit'][:12]})")
    return 1 if bad or wrong else 0


if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
