#!/usr/bin/env python3
# Part of RattleStim. Apache License 2.0; see LICENSE and NOTICE.
"""Holds docs/differences/differences.toml against what Stim 1.16.0 and RattleStim do.

    python3 docs/differences/check_differences.py              # build ours, run every entry, exit 0 if all agree
    python3 docs/differences/check_differences.py --no-build   # use the programs already built
    python3 docs/differences/check_differences.py --selftest   # show that a wrong entry makes this fail
    python3 docs/differences/check_differences.py --only NAME  # one entry, printing what each run did

Every program is capped (8 GB of address space, a time limit) and run one at a time, each in a process of its own.
The programs are dev builds (no -O3, which needs more than 8 GB). RATTLE and STIM_PYTHON must be set; STIM_SOURCE may be (see BUILD.md).
"""
import json, os, re, resource, signal, subprocess, sys, tempfile, tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
def need(name):
    if name not in os.environ:
        sys.exit(f"set {name} (see BUILD.md)")
    return os.environ[name]


RATTLE = Path(need("RATTLE"))
STIM_PYTHON = need("STIM_PYTHON")
STIM_SOURCE = Path(os.environ.get("STIM_SOURCE") or HERE.parent.parent / "third_party/stim")
BUILD = HERE / "build"
KINDS = {"stim-fault", "departure", "option", "capability", "speed", "missing"}
FIELDS = ["name", "kind", "stim", "ours", "why", "input", "docs", "option", "covered_by"]

# build name -> (crate name, features). "default" is the program as released.
BUILDS = {
    "default": ("rattlestim", []),
    "fast": ("rattlestim", ["stim/fast_draw"]),
    "d1": ("rattlestim", ["stim/d1_dem_draw"]),
    "documented": ("rattlestim", ["stim/graphlike_ignore_as_documented"]),
    "w64": ("rattlestim_w64", ["rattlestim_w64/w64"]),
    "w128": ("rattlestim_w128", ["rattlestim_w128/w128"]),
}

PREAMBLE = "import sys, stim\nC = stim.Circuit\nM = stim.DetectorErrorModel\n"


def cap():
    resource.setrlimit(resource.RLIMIT_AS, (8_000_000_000,) * 2)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def environment():
    # A Python of another installation leaves PY* variables that keep the venv from finding Stim.
    return {k: v for k, v in os.environ.items() if not k.startswith("PYTHON")}


def build(name):
    crate, features = BUILDS[name]
    lib = RATTLE / "library"
    libs = {"core": "", "os": ",core", "access": ",core,os", "heap": ",core,access,os", "global": ",core",
            "alloc": ",core,global", "std": ",core,access,alloc,global,heap,os"}
    command = [str(RATTLE / "build/rattle"), "build", "--unproved", "--crate-name", crate, "--output", str(BUILD / name),
               "--library-crates", "core,os,access,heap,global,alloc,std"]
    command += [f"{k}={lib}/{k}/src/lib.rt{v}" for k, v in libs.items()]
    command += ["stim=src/stim/lib.rt,core,alloc,std", f"{crate}=src/main.rt,core,alloc,std,stim"]
    for feature in features:
        command += ["--feature", feature]
    BUILD.mkdir(exist_ok=True)
    done = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=600, preexec_fn=cap)
    if done.returncode != 0:
        sys.exit(f"build {name} failed:\n{done.stderr[-3000:]}")


def run_one(spec):
    """Runs one side of an entry. Returns (rc, stdout, stderr); rc is negative for a signal."""
    with tempfile.TemporaryDirectory() as work:
        for name, text in spec.get("files", {}).items():
            Path(work, name).write_text(text)
        stdin = spec.get("stdin", "")
        if "stdin_py" in spec:
            stdin = eval(spec["stdin_py"], {})
        if "py" in spec:
            command = [STIM_PYTHON, "-I", "-c", PREAMBLE + spec["py"]]
        elif spec["side"] == "stim":
            command = [STIM_PYTHON, "-I", "-c", "import sys, stim; sys.exit(stim.main(command_line_args=sys.argv[1:]))"] + spec["args"]
        else:
            command = [str(BUILD / spec.get("build", "default"))] + spec["args"]
        try:
            done = subprocess.run(command, cwd=work, input=stdin.encode(), capture_output=True,
                                  timeout=spec.get("timeout", 120), preexec_fn=cap, env=environment())
        except subprocess.TimeoutExpired:
            return ("timeout", "", "")
        text = lambda b: re.sub(r"\x1b\[[0-9;]*m", "", b.decode("utf-8", "replace"))
        return (done.returncode, text(done.stdout), text(done.stderr))


def check_entry(entry, verbose=False):
    """Returns the list of ways in which what happened differs from what the entry says."""
    wrong, results = [], {}
    for index, spec in enumerate(entry.get("run", [])):
        key = spec.get("as", spec["side"] + str(index))
        rc, out, err = results[key] = run_one(spec)
        if verbose:
            print(f"  [{key}] rc={rc}\n    out={out[:1500]!r}\n    err={err[:500]!r}")
        if rc != spec.get("rc", 0):
            wrong.append(f"{key}: exit {rc}, the entry says {spec.get('rc', 0)}; stderr {err[:200]!r}")
        if "out" in spec and out.rstrip("\n") != spec["out"].rstrip("\n"):
            wrong.append(f"{key}: printed {out[:300]!r}, the entry says {spec['out']!r}")
        for needle in spec.get("has", []):
            if needle not in out + err:
                wrong.append(f"{key}: {needle!r} is not in {(out + err)[:300]!r}")
        for needle in spec.get("lacks", []):
            if needle in out + err:
                wrong.append(f"{key}: {needle!r} is in the output and the entry says it is not")
    for a, relation, b in entry.get("compare", []):
        same = results[a][1] == results[b][1]
        if same != (relation == "same"):
            wrong.append(f"{a} and {b} are {'the same' if same else 'different'}, the entry says {relation}")
    return wrong


def source_names():
    """The flags, build features and commands of our own that the source has."""
    flags, features, commands = set(), set(), set()
    for path in sorted((ROOT / "src").rglob("*.rt")):
        if path.name.endswith("_test.rt") or "unit_tests" in path.parts:
            continue
        text = path.read_text()
        flags |= set(re.findall(r'"(--[A-Za-z0-9_]+)"', text))
        features |= set(re.findall(r'feature *= *"([A-Za-z0-9_/]+)"', text))
        if path == ROOT / "src/main.rt":
            block = re.search(r"match name \{(.*?)\n    \}", text, re.S).group(1)
            commands |= set(re.findall(r'^ *"([a-z_]+)" =>', block, re.M))
            commands |= set(re.findall(r'"(reference_sample)"', text))
    return flags, features, commands


def check_coverage(data):
    wrong = []
    entries = data["entry"]
    names = [e["name"] for e in entries]
    for name in set(names):
        if names.count(name) > 1:
            wrong.append(f"two entries are named {name}")
    for e in entries:
        for field in FIELDS:
            if field not in e:
                wrong.append(f"{e.get('name')}: no field {field}")
        if e.get("kind") not in KINDS:
            wrong.append(f"{e['name']}: unknown kind {e.get('kind')}")
        if not e.get("run") and not e.get("not_run"):
            wrong.append(f"{e['name']}: nothing to run and no reason why")
        if e.get("kind") == "stim-fault" and e.get("run"):
            if {s["side"] for s in e["run"]} != {"stim", "ours"}:
                wrong.append(f"{e['name']}: a fault of Stim's must be run in both")
            if "upstream" not in e or "shown_wrong_by" not in e:
                wrong.append(f"{e['name']}: no upstream status or no grounds")
    flags, features, commands = source_names()
    listed = lambda key: {x for e in entries for x in e.get(key, [])}
    for flag in sorted(flags - listed("flags")):
        wrong.append(f"the source has the flag {flag} and no entry has it")
    for flag in sorted(listed("flags") - flags):
        wrong.append(f"an entry has the flag {flag} and the source does not")
    for feature in sorted(features - {f.split("/")[-1] for f in listed("features")}):
        wrong.append(f"the source has the build option {feature} and no entry has it")
    for command in sorted(commands - listed("commands")):
        wrong.append(f"the source has the command {command} and no entry has it")
    # The entry for flags that are Stim's own is held against Stim's source.
    stim_text = "".join(p.read_text(errors="replace") for p in (STIM_SOURCE / "src/stim").rglob("*.cc"))
    for e in entries:
        if e["name"] == "flags-as-stim":
            for flag in e["flags"]:
                if f'"{flag}"' not in stim_text:
                    wrong.append(f"flags-as-stim: {flag} is not a flag of Stim's")
    return wrong


def selftest():
    """Runs the check on copies of the list with one wrong statement each; every copy must fail."""
    text = (HERE / "differences.toml").read_text()
    cases = [("Stim said to do what ours does", 'out = "" # heralded-none-1', 'out = "1" # heralded-none-1'),
             ("ours said to do what Stim does", 'out = "1"  # heralded-ours', 'out = ""  # heralded-ours'),
             ("a flag left out", '"--spread_seed", ', "")]
    failed = False
    for what, old, new in cases:
        assert old in text, f"the self test's text is gone: {old}"
        with tempfile.NamedTemporaryFile("w", suffix=".toml") as copy:
            copy.write(text.replace(old, new))
            copy.flush()
            done = subprocess.run([sys.executable, __file__, "--no-build", "--list", copy.name, "--only",
                                   "heralded-shots-1"], capture_output=True, text=True, timeout=600)
        lines = [l for l in done.stdout.splitlines() if l.startswith("WRONG")]
        print(f"{what}: exit {done.returncode}; {lines[:1]}")
        failed |= done.returncode == 0
    sys.exit(1 if failed else 0)


def main():
    args = sys.argv[1:]
    if "--selftest" in args:
        for name in BUILDS:
            build(name)
        selftest()
    path = Path(args[args.index("--list") + 1]) if "--list" in args else HERE / "differences.toml"
    only = args[args.index("--only") + 1] if "--only" in args else None
    data = tomllib.loads(path.read_text())
    if "--no-build" not in args:
        for name in BUILDS:
            build(name)
    wrong = check_coverage(data)
    ran = not_run = 0
    for entry in data["entry"]:
        if only and entry["name"] not in only.split(","):
            continue
        if not entry.get("run"):
            not_run += 1
            continue
        ran += 1
        if only:
            print(entry["name"])
        wrong += [f"{entry['name']}: {w}" for w in check_entry(entry, bool(only))]
    for line in wrong:
        print("WRONG", line)
    kinds = {k: sum(e["kind"] == k for e in data["entry"]) for k in sorted(KINDS)}
    print(f"{len(data['entry'])} entries {json.dumps(kinds)}; {ran} run, {not_run} not run; {len(wrong)} wrong")
    sys.exit(1 if wrong else 0)


if __name__ == "__main__":
    main()
