#!/usr/bin/env python3
"""Check the workflow in references/ci-cd.md without running it on GitHub.

    python3 ci_check.py                     check; exit 1 if any check fails
    python3 ci_check.py --extract FILE      also write the workflow to FILE (for actionlint: actionlint FILE)

1. Extract the one yaml block and parse it with Ruby's YAML (YAML 1.1, like many tools: the key `on` becomes true).
2. Check structure: triggers, permissions, needs, job conditions, runner labels, action majors, artifact layout.
3. Evaluate the `if:` conditions for a pull request, a push to main and a tag push.
4. Run the `run:` scripts that matter under bash, as GitHub runs `shell: bash`, against fixtures, with `make` and
   `gh` replaced by stubs that record their arguments.
Needs python3, bash, ruby and jq. It does not run the Windows (msys2) or macOS legs, or GitHub itself.
"""
import json, os, re, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
DOC = os.path.join(os.path.dirname(HERE), "references", "ci-cd.md")
PLATFORMS = ["lin-x64", "win-x64", "mac-x64", "mac-arm64"]

text = open(DOC).read()
blocks = re.findall(r"```yaml\n(.*?)```", text, re.S)
assert len(blocks) == 1, f"expected one yaml block in ci-cd.md, found {len(blocks)}"
wf_text = blocks[0]
if "--extract" in sys.argv:
    out = sys.argv[sys.argv.index("--extract") + 1]
    open(out, "w").write(wf_text)
    print(f"workflow written to {out}")
# safe_load: plain data only, on every Psych version (YAML.load builds arbitrary objects on Psych < 4, Ruby < 3.1)
wf = json.loads(subprocess.run(["ruby", "-ryaml", "-rjson", "-e",
                                "puts JSON.generate(YAML.safe_load(STDIN.read, aliases: true))"],
                               input=wf_text, capture_output=True, text=True, check=True).stdout)

results = []


def check(name, cond):
    results.append((name, bool(cond)))
    print(("ok   " if cond else "FAIL ") + name)


on = wf.get("on", wf.get("true"))  # YAML 1.1 parses the key `on` as boolean true
check("triggers: pull_request, push main, push tags v*",
      "pull_request" in on and on["push"]["branches"] == ["main"] and on["push"]["tags"] == ["v*"])
check("top-level token is read-only", wf["permissions"] == {"contents": "read"})
jobs = wf["jobs"]
check("jobs are test, build, publish", sorted(jobs) == ["build", "publish", "test"])
write_jobs = [j for j, d in jobs.items() if "write" in json.dumps(d.get("permissions", {}))]
check("only publish has write permission", write_jobs == ["publish"])
check("publish needs test and build", sorted(jobs["publish"]["needs"]) == ["build", "test"])
plats = {(i["platform"], i["os"]) for i in jobs["build"]["strategy"]["matrix"]["include"]}
check("four platforms on verified runner labels", plats == {("lin-x64", "ubuntu-24.04"), ("win-x64", "windows-2025"),
                                                            ("mac-x64", "macos-15-intel"), ("mac-arm64", "macos-15")})
uses = sorted({s["uses"] for d in jobs.values() for s in d["steps"] if "uses" in s})
check("action majors", uses == ["actions/checkout@v7", "actions/download-artifact@v8",
                                 "actions/upload-artifact@v7", "msys2/setup-msys2@v2"])
check("checkouts do not keep the token", all(s.get("with", {}).get("persist-credentials") is False
                                            for d in jobs.values() for s in d["steps"]
                                            if s.get("uses", "").startswith("actions/checkout")))
check("SDK version pinned, not latest", wf["env"]["RACK_SDK_VERSION"] == "2.6.6" and "latest" not in wf_text)
up = [s for s in jobs["build"]["steps"] if s.get("uses", "").startswith("actions/upload-artifact")][0]["with"]
check("each build uploads its one package folder, named per platform, failing if empty",
      up == {"name": "package-${{ matrix.platform }}", "path": "upload/", "if-no-files-found": "error"})
down = [s for s in jobs["publish"]["steps"] if s.get("uses", "").startswith("actions/download-artifact")][0]["with"]
check("publish downloads every package artifact into its own folder (no merge-multiple)",
      down == {"pattern": "package-*", "path": "packages"})


def evaluate(expr, ref, runner_os="Linux"):
    """The workflow's `if:` expressions are startsWith(github.ref, ...) or runner.os checks."""
    expr = expr.strip()
    m = re.fullmatch(r"startsWith\(github\.ref, '([^']*)'\)", expr)
    if m:
        return ref.startswith(m.group(1))
    m = re.fullmatch(r"runner\.os == '([^']*)'", expr)
    if m:
        return runner_os == m.group(1)
    raise ValueError(f"unhandled expression {expr!r}")


tag_step = [s for s in jobs["build"]["steps"] if s.get("name") == "Check tag matches plugin.json"][0]
for ref, expect in [("refs/pull/7/merge", False), ("refs/heads/main", False), ("refs/tags/v2.1.0", True)]:
    check(f"{ref}: publish and tag check {'run' if expect else 'skipped'}",
          evaluate(jobs["publish"]["if"], ref) == expect and evaluate(tag_step["if"], ref) == expect)


def step(job, name, platform=None):
    script = [s for s in jobs[job]["steps"] if s.get("name") == name][0]["run"]
    if platform:
        script = script.replace("${{ matrix.platform }}", platform)
    assert "${{" not in script, f"unsubstituted expression in {name}"
    return script


def bash(script, cwd, env):
    full = dict(os.environ, **env)
    # GitHub runs `shell: bash` as `bash --noprofile --norc -eo pipefail {0}`.
    p = subprocess.run(["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", script], cwd=cwd, env=full,
                       capture_output=True, text=True)
    return p.returncode, (p.stdout + p.stderr).strip()


def touch(path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, "w").close()


with tempfile.TemporaryDirectory() as tmp:
    stubs = os.path.join(tmp, "bin")
    os.makedirs(stubs)
    log = os.path.join(tmp, "calls.log")
    # make: logs its arguments; `make ... dist` recreates dist/ holding the files named in STUB_DIST.
    open(os.path.join(stubs, "make"), "w").write(
        '#!/bin/bash\necho "make $*" >> "$STUB_LOG"\n'
        'if [[ " $* " == *" dist "* ]]; then rm -rf dist; mkdir -p dist; for f in $STUB_DIST; do : > "dist/$f"; done; fi\n')
    # gh: logs one argument per line.
    open(os.path.join(stubs, "gh"), "w").write('#!/bin/bash\nprintf "%s\\n" "$@" > "$STUB_GH"\n')
    for name in ("make", "gh"):
        os.chmod(os.path.join(stubs, name), 0o755)
    env = {"PATH": stubs + os.pathsep + os.environ["PATH"], "STUB_LOG": log, "STUB_GH": os.path.join(tmp, "gh.args")}

    def project(version="2.1.0"):
        proj = os.path.join(tmp, "proj")
        shutil.rmtree(proj, ignore_errors=True)
        os.makedirs(os.path.join(proj, "tests"))
        open(os.path.join(proj, "plugin.json"), "w").write(json.dumps({"slug": "X", "version": version}))
        return proj

    # Test step: a failing test runner must fail the step.
    for code in (0, 7):
        proj = project()
        runner = os.path.join(proj, "tests", "run.sh")
        open(runner, "w").write(f"#!/bin/bash\nexit {code}\n")
        os.chmod(runner, 0o755)
        rc, out = bash(step("test", "Run host-free tests"), proj, env)
        check(f"test step, runner exits {code}: step exit {rc}", (rc != 0) == (code != 0))

    # Tag check.
    for version, ref_name, ok in [("2.1.0", "v2.1.0", True), ("2.0.9", "v2.1.0", False)]:
        rc, out = bash(step("build", "Check tag matches plugin.json"), project(version), dict(env, GITHUB_REF_NAME=ref_name))
        check(f"tag {ref_name} with plugin.json {version}: exit {rc}", (rc == 0) == ok)

    # Build step: dependencies first; the one package plugin.json names is the only file uploaded.
    build = step("build", "Build package", "lin-x64")
    proj = project()
    if os.path.exists(log):
        os.remove(log)
    rc, out = bash(build, proj, dict(env, STUB_DIST="X-2.1.0-lin-x64.vcvplugin X-2.0.9-lin-x64.vcvplugin extra.vcvplugin"))
    calls = open(log).read().split("\n") if os.path.exists(log) else []
    check(f"build: make dep runs before make dist ({calls[:2]})",
          len(calls) >= 2 and calls[0].startswith("make dep ") and " dist " in f" {calls[1]} ")
    uploaded = sorted(os.listdir(os.path.join(proj, "upload"))) if rc == 0 else []
    check(f"build: exit {rc}, upload/ holds only the named package: {uploaded}", rc == 0 and uploaded == ["X-2.1.0-lin-x64.vcvplugin"])
    rc, out = bash(build, project(), dict(env, STUB_DIST="WrongSlug-9.0.0-lin-x64.vcvplugin"))
    check(f"build: a package whose name does not match plugin.json fails the step (exit {rc})", rc != 0)

    # Publish step: exactly the four expected packages, each in its own artifact folder, or nothing is published.
    publish = step("publish", "Check and publish exactly the four packages")
    good = [f"package-{p}/X-2.1.0-{p}.vcvplugin" for p in PLATFORMS]
    cases = [
        ("the four expected packages", good, True),
        ("four WrongSlug-9.0.0 packages and an extra", [f"package-{p}/WrongSlug-9.0.0-{p}.vcvplugin" for p in PLATFORMS]
         + ["package-lin-x64/extra.vcvplugin"], False),
        ("the right slug, the wrong version", [f"package-{p}/X-2.0.9-{p}.vcvplugin" for p in PLATFORMS], False),
        ("an extra package beside the four", good + ["package-lin-x64/X-2.0.9-lin-x64.vcvplugin"], False),
        ("a duplicate in another artifact", good + ["package-win-x64/X-2.1.0-lin-x64.vcvplugin"], False),
        ("a missing platform", good[:3], False),
        ("a package outside the artifact folders", good + ["X-2.1.0-lin-x64.vcvplugin"], False),
    ]
    for label, files, ok in cases:
        proj = project()
        for f in files:
            touch(os.path.join(proj, "packages", f))
        if os.path.exists(env["STUB_GH"]):
            os.remove(env["STUB_GH"])
        rc, out = bash(publish, proj, dict(env, GITHUB_REF_NAME="v2.1.0", GITHUB_REPOSITORY="owner/repo"))
        args = open(env["STUB_GH"]).read().splitlines() if os.path.exists(env["STUB_GH"]) else None
        if ok:
            want = ["release", "create", "v2.1.0"] + [f"packages/{f}" for f in good] + [
                "--repo", "owner/repo", "--title", "v2.1.0", "--verify-tag", "--generate-notes"]
            check(f"publish, {label}: exit {rc}, gh gets exactly the four files", rc == 0 and args == want)
        else:
            check(f"publish, {label}: exit {rc}, nothing published", rc != 0 and args is None)

failed = [n for n, ok in results if not ok]
print(f"{len(results) - len(failed)} passed, {len(failed)} failed")
sys.exit(1 if failed else 0)
