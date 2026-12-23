# Part of RattleStim. Apache License 2.0; see LICENSE and NOTICE.
"""Rows 2 to 8 of check_cli.sh. The expected answers are Stim 1.16.0's.

    help     `help` with everything, and `--help` after each command
    choose   which command a command line names
    args     each flag of each command, and files and standard input and output
    e2e      seeded command lines over every command and flag
    repl     `repl` where measurements are certain
    leftout  parts of the library no other check reaches, through `rattlestim leftcases` and through commands
    widths   the outputs of the rows above are the same at 64, 128 and 256 bits

A program given as the word STIM is Stim itself, which is how each row's generator is tried before there is anything
to compare it with.

Stim runs as `stim.main` in a fork of this process for each command line, so a crash of Stim's is seen as one. Each
side runs in its own directory with the same files in it.

Left out by name: `diagram` (not ported; we refuse it, row 3 checks that) and the names in LEFT_OUT.
"""
import argparse
import collections
import ctypes
import os
import pathlib
import random
import resource
import shutil
import signal
import subprocess
import sys

import stim

SEED = 20261224
LEFT_OUT = {
    "shots-1-heralded": "`sample --shots 1` drops heralded bits",
    "stim-crashes": "Stim dies by a signal",
}
COMMANDS = ["analyze_errors", "convert", "detect", "diagram", "explain_errors", "gen", "help", "m2d", "repl",
            "sample", "sample_dem"]
FORMATS = ["01", "b8", "r8", "ptb64", "hits", "dets"]
libc = ctypes.CDLL(None)


class Case:
    def __init__(self, argv, stdin=b"", files=None, how="exact", name=""):
        self.argv = [str(a) for a in argv]
        self.stdin = stdin.encode() if isinstance(stdin, str) else stdin
        self.files = files or {}
        self.how = how      # exact | status | shape | refuse (status 1 and a message of ours)
        self.name = name


Result = collections.namedtuple("Result", "status out err files")


def prepare(case, where):
    shutil.rmtree(where, ignore_errors=True)
    where.mkdir(parents=True)
    (where / "adir").mkdir()
    for name, data in case.files.items():
        (where / name).write_bytes(data.encode() if isinstance(data, str) else data)


def collect(case, where, status, out, err):
    files = {}
    for p in sorted(where.iterdir()):
        if p.is_file() and not p.name.startswith(".") and p.name not in case.files:
            files[p.name] = p.read_bytes()
    return Result(status, out, err, files)


def run_stim(case, where):
    prepare(case, where)
    (where / ".in").write_bytes(case.stdin)
    pid = os.fork()
    if pid == 0:
        os.chdir(where)
        for fd, path, flags in ((0, ".in", os.O_RDONLY), (1, ".out", os.O_WRONLY | os.O_CREAT),
                                (2, ".err", os.O_WRONLY | os.O_CREAT)):
            handle = os.open(path, flags, 0o644)
            os.dup2(handle, fd)
        signal.alarm(20)
        resource.setrlimit(resource.RLIMIT_FSIZE, (1 << 24, 1 << 24))
        try:
            code = stim.main(command_line_args=case.argv)
        except BaseException as e:  # what the binding raises instead of returning
            os.write(2, str(e).encode())
            code = 1
        libc.fflush(None)
        os._exit(code)
    _, status = os.waitpid(pid, 0)
    status = os.waitstatus_to_exitcode(status)
    return collect(case, where, status, (where / ".out").read_bytes(), (where / ".err").read_bytes())


def run_ours(program, case, where):
    prepare(case, where)
    try:
        done = subprocess.run([str(program), *case.argv], input=case.stdin, capture_output=True, cwd=where,
                              timeout=60)
    except subprocess.TimeoutExpired:
        return Result("timeout", b"", b"", {})
    return collect(case, where, done.returncode, done.stdout, done.stderr)


def shape(data, argv):
    """What stays the same between two random samples: the length, or for a sparse format the number of lines."""
    words = " ".join(argv)
    if "r8" in words:
        return "r8"
    if "hits" in words or "dets" in words:
        return data.count(b"\n")
    if "b8" in words or "ptb64" in words:
        return len(data)
    return [len(line) for line in data.split(b"\n")]


def differs(case, want, got):
    if got.status != want.status:
        return f"status {got.status}, not {want.status}; {got.err[:200]!r} for {want.err[:200]!r}"
    if case.how == "exact":
        if got.out != want.out:
            return f"stdout {first_difference(got.out, want.out)}"
        if got.err != want.err:
            return f"stderr {first_difference(got.err, want.err)}"
        if got.files != want.files:
            return f"files {sorted(got.files.items())[:3]!r} for {sorted(want.files.items())[:3]!r}"[:300]
    if case.how == "status":
        if bool(got.err) != bool(want.err):
            return f"stderr {got.err[:200]!r} for {want.err[:200]!r}"
        if want.status == 0 and (got.out != want.out or got.files != want.files):
            return f"output {first_difference(got.out, want.out)}"
    if case.how == "shape":
        if shape(got.out, case.argv) != shape(want.out, case.argv):
            return f"shape of stdout {shape(got.out, case.argv)!r} for {shape(want.out, case.argv)!r}"[:300]
        if sorted(got.files) != sorted(want.files):
            return f"files {sorted(got.files)} for {sorted(want.files)}"
        for k in got.files:
            if shape(got.files[k], case.argv) != shape(want.files[k], case.argv):
                return f"shape of {k}"
    return None


def first_difference(got, want):
    k = 0
    while k < min(len(got), len(want)) and got[k] == want[k]:
        k += 1
    a = max(0, k - 60)
    return f"at byte {k}: {got[a:k + 80]!r} for {want[a:k + 80]!r}"


# ---------------------------------------------------------------- circuits

def rec_circuit(rng, certain=False, noisy=False, qubits=4):
    """A random circuit text. With `certain`, every measurement result is determined."""
    lines, records = [], 0
    for q in range(qubits):
        if rng.random() < 0.5:
            lines.append(f"QUBIT_COORDS({q}, {rng.randrange(3)}) {q}")
    for _ in range(rng.randrange(3, 14)):
        a, b = rng.sample(range(qubits), 2)
        kinds = ["X", "Z", "CX", "CZ", "SWAP", "M", "R", "MR", "TICK"]
        if not certain:
            kinds += ["H", "H", "S", "MX", "MPP", "SQRT_X"]
        if noisy:
            kinds += ["X_ERROR", "Z_ERROR", "DEPOLARIZE1", "DEPOLARIZE2", "M_noisy"]
        k = rng.choice(kinds)
        if k in ("X", "Z", "H", "S", "R", "SQRT_X"):
            lines.append(f"{k} {a}")
        elif k in ("CX", "CZ", "SWAP"):
            lines.append(f"{k} {a} {b}")
        elif k in ("M", "MR", "MX"):
            lines.append(f"{k} {'!' if rng.random() < 0.2 else ''}{a}")
            records += 1
        elif k == "M_noisy":
            lines.append(f"M({rng.choice([0, 0.1, 1])}) {a}")
            records += 1
        elif k == "MPP":
            lines.append(f"MPP X{a}*X{b} Z{a}*Z{b}")
            records += 2
        elif k == "TICK":
            lines.append("TICK")
        else:
            p = rng.choice([1, 0.125, 0.01]) if k != "DEPOLARIZE1" else 0.1
            lines.append(f"{k}({p}) {a}" + (f" {b}" if k == "DEPOLARIZE2" else ""))
    lines.append("M " + " ".join(map(str, range(qubits))))
    records += qubits
    for d in range(rng.randrange(0, 4)):
        coords = f"({d}, {rng.randrange(3)})" if rng.random() < 0.5 else ""
        lines.append(f"DETECTOR{coords} rec[-{rng.randrange(1, records + 1)}]")
    if rng.random() < 0.6:
        lines.append(f"OBSERVABLE_INCLUDE({rng.randrange(2)}) rec[-{rng.randrange(1, records + 1)}]")
    if rng.random() < 0.2:
        body = lines[-3:] if certain else ["H 0", "CX 0 1", "M 0 1", "DETECTOR rec[-1] rec[-2]"]
        lines += [f"REPEAT {rng.randrange(1, 4)} {{", *("    " + x for x in body if "QUBIT" not in x), "}"]
    return "\n".join(lines) + "\n"


def surface(rng):
    return str(stim.Circuit.generated("repetition_code:memory", distance=3, rounds=rng.randrange(1, 4),
                                      before_round_data_depolarization=0.01)) + "\n"


def dem_text(rng):
    lines = []
    for _ in range(rng.randrange(1, 7)):
        targets = [f"D{rng.randrange(5)}" for _ in range(rng.randrange(1, 3))]
        if rng.random() < 0.3:
            targets.append("L0")
        lines.append(f"error({rng.choice([0.1, 0.5, 0.02, 1, 0])}) " + " ".join(targets))
    if rng.random() < 0.3:
        lines.append("repeat 3 {\n    error(0.25) D0 D1\n    shift_detectors 1\n}")
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------- row 2: help

def help_cases(rng):
    keys = list(COMMANDS) + FORMATS + ["commands", "gates", "formats", "commands_markdown", "gates_markdown",
                                       "formats_markdown"]
    data = stim.gate_data()
    for name, gate in data.items():
        keys.append(name)
        keys += list(gate.aliases)
    cases = [Case(["help"]), Case(["--help"])]
    for k in sorted(set(keys)):
        cases += [Case(["help", k]), Case(["--help", k]), Case(["help", k.swapcase()])]
    for c in COMMANDS:
        cases += [Case([c, "--help"]), Case([f"--help={c}"]), Case([c, "help"]) if c == "help" else Case(["help", c, "x"])]
    cases += [Case(["help", "nothing"]), Case(["--help=nothing"]), Case(["help", ""]), Case(["sample", "--shots", "5", "--help"]),
              Case(["--sample", "--help"]), Case(["--help", "--sample"]), Case(["help", "help"]), Case(["--help", "help"]),
              Case(["help", "--help"]), Case(["diagram", "--help"])]
    return cases


# ---------------------------------------------------------------- row 3: choosing the command

def choose_cases(rng):
    c = "X 0\nM 0\nDETECTOR rec[-1]\n"
    lines = [
        [], ["foo"], ["foo", "--in", "x"], ["--foo"], ["sample", "detect"], ["sample", "--detect"], ["--sample", "--detect"],
        ["sample", "--gen=surface_code"], ["gen", "--sample"], ["analyze_errors", "--detector_hypergraph"],
        ["--detector_hypergraph"], ["--analyze_errors"], ["--sample"], ["--sample=3"], ["--sample", "4"],
        ["--detect"], ["--detect=2"], ["--detect", "2"], ["--detect", "--prepend_observables"],
        ["--detect", "--append_observables"], ["--sample", "--frame0"], ["sample", "--frame0"],
        ["--detector_hypergraph=1"], ["--detector_hypergraph", "1"], ["--m2d", "--in_format=01", "--circuit", "c"],
        ["--convert", "--in_format=01", "--bits_per_shot=3"], ["convert", "--convert"], ["--repl"], ["repl", "--repl"],
        ["--explain_errors"], ["sample_dem", "--sample_dem"], ["--sample_dem"], ["--gen=repetition_code", "--task=memory",
        "--distance=3", "--rounds=2"], ["--gen", "repetition_code", "--task", "memory", "--distance", "3", "--rounds", "1"],
        ["--", "sample"], ["sample", "--"], ["sample", "--", "--detect"], ["--sample", "--sample"], ["--analyze_errors=1"],
        ["analyze_errors", "--analyze_errors"], ["-sample"], ["SAMPLE"], ["sample=1"], [""], ["--"], ["help=1"],
        ["--diagram"], ["--repl=2"], ["--m2d", "--sample"], ["--explain_errors", "--analyze_errors"],
    ]
    cases = [Case(a, c, files={"c": c}) for a in lines]
    for a in cases:
        if a.argv[:1] in (["--sample"], ["--detect"], ["sample"]) or any(x.startswith("--gen") for x in a.argv):
            pass
    cases += [Case(["diagram"], c, how="refuse"), Case(["diagram", "--type", "timeline-text"], c, how="refuse")]
    return cases


# ---------------------------------------------------------------- row 4: arguments

CIRCUIT = "X 0\nM 0 1\nDETECTOR rec[-1]\nDETECTOR rec[-2]\nOBSERVABLE_INCLUDE(0) rec[-2]\n"
DEM = "error(1) D0 L0\nerror(0) D1\n"
FILES = {"c.stim": CIRCUIT, "m.01": "10\n11\n", "d.dem": DEM, "s.01": "\n\n", "e.01": "10\n00\n", "bad": "?!\n"}

# command -> (a good command line, standard input, {flag: kind})
SPECS = {
    "sample": (["sample"], CIRCUIT, {"--seed": "int", "--skip_reference_sample": "bool", "--skip_loop_folding": "bool",
               "--out_format": "fmt", "--out": "out", "--in": "in:c.stim", "--shots": "int", "--frame0": "bool",
               "--sample": "int"}),
    "detect": (["detect"], CIRCUIT, {"--seed": "int", "--shots": "int", "--append_observables": "bool",
               "--prepend_observables": "bool", "--out_format": "fmt", "--out": "out", "--in": "in:c.stim",
               "--obs_out": "out", "--obs_out_format": "fmt", "--detect": "int"}),
    "m2d": (["m2d", "--in_format", "01", "--circuit", "c.stim"], "10\n11\n", {"--circuit": "in:c.stim",
            "--in_format": "fmt", "--append_observables": "bool", "--out_format": "fmt", "--out": "out",
            "--in": "in:m.01", "--skip_reference_sample": "bool", "--sweep": "in:s.01", "--sweep_format": "fmt",
            "--obs_out": "out", "--obs_out_format": "fmt", "--ran_without_feedback": "bool"}),
    "sample_dem": (["sample_dem", "--seed", "5"], DEM, {"--seed": "int", "--shots": "int", "--out_format": "fmt",
                   "--out": "out", "--in": "in:d.dem", "--obs_out": "out", "--obs_out_format": "fmt",
                   "--err_out": "out", "--err_out_format": "fmt", "--replay_err_in": "in:e.01",
                   "--replay_err_in_format": "fmt"}),
    "convert": (["convert", "--in_format", "01", "--bits_per_shot", "2"], "10\n11\n", {"--in_format": "fmt",
                "--out_format": "fmt", "--obs_out_format": "fmt", "--in": "in:m.01", "--out": "out", "--obs_out": "out",
                "--circuit": "in:c.stim", "--dem": "in:d.dem", "--types": "types", "--num_measurements": "int",
                "--num_detectors": "int", "--num_observables": "int", "--bits_per_shot": "int"}),
    "analyze_errors": (["analyze_errors"], CIRCUIT, {"--allow_gauge_detectors": "bool",
                       "--approximate_disjoint_errors": "float", "--block_decompose_from_introducing_remnant_edges": "bool",
                       "--decompose_errors": "bool", "--fold_loops": "bool", "--ignore_decomposition_failures": "bool",
                       "--in": "in:c.stim", "--out": "out"}),
    "explain_errors": (["explain_errors"], "X_ERROR(0.1) 0\nM 0\nDETECTOR rec[-1]\n", {"--dem_filter": "in:d.dem",
                       "--single": "bool", "--out": "out", "--in": "in:c.stim"}),
    "gen": (["gen", "--code", "repetition_code", "--task", "memory", "--distance", "3", "--rounds", "2"], "",
            {"--after_clifford_depolarization": "float", "--after_reset_flip_probability": "float", "--code": "code",
             "--task": "task", "--before_measure_flip_probability": "float",
             "--before_round_data_depolarization": "float", "--distance": "int", "--out": "out", "--in": "out",
             "--rounds": "int", "--gen": "code"}),
    "repl": (["repl"], "X 0\nM 0\n", {}),
}
VALUES = {
    "int": ["0", "1", "2", "3", "65", "-1", "-0", "+2", "abc", "1.5", "", "9223372036854775807", "9223372036854775808",
            "-9223372036854775809", "0x10", " 2"],
    "float": ["0", "1", "0.5", "0.001", "-0.1", "1.5", "abc", "", "nan", "inf", "1e-3", " 0.5", "0.5x", "-0"],
    "fmt": FORMATS + ["", "02", "B8", "stim"],
    "out": ["o.out", "adir", "no/such/o", "", "adir/o"],
    "types": ["M", "D", "L", "MD", "DL", "MDL", "LDM", "X", "MM", ""],
    "code": ["repetition_code", "surface_code", "color_code", "toric", ""],
    "task": ["memory", "rotated_memory_x", "rotated_memory_z", "memory_xyz", "nothing", ""],
    "bool": ["", "1", "true", "false", "0"],
}


# Flags whose largest value Stim would obey by writing or allocating without end.
SIZES = ("--shots", "--sample", "--detect", "--num_measurements", "--num_detectors", "--num_observables",
         "--bits_per_shot")


def without(argv, flag):
    out, k = [], 0
    while k < len(argv):
        if argv[k] == flag:
            k += 1
            if k < len(argv) and not argv[k].startswith("--"):
                k += 1
            continue
        out.append(argv[k])
        k += 1
    return out


def how_for(command, argv):
    text = " ".join(argv)
    if command == "sample_dem" and "--seed" not in text:
        return "shape"
    return "exact"


def args_cases(rng):
    cases = []

    def add(command, argv, stdin, files=FILES):
        cases.append(Case(argv, stdin, dict(files), how_for(command, argv)))

    for command, (base, stdin, flags) in SPECS.items():
        add(command, base, stdin)
        for extra in (["--unknown"], ["--unknown", "1"], ["extra"], ["--in"], ["--", "--unknown"], ["--shot", "1"],
                      ["-x"], ["--out=o.out"], ["--in=missing"], ["--out", "o.out", "--out", "p.out"]):
            add(command, base + extra, stdin)
        for flag, kind in flags.items():
            rest = without(base, flag) if flag != "--sample" else base
            good = {"int": "2", "float": "0.5", "fmt": "01", "out": "o.out", "types": "M", "code": "repetition_code",
                    "task": "memory", "bool": None}.get(kind.split(":")[0], kind.split(":")[-1])
            add(command, rest + [flag], stdin)
            add(command, rest + [flag, "--unknown"], stdin)
            add(command, rest + [flag + "x"], stdin)
            add(command, rest + [flag[:-1]], stdin)
            add(command, rest + ([flag] if good is None else [flag, good]), stdin)
            add(command, rest + ([flag, flag] if good is None else [flag, good, flag, good]), stdin)
            add(command, without(base, flag), stdin)
            kind_name = kind.split(":")[0]
            if kind_name == "in":
                values = [kind.split(":")[1], "missing", "adir", "", "bad"]
            else:
                values = VALUES[kind_name]
            if flag in SIZES:
                values = [v for v in values if v != str(2**63 - 1)]
            for v in values:
                add(command, rest + [flag, v], stdin)
                add(command, rest + [f"{flag}={v}"], stdin)
        # a flag of another command
        for other in ("--shots", "--fold_loops", "--single", "--types", "--sweep", "--err_out", "--task"):
            if other not in flags:
                add(command, base + [other, "1"], stdin)
        add(command, base, "?!\n")
        add(command, base, "")
    # refusals of convert and m2d that need more than one flag
    for extra in (["--out_format", "dets"], ["--out_format", "dets", "--num_measurements", "2"]):
        add("convert", ["convert", "--in_format", "01", "--bits_per_shot", "2", *extra], "10\n")
    add("convert", ["convert", "--in_format", "01"], "10\n")
    add("convert", ["convert"], "10\n")
    for types in VALUES["types"]:
        add("convert", ["convert", "--in_format", "01", "--circuit", "c.stim", "--types", types], "10\n")
        add("convert", ["convert", "--in_format", "01", "--circuit", "c.stim", "--types", types, "--out_format", "dets",
                        "--obs_out", "o.out"], "1010\n")
    add("convert", ["convert", "--in_format", "01", "--circuit", "c.stim"], "10\n")
    add("convert", ["convert", "--in_format", "01", "--types", "M"], "10\n")
    add("convert", ["convert", "--in_format", "01", "--dem", "d.dem"], "100\n")
    add("m2d", ["m2d"], "")
    add("m2d", ["m2d", "--in_format", "01"], "")
    add("gen", ["gen"], "")
    for k in range(2, 10, 2):
        add("gen", ["gen", "--code", "repetition_code", "--task", "memory", "--distance", "3", "--rounds", "2"][:k], "")
    return cases


# ---------------------------------------------------------------- row 5: every command end to end

def e2e_cases(rng):
    cases = []

    def opt(argv, p, *flags):
        if rng.random() < p:
            argv += list(flags)

    def fmt(argv, name, p=0.6, allow_dets=True):
        f = "01"
        if rng.random() < p:
            f = rng.choice(FORMATS if allow_dets else FORMATS[:-1])
            argv += rng.choice([[name, f], [f"{name}={f}"]])
        return f

    for i in range(1400):
        command = rng.choice(["sample", "sample", "detect", "detect", "m2d", "m2d", "sample_dem", "sample_dem",
                              "convert", "convert", "analyze_errors", "analyze_errors", "explain_errors", "gen"])
        files, argv, stdin, how = {}, [command], "", "exact"
        certain = rng.random() < 0.6

        def input_file(text, name="in.txt"):
            nonlocal stdin
            if rng.random() < 0.4:
                files[name] = text
                argv.extend(["--in", name])
            else:
                stdin = text

        def shots():
            n = rng.choice([0, 1, 2, 3, 63, 64, 65, 200, 1024, 1030])
            opt(argv, 0.9, "--shots", str(n))
            return n

        if command in ("sample", "detect"):
            noisy = rng.random() < 0.4
            text = rec_circuit(rng, certain=certain, noisy=noisy)
            input_file(text)
            n = shots()
            if command == "sample":
                f = fmt(argv, "--out_format")
                skip = rng.random() < 0.2
                if skip:
                    argv.append("--skip_reference_sample")
                opt(argv, 0.2, "--skip_loop_folding")
            else:
                f = fmt(argv, "--out_format")
                opt(argv, 0.3, "--append_observables")
                opt(argv, 0.1, "--prepend_observables")
                if rng.random() < 0.3:
                    argv += ["--obs_out", "obs.out"]
                    fmt(argv, "--obs_out_format")
            opt(argv, 0.5, "--seed", str(rng.randrange(1000)))
            opt(argv, 0.3, "--out", "out.bin")
            random_result = not certain or any(p in text for p in ("(0.125)", "(0.01)", "(0.1)", "DEPOLARIZE", "H "))
            if random_result:
                how = "shape"
            if f == "ptb64" and n % 64:
                how = "status"
        elif command == "m2d":
            text = rec_circuit(rng, certain=certain)
            files["c.stim"] = text
            argv += ["--circuit", "c.stim"]
            c = stim.Circuit(text)
            f = rng.choice(["01", "b8", "r8", "hits", "dets"])
            argv += ["--in_format", f]
            n = rng.randrange(0, 5)
            rows = [[rng.random() < 0.5 for _ in range(c.num_measurements)] for _ in range(n)]
            input_file(records(f, rows, "M"))
            fmt(argv, "--out_format")
            opt(argv, 0.3, "--append_observables")
            opt(argv, 0.3, "--skip_reference_sample")
            opt(argv, 0.2, "--ran_without_feedback")
            if rng.random() < 0.3:
                argv += ["--obs_out", "obs.out"]
                fmt(argv, "--obs_out_format")
            opt(argv, 0.3, "--out", "out.bin")
            if not certain and "--skip_reference_sample" not in argv:
                how = "shape"
        elif command == "sample_dem":
            text = dem_text(rng)
            input_file(text)
            n = shots()
            fmt(argv, "--out_format")
            seeded = rng.random() < 0.8
            if seeded:
                argv += ["--seed", str(rng.randrange(1000))]
            else:
                how = "shape"
            opt(argv, 0.3, "--out", "out.bin")
            if rng.random() < 0.3:
                argv += ["--obs_out", "obs.out"]
                fmt(argv, "--obs_out_format")
            if rng.random() < 0.3:
                argv += ["--err_out", "err.out"]
                fmt(argv, "--err_out_format")
            if rng.random() < 0.15:
                errors = stim.DetectorErrorModel(text).num_errors
                rows = [[rng.random() < 0.5 for _ in range(errors)] for _ in range(n)]
                files["replay.01"] = records("01", rows, "M")
                argv += ["--replay_err_in", "replay.01"]
        elif command == "convert":
            nm, nd, no = rng.randrange(0, 4), rng.randrange(0, 4), rng.randrange(0, 3)
            f = rng.choice(["01", "b8", "r8", "hits", "dets"])
            argv += ["--in_format", f]
            if rng.random() < 0.6:
                argv += ["--num_measurements", str(nm), "--num_detectors", str(nd), "--num_observables", str(no)]
            else:
                nm, nd, no = 0, 0, 0
                nm = rng.randrange(1, 9)
                argv += ["--bits_per_shot", str(nm)]
            rows = [[rng.random() < 0.5 for _ in range(nm + nd + no)] for _ in range(rng.randrange(0, 4))]
            input_file(records(f, rows, "M" * nm + "D" * nd + "L" * no))
            fmt(argv, "--out_format")
            if rng.random() < 0.3:
                argv += ["--obs_out", "obs.out"]
                fmt(argv, "--obs_out_format")
            opt(argv, 0.3, "--out", "out.bin")
        elif command == "analyze_errors":
            text = rec_circuit(rng, certain=certain, noisy=True) if rng.random() < 0.8 else surface(rng)
            input_file(text)
            for flag in ("--decompose_errors", "--fold_loops", "--allow_gauge_detectors",
                         "--ignore_decomposition_failures", "--block_decompose_from_introducing_remnant_edges"):
                opt(argv, 0.3, flag)
            opt(argv, 0.2, "--approximate_disjoint_errors")
            opt(argv, 0.3, "--out", "out.dem")
        elif command == "explain_errors":
            text = rec_circuit(rng, certain=True, noisy=True)
            input_file(text)
            opt(argv, 0.5, "--single")
            if rng.random() < 0.3:
                files["f.dem"] = dem_text(rng)
                argv += ["--dem_filter", "f.dem"]
            opt(argv, 0.3, "--out", "out.txt")
            how = "status" if "REPEAT" in text else "exact"
        else:
            code, task = rng.choice([("repetition_code", "memory"), ("surface_code", "rotated_memory_x"),
                                     ("surface_code", "unrotated_memory_z"), ("color_code", "memory_xyz")])
            argv += ["--code", code, "--task", task, "--distance", str(rng.choice([2, 3, 4, 5])), "--rounds",
                     str(rng.choice([1, 2, 3, 7]))]
            for flag in ("--after_clifford_depolarization", "--after_reset_flip_probability",
                         "--before_measure_flip_probability", "--before_round_data_depolarization"):
                opt(argv, 0.3, flag, str(rng.choice([0, 0.001, 0.125])))
            opt(argv, 0.3, "--out", "out.stim")
        rest = argv[1:]
        cases.append(Case([argv[0], *rest], stdin, files, how, name=command))
    return cases


def records(fmt, rows, types):
    """Records of bits in a result format; `types` names each bit M, D or L."""
    if fmt == "01":
        return "".join("".join("1" if b else "0" for b in r) + "\n" for r in rows)
    if fmt == "b8":
        return b"".join(sum(int(b) << k for k, b in enumerate(r)).to_bytes((len(r) + 7) // 8, "little") for r in rows)
    if fmt == "hits":
        return "".join(",".join(str(k) for k, b in enumerate(r) if b) + "\n" for r in rows)
    if fmt == "dets":
        out = ""
        for r in rows:
            out += "shot"
            index = collections.Counter()
            for t, b in zip(types, r):
                if b:
                    out += f" {t}{index[t]}"
                index[t] += 1
            out += "\n"
        return out
    out = bytearray()
    for r in rows:
        gap = 0
        for b in [*r, True]:
            if b:
                while gap >= 255:
                    out.append(255)
                    gap -= 255
                out.append(gap)
                gap = 0
            else:
                gap += 1
    return bytes(out)


# ---------------------------------------------------------------- row 6: repl

def repl_cases(rng):
    cases = [Case(["repl"], x) for x in (
        "", "M 0\n", "M 0\nX 0\nM 0\n", "X 2 3 9\nM 0 1 2 3 4 5 6 7 8 9\n", "REPEAT 3 {\n    X 0\n    M 0\n}\nM 0\n",
        "M 0", "X 0 # c\nM !0\n\nM 0\n", "M 0\n?!\nM 0\n", "M 0\nREPEAT 2 {\n M 0\n", "H 0\nH 0\nM 0\n",
        "X 0\nCX rec[-1] 1\n", "M 0\nCX rec[-1] 1\nM 1\n", "DETECTOR\nTICK\nMPAD 1 0 1\n", "R 0\nMR !0\nM 0 0 0\n")]
    for _ in range(150):
        cases.append(Case(["repl"], rec_circuit(rng, certain=True, qubits=rng.choice([2, 4, 70]))))
    return cases


# ---------------------------------------------------------------- row 7: what was left out

def leftcases(rng):
    """(op, arguments, expected answer). Ours is `rattlestim leftcases`, one case a line, tab separated, newlines
    written as byte 1; one line of answer each. A refusal is `error`."""
    out = []

    def add(op, args, f):
        try:
            want = f()
        except (ValueError, IndexError, TypeError, OverflowError):
            want = "error"
        out.append((op, [str(a) for a in args], str(want)))

    for name, gate in stim.gate_data().items():
        add("gate_tableau", [name], lambda: "none" if gate.tableau is None else str(gate.tableau))
        add("gate_flows", [name], lambda: "none" if gate.flows is None else "\n".join(map(str, gate.flows)))
    for i in range(120):
        a = stim.Circuit(rec_circuit(rng, certain=rng.random() < 0.5, noisy=rng.random() < 0.5))
        if rng.random() < 0.3:
            a = stim.Circuit("SHIFT_COORDS(1, 2)\nQUBIT_COORDS(3) 0\n") + a * 2 + stim.Circuit(
                "REPEAT 3 {\n    M 0\n    DETECTOR(1) rec[-1]\n    SHIFT_COORDS(0, 1)\n}\n")
        b = stim.Circuit(rec_circuit(rng))
        ta, tb = str(a), str(b)
        add("c_add", [ta, tb], lambda: a + b)
        k = rng.choice([0, 1, 2, 5])
        add("c_mul", [ta, k], lambda: a * k)
        n = len(a)
        start, step, length = rng.randrange(0, n), rng.choice([1, 2, -1]), rng.randrange(0, 4)
        length = min(length, (n - start + step - 1) // step if step > 0 else start // -step + 1)
        stop = start + step * length
        add("c_slice", [ta, start, step, length], lambda: a[start:(None if stop < 0 else stop):step])
        add("c_counts", [ta], lambda: " ".join(map(str, [a.num_measurements, a.num_detectors, a.num_observables,
                                                         a.num_ticks, a.num_sweep_bits])))
        add("c_coords", [ta], lambda: ";".join(f"{k}:{','.join(fmt_num(x) for x in v)}"
                                              for k, v in sorted(a.get_detector_coordinates().items())))
        add("c_without_tags", [ta], lambda: a.without_tags())
        add("c_insert", [ta, rng.randrange(0, n + 1), tb.split("\n")[-1] or "TICK"], lambda: a)
        at = rng.randrange(0, n + 1)
        piece = rng.choice(["TICK", "X 0 1", "M 0", "H 1", "CX 0 1"])

        def inserted():
            c = a.copy()
            c.insert(at, stim.Circuit(piece)[0])
            return c

        out.pop()
        add("c_insert", [ta, at, piece], inserted)
        d, e = stim.DetectorErrorModel(dem_text(rng)), stim.DetectorErrorModel(dem_text(rng))
        add("d_add", [d, e], lambda: d + e)
        add("d_mul", [d, k], lambda: d * k)
        n = len(d)
        start, step = rng.randrange(0, n), rng.choice([1, 2])
        length = rng.randrange(0, (n - start + step - 1) // step + 1)
        add("d_slice", [d, start, step, length], lambda: d[start:start + step * length:step])
        add("d_coords", [d], lambda: ";".join(f"{k}:{','.join(fmt_num(x) for x in v)}"
                                             for k, v in sorted(d.get_detector_coordinates().items())))
    more_leftcases(rng, add)
    untested_leftcases(rng, add)
    return out


def shaped_circuit(rng, depth=0):
    """Text made to meet the cases where joining, slicing and inserting go wrong: instructions that fuse and ones
    that must not (other arguments, other tags), repeat blocks inside each other, coordinates shifted inside them."""
    lines = []
    for _ in range(rng.randrange(1, 6)):
        k = rng.randrange(9 if depth < 2 else 8)
        if k == 8:
            tag = rng.choice(["", "[a]"])
            body = shaped_circuit(rng, depth + 1)
            lines.append(f"REPEAT{tag} {rng.choice([1, 2, 3])} {{\n{body}\n}}")
        else:
            lines.append(rng.choice([
                ["H 0", "H 1", "H[a] 0", "H[b] 1"], ["M 0", "M(0.01) 1", "M[a] 0", "MR 1"],
                ["TICK", "CX 0 1", "CX 2 3"], ["X_ERROR(0.1) 0", "X_ERROR(0.2) 1", "X_ERROR[a](0.1) 0"],
                ["SHIFT_COORDS(1)", "SHIFT_COORDS(0, 2, 0.5)"], ["QUBIT_COORDS(1, 2) 0", "QUBIT_COORDS[a](3) 1"],
                ["DETECTOR", "DETECTOR(1, 2)", "DETECTOR[a](5)"], ["MPP X0*X1", "OBSERVABLE_INCLUDE(1) X0"],
            ][k]))
    return "\n".join(lines)


def shaped_model(rng):
    lines = []
    for _ in range(rng.randrange(1, 5)):
        lines.append(rng.choice([
            "error(0.1) D0", "error[a](0.2) D1 L0", "detector(1, 2) D0", "detector[a](3) D2", "shift_detectors 1",
            "shift_detectors(1, 0.5) 2", "logical_observable L1",
            "repeat 3 {\n    detector(0, 1) D0\n    repeat 2 {\n        error(0.1) D0 D1\n"
            "        shift_detectors(2) 1\n    }\n    shift_detectors(0, 1) 1\n}",
            "repeat[a] 4 {\n    detector[b](7) D1\n    shift_detectors(1) 0\n}",
        ]))
    return "\n".join(lines)


def more_leftcases(rng, add):
    """Cases for places that `docs/PORT-INVENTORY.md` lists."""
    for _ in range(150):
        a, b = stim.Circuit(shaped_circuit(rng)), stim.Circuit(shaped_circuit(rng))
        ta, tb = str(a), str(b)
        n = len(a)
        add("c_add", [ta, tb], lambda: a + b)
        start, step = rng.randrange(0, n), rng.choice([1, 2, -1, -2])
        most = (n - start + step - 1) // step if step > 0 else start // -step + 1
        length = rng.randrange(0, most + 1)
        stop = start + step * length
        add("c_slice", [ta, start, step, length], lambda: a[start:(None if stop < 0 else stop):step])
        for at in [0, n, rng.randrange(0, n + 1)]:
            piece = rng.choice(["TICK", "H 2", "H[a] 2", "M 3", "M(0.01) 3", "DETECTOR", "X_ERROR(0.1) 2"])

            def inserted():
                c = a.copy()
                c.insert(at, stim.Circuit(piece)[0])
                return c

            def inserted_circuit():
                c = a.copy()
                c.insert(at, b)
                return c

            add("c_insert", [ta, at, piece], inserted)
            add("c_insert_circuit", [ta, at, tb], inserted_circuit)

        def popped():
            c = a.copy()
            got = c.pop(index)
            one = stim.Circuit()
            one.append(got)
            return f"{one}\n--\n{c}"

        index = rng.randrange(-n, n)
        add("c_pop", [ta, index], popped)
        add("c_flattened", [ta], lambda: a.flattened())
        add("c_without_tags", [ta], lambda: a.without_tags())
        add("c_counts", [ta], lambda: " ".join(map(str, [a.num_measurements, a.num_detectors, a.num_observables,
                                                         a.num_ticks, a.num_sweep_bits])))
        add("c_coords", [ta], lambda: ";".join(f"{k}:{','.join(fmt_num(x) for x in v)}"
                                              for k, v in sorted(a.get_detector_coordinates().items())))
        tolerance = rng.choice([0, 0.05, 0.2])
        other = rng.choice([a, b, stim.Circuit(ta.replace("0.1", "0.15")), stim.Circuit(ta.replace("[a]", ""))])
        add("c_approx", [ta, other, tolerance], lambda: a.approx_equals(other, atol=tolerance))
        d, e = stim.DetectorErrorModel(shaped_model(rng)), stim.DetectorErrorModel(shaped_model(rng))
        add("d_add", [d, e], lambda: d + e)
        k = rng.choice([0, 1, 3])
        add("d_mul", [d, k], lambda: d * k)
        m = len(d)
        first, by = rng.randrange(0, m), rng.choice([1, 2, -1])
        most = (m - first + by - 1) // by if by > 0 else first // -by + 1
        count = rng.randrange(0, most + 1)
        end = first + by * count
        add("d_slice", [d, first, by, count], lambda: d[first:(None if end < 0 else end):by])
        add("d_without_tags", [d], lambda: d.without_tags())
        add("d_coords", [d], lambda: ";".join(f"{k}:{','.join(fmt_num(x) for x in v)}"
                                             for k, v in sorted(d.get_detector_coordinates().items())))
    for _ in range(200):
        c = stim.Circuit(rec_circuit(rng, certain=True, noisy=False))

        def signs():
            d, o = c.reference_detector_and_observable_signs()
            return "".join("1" if x else "0" for x in d) + " " + "".join("1" if x else "0" for x in o)

        add("c_signs", [c], signs)


def untested_leftcases(rng, add):
    """What no other case tests, where Stim's Python reaches it."""
    import numpy as np

    for _ in range(60):
        a, b = stim.Circuit(shaped_circuit(rng)), stim.Circuit(shaped_circuit(rng))
        ta, tb, n = str(a), str(b), len(a)
        at, count, tag = rng.randrange(0, n + 1), rng.choice([1, 2, 1000000000000]), rng.choice(["", "a"])

        def with_block(where):
            def f():
                c = a.copy()
                block = stim.CircuitRepeatBlock(count, b, tag=tag)
                c.append(block) if where is None else c.insert(where, block)
                return c

            return f

        add("c_insert_block", [ta, at, count, tb, tag], with_block(at))
        add("c_append_block", [ta, count, tb, tag], with_block(None))

        def appended():
            c = a.copy()
            c.append_from_stim_program_text(tb)
            return c

        add("c_append_text", [ta, tb], appended)
        # Stim's `c += c` writes a fused target twice, so the other one is a copy.
        add("c_append_self", [ta], lambda: a + a.copy())

        # Stim keeps the inserted circuit's targets and tags by reference, so it is held while we print.
        held = a.copy()

        def inserted_self():
            c = a.copy()
            c.insert(at, held)
            return c

        add("c_insert_self", [ta, at], inserted_self)

        def cleared():
            c = a.copy()
            c.clear()
            c.append_from_stim_program_text(tb)
            return c

        add("c_clear", [ta, tb], cleared)
        d = stim.DetectorErrorModel(shaped_model(rng))
        add("d_append_self", [d], lambda: d + d.copy())

    # Files: read and written by both, under build/.
    folder = pathlib.Path(__file__).resolve().parent.parent / "build/cli-work/files"
    folder.mkdir(parents=True, exist_ok=True)
    circuits = ["", "\n", "H 0", "H 0\n", "H 0\r\nH 1\r\n", "H 0\rH 1", "REPEAT 2 {\r\n    M 0\r\n}\r\n",
                "REPEAT 3 {\n    REPEAT 2 {\n        H[a b] 0\n    }\n    TICK[\\C\\B]\n}", "# only a comment",
                "H 0 # trailing", "REPEAT 2 {\n    H 0\n", "}", "H[ü] 0", "NOT_A_GATE 0", "\tH\t0\t"]
    circuits += [shaped_circuit(rng) for _ in range(20)]
    models = ["", "\n", "error(0.1) D0", "error(0.1) D0\r\ndetector D1\r\n",
              "repeat[x] 2 {\n    error[y](0.1) D0 ^ D1 L0\n    shift_detectors 2\n}\n", "# c", "error(2) D0"]
    models += [shaped_model(rng) for _ in range(10)]
    for kind, texts, cls in [("c", circuits, stim.Circuit), ("d", models, stim.DetectorErrorModel)]:
        for k, text in enumerate(texts):
            path = folder / f"{kind}{k}"
            path.write_bytes(text.encode())
            add(f"{kind}_from_file", [path], lambda: cls.from_file(str(path)))
        for path in [folder / "no_such_file", folder]:
            # Stim's Python reads a folder as an empty file; we refuse it, as it refuses a missing one.
            add(f"{kind}_from_file", [path], lambda: (_ for _ in ()).throw(ValueError()))
        for k, text in enumerate(texts):
            try:
                value = cls(text)
            except (ValueError, IndexError):
                continue

            def written():
                path = folder / f"{kind}_stim_{k}"
                value.to_file(str(path))
                return "true" + path.read_bytes().decode()

            add(f"{kind}_to_file", [value, folder / f"{kind}_ours_{k}"], written)

    # Pauli strings and their matrices.
    def matrix_text(m):
        return ";".join(" ".join(f"{fmt_num(float(c.real) + 0.0)},{fmt_num(float(c.imag) + 0.0)}" for c in row) for row in m)

    def pauli_text(n):
        return rng.choice(["+", "-", "+i", "-i"]) + "".join(rng.choice("_XYZ") for _ in range(n))

    for _ in range(150):
        p = pauli_text(rng.randrange(0, 4))
        endian = rng.choice(["little", "big"])
        ps = stim.PauliString(p)
        add("p_matrix", [p, endian], lambda: matrix_text(ps.to_unitary_matrix(endian=endian)))
        m = np.array(ps.to_unitary_matrix(endian=endian), dtype=np.complex64)
        change = rng.choice(["none", "none", "phase", "entry", "row"])
        if change == "phase":
            m = m * np.complex64(np.exp(1j * rng.uniform(0, 6.28)))
        elif change == "entry":
            m[rng.randrange(len(m)), rng.randrange(len(m))] = rng.choice([1, -1, 1j, 0, 0.5])
        elif change == "row":
            m = m[:-1] if rng.random() < 0.5 else m[:, :-1]
        if m.size:
            unsigned = rng.choice([0, 1])
            add("p_from_matrix", [";".join(" ".join(f"{float(c.real)},{float(c.imag)}" for c in row) for row in m),
                                  endian, unsigned],
                lambda: stim.PauliString.from_unitary_matrix(m.tolist(), endian=endian, unsigned=bool(unsigned)))
        q = pauli_text(rng.randrange(0, 70))
        r = pauli_text(rng.randrange(0, 300))

        def extended():
            phase, value = stim.PauliString(q).extended_product(stim.PauliString(r))
            name = {1: "1", -1: "-1", 1j: "i", -1j: "-i"}[complex(phase)]
            return f"{name} {value}"

        add("p_extended", [q, r], extended)
    for _ in range(150):
        n = rng.randrange(1, 5)
        t = stim.Tableau.random(n) if rng.random() < 0.6 else None
        if t is None:
            xs = [stim.PauliString(rng.choice("+-") + "".join(rng.choice("_XYZ") for _ in range(n))) for _ in range(n)]
            zs = [stim.PauliString(rng.choice("+-") + "".join(rng.choice("_XYZ") for _ in range(n))) for _ in range(n)]
        else:
            # Stim.Tableau.random has no seed, so the generators come from a seeded circuit.
            c = stim.Circuit("\n".join(rng.choice(["H", "S", "SQRT_X", "X", "Z"]) + f" {rng.randrange(n)}" if n < 2 or
                                       rng.random() < 0.6 else "CX {} {}".format(*rng.sample(range(n), 2))
                                       for _ in range(12)) + f"\nI {n - 1}")
            t = stim.Tableau.from_circuit(c)
            xs, zs = [t.x_output(k) for k in range(n)], [t.z_output(k) for k in range(n)]
        add("t_conj", [" ".join(map(str, xs)), " ".join(map(str, zs))],
            lambda: stim.Tableau.from_conjugated_generators(xs=xs, zs=zs))

    for name, gate in stim.gate_data().items():
        def unitary():
            m = gate.unitary_matrix
            if m is None:
                return "none"
            d = lambda x: f"{float(x) + 0.0:.4f}".replace("-0.0000", "0.0000")
            return ";".join(" ".join(f"{d(c.real)},{d(c.imag)}" for c in row) for row in m)

        add("g_unitary", [name], unitary)
        for alias in gate.aliases:
            add("g_aliases", [alias], lambda: " ".join(sorted(gate.aliases)))
        add("g_inverse", [name], lambda: gate.generalized_inverse.name)
    add("all_cliffords", [], lambda: stim.CliffordString.all_cliffords_string())

    for _ in range(100):
        words = [rng.choice(["!", ""]) + rng.choice("XYZ") + str(rng.choice([0, 1, 5, 16777215])) for _ in
                 range(rng.randrange(0, 4))]
        if rng.random() < 0.1:
            words.append(rng.choice(["3", "rec[-1]", "*", "sweep[0]"]))
        invert = rng.choice([0, 1])

        def combined():
            targets = []
            for w in words:
                bare = w.lstrip("!")
                if bare[0] in "XYZ":
                    make = {"X": stim.target_x, "Y": stim.target_y, "Z": stim.target_z}[bare[0]]
                    targets.append(make(int(bare[1:]), invert=w.startswith("!")))
                else:
                    targets.append(stim.GateTarget(3) if w == "3" else stim.target_rec(-1) if w[0] == "r" else
                                   stim.target_combiner() if w == "*" else stim.target_sweep_bit(0))
            return " ".join(map(repr, stim.target_combined_paulis(targets, invert=bool(invert))))

        add("combined", [" ".join(words), invert], combined)

    cliffords = str(stim.CliffordString.all_cliffords_string()).split(",")
    for _ in range(150):
        q, r = pauli_text(rng.randrange(0, 70)), pauli_text(rng.randrange(0, 70))
        add("p_concat", [q, r], lambda: stim.PauliString(q) + stim.PauliString(r))
        k = rng.randrange(0, 9)
        add("p_repeat", [q, k], lambda: stim.PauliString(q) * k)
        by = rng.choice(["1", "-1", "i", "-i"])
        add("p_divide", [q, by], lambda: stim.PauliString(q) / {"1": 1, "-1": -1, "i": 1j, "-i": -1j}[by])
        width = rng.randrange(1, 8)
        p = rng.choice("+-") + "".join(rng.choice("_XYZ") for _ in range(width))
        a, b = rng.sample(range(width), 2) if width > 1 else (0, 0)
        inst = rng.choice([f"H {a}", f"C_XYZ {a} {b}", f"SQRT_Y_DAG {a}", f"S {a} {a}", "TICK", f"M {a}", f"R {a}",
                           f"X_ERROR(0.1) {a}"] + ([f"CX {a} {b}", f"ISWAP {a} {b} {b} {a}", f"SPP X{a}*Z{b}",
                                                     f"SPP_DAG Y{a}", f"MPP X{a}*X{b}", f"XCY {a} {b}"] if a != b else []))
        operation = stim.Circuit(inst)[0]
        add("p_after", [p, inst], lambda: stim.PauliString(p).after(operation))
        add("p_before", [p, inst], lambda: stim.PauliString(p).before(operation))
        length = rng.randrange(1, 40)
        left = [rng.choice(cliffords) for _ in range(length)]
        right = [rng.choice(cliffords) for _ in range(rng.choice([length, rng.randrange(1, 40)]))]
        add("cliff_times", [" ".join(left), " ".join(right)],
            lambda: repr(stim.CliffordString(",".join(left)) * stim.CliffordString(",".join(right))))

    group_leftcases(rng, add)
    frame_leftcases(rng, add)
    for _ in range(150):
        p = rng.choice("+-") + "".join(rng.choice("_XYZ") for _ in range(rng.choice([0, 1, 5, 70, 300])))
        wanted = "".join(rng.choice("IxXyYzZ_q" if rng.random() < 0.05 else "IxXyYzZ_")
                         for _ in range(rng.randrange(0, 4)))
        add("p_indices", [p, wanted], lambda: " ".join(map(str, stim.PauliString(p).pauli_indices(wanted))))
    for _ in range(40):
        words = [rng.choice(["D0", "D7", "L2", "^"]) for _ in range(rng.randrange(0, 6))]
        try:
            m = stim.DetectorErrorModel("error(0.1) " + " ".join(words))
        except ValueError:
            continue
        add("d_groups", [m], lambda: ";".join(" ".join(map(str, g)) for g in m[0].target_groups()))


def group_leftcases(rng, add):
    """`CircuitInstruction.target_groups` of every gate but REPEAT."""
    for name, gate in stim.gate_data().items():
        if name == "REPEAT":
            continue
        for _ in range(4):
            count = rng.choice([0, 1, 2, 4, 6])
            if gate.takes_pauli_targets and not gate.takes_measurement_record_targets or name in ("MPP", "SPP", "SPP_DAG"):
                if name in ("MPP", "SPP", "SPP_DAG"):
                    words = ["*".join(rng.choice(["", "!"]) + rng.choice("XYZ") + str(q) for q in
                                      rng.sample(range(8), rng.randrange(1, 4))) for _ in range(count)]
                else:
                    words = [rng.choice("XYZ") + str(q) for q in rng.sample(range(8), count)]
            elif name in ("DETECTOR", "OBSERVABLE_INCLUDE"):
                words = [f"rec[-{rng.randrange(1, 9)}]" for _ in range(count)]
            else:
                words = [str(q) for q in rng.sample(range(16), count // 2 * 2 if gate.is_two_qubit_gate else count)]
            arguments = {"PAULI_CHANNEL_1": "(0.1, 0.1, 0.1)", "HERALDED_PAULI_CHANNEL_1": "(0, 0.1, 0.1, 0.1)",
                         "PAULI_CHANNEL_2": "(" + ", ".join(["0.01"] * 15) + ")",
                         "OBSERVABLE_INCLUDE": "(1)"}.get(name, "(0.125)" if gate.is_noisy_gate and
                                                          not gate.produces_measurements else "")
            try:
                c = stim.Circuit(" ".join([name + arguments, *words]))
            except ValueError:
                continue
            if len(c):
                add("c_groups", [c], lambda: ";".join(" ".join(map(repr, g)) for g in c[0].target_groups()))


def frame_leftcases(rng, add):
    """The frames of single shots, past the first word and past the first 1,024."""
    import numpy as np

    for case in range(40):
        batch = rng.choice([1, 64, 65, 300, 1100])
        shots = sorted({0, batch - 1, rng.randrange(batch), min(63, batch - 1), min(64, batch - 1),
                        min(255, batch - 1), min(256, batch - 1), min(1023, batch - 1), min(1024, batch - 1)})
        sim = stim.FlipSimulator(batch_size=batch, disable_stabilizer_randomization=True, num_qubits=4)
        steps, recorded = [], 0
        for _ in range(rng.randrange(2, 9)):
            kind = rng.choice(["do", "do", "set", "bcast", "meas", "flip"])
            if kind == "do":
                lines = []
                for _ in range(rng.randrange(1, 6)):
                    a, b = rng.sample(range(4), 2)
                    line = rng.choice([f"H {a}", f"S {a}", f"SQRT_X {a}", f"C_XYZ {a}", f"CX {a} {b}", f"CZ {a} {b}",
                                       f"SWAP {a} {b}", f"ISWAP {a} {b}", f"SQRT_XX {a} {b}", f"M {a}", f"MX {a}",
                                       f"MR {a}", f"R {a}", f"MPP X{a}*Z{b}", f"MZZ {a} {b}", f"X_ERROR(1) {a}",
                                       "DETECTOR rec[-1]" if recorded else "TICK"])
                    recorded += line.startswith(("M", "MPP"))
                    lines.append(line)
                text = "\n".join(lines)
                sim.do(stim.Circuit(text))
                steps.append("do:" + text)
            elif kind == "set":
                pauli, q, k = rng.choice("_XYZ"), rng.randrange(4), rng.choice(shots)
                sim.set_pauli_flip(pauli, qubit_index=q, instance_index=k)
                steps.append(f"set:{pauli}:{q}:{k}")
            elif kind == "flip":
                pauli, q, k = rng.randrange(4), rng.choice([0, 3, 4, 6, 300]), rng.choice(shots)
                k = k - batch if rng.random() < 0.3 else k
                sim.set_pauli_flip("IXYZ"[pauli], qubit_index=q, instance_index=k)
                steps.append(f"flip:{pauli}:{q}:{k}")
            elif kind == "bcast":
                pauli, every, p = rng.randrange(4), rng.choice([1, 2, 5, 97]), rng.choice([0, 1, 1])
                mask = np.array([[(q * 7 + s * 13) % every == 0 for s in range(batch)] for q in range(4)], dtype=np.bool_)
                # Stim applies the error everywhere the mask says when p is 0, so it is not asked then.
                if p:
                    sim.broadcast_pauli_errors(pauli="IXYZ"[pauli], mask=mask, p=p)
                elif sim.num_qubits < 4:
                    raise AssertionError("the simulator has its four qubits")
                steps.append(f"bcast:{pauli}:{every}:{p}")
            else:
                count, every = rng.randrange(1, 4), rng.choice([1, 2, 7])
                flips = np.array([[(k * 5 + s * 3) % every == 0 for s in range(batch)] for k in range(count)],
                                 dtype=np.bool_)
                sim.append_measurement_flips(flips)
                recorded += count
                steps.append(f"meas:{count}:{every}")

        def answer():
            lines = []
            for k in shots:
                m = "".join("1" if x else "0" for x in sim.get_measurement_flips(instance_index=k))
                d = "".join("1" if x else "0" for x in sim.get_detector_flips(instance_index=k))
                lines.append(f"{k} {sim.peek_pauli_flips(instance_index=k)} {m} {d}")
            return "\n".join(lines)

        add("frame", [" ".join(map(str, shots)), batch, "\x03".join(steps)], answer)


def fmt_num(x):
    return str(int(x)) if x == int(x) else repr(x)


def command_leftcases(rng):
    """Error messages with circuit stack traces."""
    texts = [
        "R 0\nH 0\nM 0\nDETECTOR rec[-1]\n",
        "H 0\nTICK\nREPEAT 3 {\n    R 0\n    H 0\n    TICK\n    M 0\n    DETECTOR rec[-1]\n}\n",
        "REPEAT 2 {\n    REPEAT 2 {\n        PAULI_CHANNEL_1(0.1, 0.2, 0.3) 0\n    }\n}\nM 0\nDETECTOR rec[-1]\n",
        "QUBIT_COORDS(1, 2) 0\nRX 0\nTICK\nM 0\nDETECTOR(5) rec[-1]\n",
        "RX 0 1\nMPP Z0*Z1\nMX 0\nOBSERVABLE_INCLUDE(0) rec[-1]\n",
        "ELSE_CORRELATED_ERROR(0.1) X0\nM 0\n",
        "X_ERROR(0.1) 0\nM 0\nDETECTOR rec[-1]\nDETECTOR rec[-1]\nDETECTOR rec[-1]\nX_ERROR(0.2) 1\n",
    ]
    cases = [Case(["analyze_errors"], t) for t in texts]
    cases += [Case(["analyze_errors", "--decompose_errors"], t) for t in texts]
    cases += [Case(["analyze_errors", "--fold_loops"], t) for t in texts]
    return cases


GENERATORS = {"help": help_cases, "choose": choose_cases, "args": args_cases, "e2e": e2e_cases, "repl": repl_cases}


def with_our_list(want, work):
    """`help` with no topic is Stim's text and then the list of the commands of commands_help_list.txt, which
    check_commands.sh holds to be what our `help` adds. Any other answer is Stim's as it is."""
    global FULL_HELP
    if FULL_HELP is None:
        FULL_HELP = run_stim(Case(["help"]), work / "full-help").out
    if want.status == 0 and want.out == FULL_HELP:
        added = pathlib.Path(__file__).with_name("commands_help_list.txt").read_bytes()
        return want._replace(out=want.out + added)
    return want


FULL_HELP = None


def command_row(row, programs, work, keep=None):
    """Runs a row of command lines: Stim against `programs[0]`."""
    cases = GENERATORS[row](random.Random(SEED + len(row) * 7 + ord(row[0]))) if row != "leftout" else \
        command_leftcases(random.Random(SEED))
    wrong, skipped, refused = [], collections.Counter(), 0
    for k, case in enumerate(cases):
        if case.how == "refuse":
            want = Result(1, b"", b"", {})
        else:
            want = run_stim(case, work / "stim")
            if str(programs[0]) != "STIM":
                want = with_our_list(want, work)
        if isinstance(want.status, int) and want.status < 0:
            skipped["stim-crashes"] += 1
            continue
        if any("sample" in a for a in case.argv[:1]) and "HERALDED" in case.stdin.decode(errors="ignore"):
            skipped["shots-1-heralded"] += 1
            continue
        got = run_stim(case, work / "ours") if str(programs[0]) == "STIM" else run_ours(programs[0], case, work / "ours")
        refused += want.status != 0
        if case.how == "refuse" and str(programs[0]) != "STIM":
            why = None if got.status == 1 and b"not ported" in got.err else f"not refused as not ported: {got.err[:100]!r}"
        elif case.how == "refuse":
            why = None
        else:
            why = differs(case, want, got)
        if why:
            wrong.append((case, why))
    return cases, wrong, skipped, refused


def library_row(programs, work):
    cases = leftcases(random.Random(SEED + 77))
    if str(programs[0]) == "STIM":
        return len(cases), [], None
    lines = "".join("\t".join([op, *(a.replace("\n", "\x01").replace("\r", "\x02") for a in args)]) + "\n"
                    for op, args, _ in cases)
    done = subprocess.run([str(programs[0]), "leftcases"], input=lines.encode(), capture_output=True, timeout=600)
    got = done.stdout.decode().split("\n")[:-1]
    wrong = []
    for k, (op, args, want) in enumerate(cases):
        answer = got[k].replace("\x01", "\n").replace("\x02", "\r") if k < len(got) else f"(no answer; exit {done.returncode} {done.stderr[:150]!r})"
        if answer != want:
            wrong.append(((op, args), f"{first_difference(answer.encode(), want.encode())}"))
    return len(cases), wrong, done.stdout


def widths_row(programs, work):
    total, wrong = 0, []
    for row, generator in [*GENERATORS.items(), ("leftout", None)]:
        cases = generator(random.Random(SEED + len(row) * 7 + ord(row[0]))) if generator else \
            command_leftcases(random.Random(SEED))
        for case in cases:
            results = [run_ours(p, case, work / "width") for p in programs]
            total += 1
            compare = case
            unseeded = case.how == "shape" and "--seed" not in " ".join(case.argv)
            if not unseeded:
                compare = Case(case.argv, case.stdin, case.files, "exact")
            for other in results[1:]:
                why = differs(compare, results[0], other)
                if why:
                    wrong.append((case, why))
                    break
    outputs = [library_row([p], work)[2] for p in programs]
    if len(set(outputs)) != 1:
        wrong.append((("leftcases", []), "differ"))
    return total, wrong


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("row", choices=[*GENERATORS, "leftout", "widths"])
    parser.add_argument("--cases", type=pathlib.Path)
    parser.add_argument("--work", type=pathlib.Path, required=True)
    for w in (64, 128, 256):
        parser.add_argument(f"--program{w}", required=True)
    args = parser.parse_args()
    programs = [args.program64, args.program128, args.program256]
    for p in programs:
        if p != "STIM" and not pathlib.Path(p).exists():
            sys.exit(f"{p} is not built")
    work = args.work / args.row
    work.mkdir(parents=True, exist_ok=True)
    if args.row == "widths":
        total, wrong = widths_row(programs, work)
        summary = f"{total} command lines and the library cases give the same output at 64, 128 and 256 bits"
    else:
        cases, wrong, skipped, refused = command_row(args.row, programs[2:], work)
        summary = f"{len(cases)} command lines, {refused} refused by Stim"
        if skipped:
            summary += f", left out {dict(skipped)}"
        if args.row == "e2e" and len(cases) - sum(skipped.values()) < 1000:
            sys.exit("fewer than 1,000 command lines")
        if args.row == "leftout":
            n, more, _ = library_row(programs[2:], work)
            wrong += more
            summary += f"; {n} library cases"
    if wrong:
        groups = collections.Counter()
        shown = 0
        for case, why in wrong:
            key = case.argv[0] if isinstance(case, Case) and case.argv else (case[0] if isinstance(case, tuple) else "")
            groups[key] += 1
            if groups[key] <= 2 and shown < int(os.environ.get("CLI_SHOW", "8")):
                shown += 1
                print(f"  {case.argv if isinstance(case, Case) else case[0]}"
                      f"{' <' + repr(case.stdin[:80]) if isinstance(case, Case) else ' ' + repr(case[1])[:100]}: {why[:400]}")
        sys.exit(f"{len(wrong)} wrong of {summary}: {dict(groups.most_common(12))}")
    print(summary)


main()
