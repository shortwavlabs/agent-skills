#!/usr/bin/env python3
"""One command from a product specification to a checked Blender master and, on request, its runtime assets.

    python3 bc_product.py SPEC --out DIR [--runtime] [--optimize] [--master-materials] [--profile FILE]
                               [--layers VIEW] [--render] [--assets DIR] [--components PATH] [--dry-run]
                               [--allow-other-revision] [--replace]
    python3 bc_product.py --doctor [--components PATH]
    python3 bc_product.py --self-test

It runs Blender Components (the authoritative implementation; see blender_components_pin.json beside this file) and
adds nothing of its own: every step is one `pedal` command of that checkout, in the order below, and the first step
that fails ends the run with that command's own problems. The checkout is found from --components or the
BLENDER_COMPONENTS environment variable, and must be at the pinned commit or a descendant of it. A second run into
the same DIR needs --replace: the build does not overwrite an output.

    validate   the specification is checked (pure Python)
    layout     DIR/layout.svg: where everything lies, before anything is built (pure Python)
    resolve    DIR/plan.json (pure Python)
    build      DIR/output: the editable Blender master, product.blend (Blender)
    check      the built output against its plan (Blender)
    render     --render: preview renders of the plan's views (Blender, path traced)
    export     --runtime: DIR/runtime, the GLB, its contract, manifest and validation (Blender). Baked materials
               are the asset to look at and ship; their time depends on geometry, texture sizes and the machine.
               --master-materials is a structural export in seconds, with constants where a material is procedural
    layers     --layers VIEW: DIR/layers_VIEW, 2D compositing layers of one view and their recomposition check

DIR/product_run.json records the checkout as it was found (its actual commit, whether that descends from the pin,
and whether its working tree was clean) and each step: its command, status and seconds. The record is a local one:
paths under DIR, the checkout and the home folder are shortened (DIR, BLENDER_COMPONENTS, ~; a path elsewhere is
kept as given), and DIR/.gitignore is given a line that keeps the record out of Git. Nothing is installed, and nothing outside DIR is written. Blender steps go through that checkout's own storage
guard when it is set up.
"""
import json, os, subprocess, sys, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__)); PIN = json.load(open(os.path.join(HERE, "blender_components_pin.json"), encoding="utf-8"))
FLAGS = ("--runtime", "--optimize", "--master-materials", "--render", "--dry-run", "--allow-other-revision", "--replace", "--doctor", "--self-test")
VALUES = ("--out", "--profile", "--layers", "--assets", "--components")


def parse(argv):
    pos, opt = [], {}; i = 0
    while i < len(argv):
        a = argv[i]
        if a in FLAGS: opt[a] = True
        elif a in VALUES:
            if i + 1 >= len(argv): raise ValueError(f"{a} needs a value")
            opt[a] = argv[i + 1]; i += 1
        elif a.startswith("-"): raise ValueError(f"unknown option {a}")
        else: pos.append(a)
        i += 1
    return pos, opt


def revision(root):
    """(HEAD of the checkout, whether it is the pinned commit or a descendant of it), or (None, False) when git cannot say."""
    try:
        head = subprocess.run(["git", "-C", root, "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
        return head, subprocess.run(["git", "-C", root, "merge-base", "--is-ancestor", PIN["commit"], head], capture_output=True).returncode == 0
    except (OSError, subprocess.CalledProcessError): return None, False


def found(root):
    """The checkout as it is: its commit, whether that is the pin or a descendant, and its working tree."""
    head, ok = revision(root); state = dict(commit=head, descends_from_pin=ok, working_tree="unknown")
    try: lines = subprocess.run(["git", "-C", root, "status", "--porcelain"], capture_output=True, text=True, check=True).stdout.splitlines()
    except (OSError, subprocess.CalledProcessError): return state
    changed = sum(1 for l in lines if not l.startswith("??")); untracked = len(lines) - changed
    state.update(working_tree="modified" if changed else "clean", changed_files=changed, untracked_files=untracked); return state


def portable(text, out, root):
    """The text with DIR, the checkout and the home folder shortened, longest first. A path elsewhere is kept as given."""
    for path, name in sorted(((out, "DIR"), (root, "BLENDER_COMPONENTS"), (os.path.expanduser("~"), "~")), key=lambda p: -len(p[0])):
        if path and path != os.sep: text = text.replace(path, name)
    return text


def keep_out_of_git(out):
    """DIR/.gitignore names the run record, whatever else it holds."""
    path = os.path.join(out, ".gitignore"); have = open(path, encoding="utf-8").read() if os.path.isfile(path) else ""
    if "product_run.json" not in have.split():
        with open(path, "a", encoding="utf-8") as f: f.write(("" if not have or have.endswith("\n") else "\n") + "# a local run record of bc_product.py: not for Git\nproduct_run.json\n")


def locate(opt, rev=revision):
    """(the checkout's root, None) or (None, why not)."""
    root = opt.get("--components") or os.environ.get("BLENDER_COMPONENTS")
    if not root: return None, "no checkout named: pass --components PATH or set BLENDER_COMPONENTS (repository: " + PIN["repository"] + ", " + PIN["visibility"] + ")"
    root = os.path.abspath(os.path.expanduser(root))
    if not os.path.isfile(os.path.join(root, "pedal")): return None, f"{root} holds no `pedal` command: it is not a Blender Components checkout"
    head, ok = rev(root)
    if not ok and not opt.get("--allow-other-revision"):
        return None, f"the checkout is at {head or 'an unknown revision'}, which is not the pinned commit {PIN['commit'][:12]} or a descendant of it; check it out, or pass --allow-other-revision and expect differences from the skill's text"
    return root, None


def steps(spec, out, opt):
    """[(name, arguments of `pedal`)], in order."""
    plan, built = os.path.join(out, "plan.json"), os.path.join(out, "output"); rep = ["--replace"] if opt.get("--replace") else []
    s = [("validate", ["validate", spec]), ("layout", ["layout", spec, "--svg", os.path.join(out, "layout.svg")]), ("resolve", ["resolve", spec, "-o", plan]), ("build", ["build", plan, "-o", built] + rep), ("check", ["check", built])]
    if opt.get("--render"): s.append(("render", ["render", built, "--preview"] + rep))
    if opt.get("--runtime"):
        a = ["export", built, "-o", os.path.join(out, "runtime")] + rep
        if opt.get("--master-materials"): a += ["--materials", "master"]
        if opt.get("--optimize"): a.append("--optimize")
        if opt.get("--profile"): a += ["--profile", os.path.abspath(opt["--profile"])]      # the command runs in the checkout: a relative path would be read there
        s.append(("export", a))
    if opt.get("--layers"): s.append(("layers", ["export", built, "--layers", os.path.join(out, "layers_" + opt["--layers"]), "--view", opt["--layers"]] + rep))
    return s


def run(spec, out, opt, root, call=None, state=found):
    """Run the steps; returns (exit status, the record)."""
    call = call or (lambda argv, env: subprocess.run(argv, capture_output=True, text=True, env=env, cwd=root))
    env = dict(os.environ); record = dict(kind="product-run", specification=os.path.basename(spec), authority=dict(repository=PIN["repository"], pinned=PIN["commit"]), checkout=state(root), steps=[])
    if opt.get("--assets"): env["PEDAL_ASSETS"] = os.path.abspath(opt["--assets"])
    status = 0
    if not opt.get("--dry-run"): os.makedirs(out, exist_ok=True)
    for name, args in steps(spec, out, opt):
        argv = [sys.executable, "-B", os.path.join(root, "pedal")] + args; shown = "pedal " + " ".join(args)
        if opt.get("--dry-run"): print(shown); record["steps"].append(dict(step=name, command=shown, status=None)); continue
        t0 = time.time(); r = call(argv, env)
        try: j = json.loads(r.stdout)
        except ValueError: j = {}
        problems = (j.get("problems") or [])[:8] if isinstance(j, dict) else []
        record["steps"].append(dict(step=name, command=shown, status=r.returncode, seconds=round(time.time() - t0, 1), problems=problems))
        print(f"[{'ok' if r.returncode == 0 else 'FAILED ' + str(r.returncode)}] {name}: {shown}", flush=True)
        if r.returncode != 0:
            for p in problems: print("   ", json.dumps(p)[:400])
            if not problems: print("   ", (r.stderr or r.stdout or "")[-400:])
            status = r.returncode; break
    record["status"] = status
    if not opt.get("--dry-run"):
        record = json.loads(portable(json.dumps(record), out, root)); keep_out_of_git(out)
        with open(os.path.join(out, "product_run.json"), "w", encoding="utf-8") as f: json.dump(record, f, indent=1); f.write("\n")
        c = record["checkout"]; print(f"checkout: {c['commit'] or 'unknown commit'}, working tree {c['working_tree']}" + ("" if c["descends_from_pin"] else ", NOT the pinned revision or a descendant"))
    return status, record


def doctor(opt):
    root, why = locate(opt); print("pinned:", PIN["commit"], "(" + PIN["status"] + ")")
    if why: print("checkout: NOT USABLE:", why); return 1
    r = subprocess.run([sys.executable, "-B", os.path.join(root, "pedal"), "info", "components"], capture_output=True, text=True, cwd=root)
    try: n = len(json.loads(r.stdout)["components"])
    except (ValueError, KeyError): n = None
    print("checkout: usable;", "components in its catalog:", n if n is not None else "unknown (pedal info components failed)"); return 0 if n else 1


def self_test():
    ok = True
    def check(label, good):
        nonlocal ok; ok = ok and bool(good); print(("PASS " if good else "FAIL ") + label)
    with tempfile.TemporaryDirectory() as t:
        root = os.path.join(t, "bc"); os.makedirs(root); out = os.path.join(t, "out"); log = []
        check("no checkout named is refused with where to get one", locate({}, rev=lambda r: ("x", True))[1] and "BLENDER_COMPONENTS" in (locate({"--components": ""}, rev=lambda r: ("x", True))[1] or "") if not os.environ.get("BLENDER_COMPONENTS") else True)
        check("a folder without the command is refused", "no `pedal` command" in (locate({"--components": root}, rev=lambda r: ("x", True))[1] or ""))
        open(os.path.join(root, "pedal"), "w").close()
        check("another revision is refused", "not the pinned commit" in (locate({"--components": root}, rev=lambda r: ("abc", False))[1] or ""))
        check("another revision is accepted when asked", locate({"--components": root, "--allow-other-revision": True}, rev=lambda r: ("abc", False)) == (root, None))
        check("the pinned revision is accepted", locate({"--components": root}, rev=lambda r: (PIN["commit"], True)) == (root, None))
        class R:
            def __init__(self, rc, out): self.returncode, self.stdout, self.stderr = rc, out, ""
        def fake(fail):
            def call(argv, env): log.append((argv[3], env.get("PEDAL_ASSETS"))); return R(4, json.dumps(dict(problems=[dict(code="x")]))) if argv[3] == fail else R(0, "{}")
            return call
        st, rec = run("spec.json", out, {"--runtime": True, "--optimize": True, "--layers": "top", "--render": True, "--assets": t}, root, fake(None))
        check("the steps run in order: validate, layout, resolve, build, check, render, export, layers", st == 0 and [s["step"] for s in rec["steps"]] == ["validate", "layout", "resolve", "build", "check", "render", "export", "layers"] and log[0][1] == os.path.abspath(t))
        check("a profile's path is made absolute", ("--profile " + os.path.abspath("p.json")) in " ".join(steps("s.json", "o", {"--runtime": True, "--profile": "p.json"})[-1][1]) + " " and "--profile " + os.path.abspath("p.json") in " ".join(steps("s.json", "o", {"--runtime": True, "--profile": "p.json"})[-1][1]))
        check("the export carries what was asked", "--optimize" in rec["steps"][6]["command"] and "--layers" in rec["steps"][7]["command"] and "--view top" in rec["steps"][7]["command"])
        saved = open(os.path.join(out, "product_run.json")).read()
        check("the run is recorded", json.loads(saved)["status"] == 0)
        check("the record names no folder of this machine", t not in saved and os.path.expanduser("~") not in saved and "DIR" in saved)
        check("the record is kept out of Git, once", open(os.path.join(out, ".gitignore")).read().split().count("product_run.json") == 1 and (keep_out_of_git(out) or open(os.path.join(out, ".gitignore")).read().split().count("product_run.json") == 1))
        check("a folder that is no checkout is recorded as unknown, not as clean", rec["checkout"] == dict(commit=None, descends_from_pin=False, working_tree="unknown"))
        st, rec = run("spec.json", os.path.join(t, "o2"), {}, root, fake(None), state=lambda r: dict(commit="abc", descends_from_pin=True, working_tree="modified", changed_files=2, untracked_files=0))
        check("the checkout's actual commit and tree state are recorded", json.load(open(os.path.join(t, "o2", "product_run.json")))["checkout"]["working_tree"] == "modified" and rec["checkout"]["commit"] == "abc")
        del log[:]; st, rec = run("spec.json", out, {"--runtime": True}, root, fake("build"))
        check("the first failed step ends the run with its status and problems", st == 4 and [s["step"] for s in rec["steps"]] == ["validate", "layout", "resolve", "build"] and rec["steps"][-1]["problems"] == [dict(code="x")] and [a for a, _ in log][-1] == "build")
        st, rec = run("spec.json", os.path.join(t, "dry"), {"--dry-run": True, "--runtime": True, "--master-materials": True}, root, fake(None))
        check("a dry run starts nothing and writes no record", st == 0 and "--materials master" in rec["steps"][-1]["command"] and not os.path.exists(os.path.join(t, "dry")))
        try: parse(["--nope"]); bad = False
        except ValueError: bad = True
        check("an unknown option is refused", bad)
    check("the pin names a full commit", len(PIN["commit"]) == 40 and all(c in "0123456789abcdef" for c in PIN["commit"]))
    print("bc_product self-test:", "PASS" if ok else "FAIL"); return 0 if ok else 1


def main(argv):
    try: pos, opt = parse(argv)
    except ValueError as e: print(f"usage: {e}\n{__doc__}"); return 64
    if opt.get("--self-test"): return self_test()
    if opt.get("--doctor"): return doctor(opt)
    if len(pos) != 1 or "--out" not in opt: print(__doc__); return 64
    root, why = locate(opt)
    if why: print("bc_product:", why); return 69
    return run(os.path.abspath(pos[0]), os.path.abspath(opt["--out"]), opt, root)[0]


if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
