# Part of RattleStim. Apache License 2.0; see LICENSE and NOTICE.
"""Rows 3 to 7 of check_search.sh. The expected answers are Stim 1.16.0's.

    split     the error model with each splitting option, folded and not, from the library and from analyze_errors
    searches  the shortest graphlike error, the hypergraph search with its limits, and the two SAT problems
    refusals  inputs that Stim refuses must be answered `error`, without a crash
    meaning   the parts of split errors, the errors found, and shortest lengths, checked without Stim's functions
    widths    the answers of the four rows above are the same bytes at 64, 128 and 256 bits

A program given as the word STIM is Stim itself, which is how each row's generator is tried before there is
anything to compare it with.

Our side is `rattlestim search`, a command of ours: one case a line on standard input, `op\\targ\\t...`, with a
newline written as `;`, and one line of answer for each. A refusal is the word `error`.

    dem     flags threshold circuit   flags: decompose, fold, ignore failures, block remnant edges, gauge
    cshortg ignore circuit            Circuit.shortest_graphlike_error
    chyper  a b c circuit             Circuit.search_for_undetectable_logical_errors
    csats   circuit                   Circuit.shortest_error_sat_problem
    csatl   q circuit                 Circuit.likeliest_error_sat_problem
    shortg  ignore model              DetectorErrorModel.shortest_graphlike_error
    shorth  a b c model               find_undetectable_logical_error (C++, through check/search_oracle.cc)
    sats    model                     shortest_error_sat_problem (C++)
    satl    q model                   likeliest_error_sat_problem (C++)

Where Stim 1.16.0 is wrong, its answer is put right before it is compared, or the case is left out by one of the
names in LEFT_OUT. The faults, each shown by check `meaning` or by the format it writes:

    graphlike-ignore-separator  with ignore_ungraphlike_errors, every error that has a `^` is dropped, though the
                                documentation calls an error decomposed into graphlike parts graphlike
    graphlike-repeated-target   a detector named twice in one part counts as two symptoms, though the two cancel
    sat-unflipped-observable    an observable no error flips is written as variable 18446744073709551615
    sat-clause-count            the header counts soft clauses of weight 0, which are not written
    certain-error               an error of probability 1 gets an infinite weight: every other soft clause is
                                dropped and its own weight is 9223372036854775808. Left out, checked in `meaning`
"""
import argparse
import collections
import itertools
import math
import pathlib
import random
import subprocess
import sys
import types

import stim

WIDTHS = (64, 128, 256)
SEED = 20261225
RANDOM_CIRCUITS = 520
RANDOM_MODELS = 560
INF = 18446744073709551615
NO_LITERAL = str(INF)

LEFT_OUT = {
    "certain-error": "likeliest_error_sat_problem with an error of probability 1",
}


def load_flows_rows():
    """check/flows_rows.py, which calls main() as its last line, without that call."""
    path = pathlib.Path(__file__).with_name("flows_rows.py")
    text = path.read_text()
    assert text.endswith("\nmain()\n")
    module = types.ModuleType("flows_rows")
    module.__file__ = str(path)
    exec(compile(text[:-len("main()\n")], str(path), "exec"), module.__dict__)
    return module


flows = load_flows_rows()
base = flows.base
Case = base.Case


def stim_answer(f, show=str):
    try:
        return show(f())
    except (ValueError, IndexError, TypeError, KeyError, RuntimeError, OverflowError):
        return "error"


# Circuits.

def basis_noise(rng, n):
    """Noise around a circuit that stays in the computational basis, so that every parity is determined."""
    p = rng.choice(["0.125", "0.001", "0.25", "0.0123456789", "0.5"])
    r = rng.random()
    a, b = rng.sample(range(n), 2)
    if r < 0.18:
        return f"{rng.choice(['X', 'Y'])}_ERROR({p}) {a}"
    if r < 0.30:
        return f"DEPOLARIZE1({p}) {a}"
    if r < 0.48:
        return f"DEPOLARIZE2({p}) {a} {b}"
    if r < 0.62:
        many = rng.sample(range(n), rng.randrange(1, min(n, 6) + 1))
        return f"E({p}) " + " ".join(f"{rng.choice('XXY')}{q}" for q in many)
    if r < 0.70:
        return f"PAULI_CHANNEL_1(0.01, 0.02, 0.03) {a}"
    if r < 0.76:
        return "PAULI_CHANNEL_2(" + ", ".join(["0.004"] * 15) + f") {a} {b}"
    if r < 0.80:
        return f"E(0.01) X{a}\nELSE_CORRELATED_ERROR(0.02) X{b}"
    if r < 0.86:
        return f"HERALDED_ERASE(0.01) {a}"
    if r < 0.90:
        return f"HERALDED_PAULI_CHANNEL_1(0.01, 0.02, 0, 0) {a}"
    if r < 0.95:
        return f"M({p}) {a}"
    return f"X_ERROR[t{rng.randrange(2)}]({p}) {a}"


def basis_detectors(rng, results, count, observables):
    lines = []
    for _ in range(count):
        picked = rng.sample(range(1, results + 1), min(results, rng.choice([1, 1, 2, 2, 3, 4])))
        lines.append("DETECTOR " + " ".join(f"rec[-{k}]" for k in picked))
    for _ in range(observables):
        picked = rng.sample(range(1, results + 1), min(results, rng.choice([1, 2, 3])))
        number = rng.choice([0, 0, 1, 2]) if rng.random() < 0.97 else rng.choice([63, 64, 70])
        lines.append(f"OBSERVABLE_INCLUDE({number}) " + " ".join(f"rec[-{k}]" for k in picked))
    return lines


def basis_round(rng, n, steps):
    lines = []
    for _ in range(steps):
        if rng.random() < 0.55:
            lines.append(basis_noise(rng, n))
        else:
            a, b = rng.sample(range(n), 2)
            lines.append(rng.choice([f"CX {a} {b}", f"CX {a} {b}", f"SWAP {a} {b}", f"X {a}", "TICK"]))
    return lines


def basis_circuit(rng):
    """Many detectors over few qubits, so that an error flips many and must be split."""
    n = rng.choice([2, 3, 4, 5, 6, 8]) if rng.random() > 0.03 else 20
    lines = [f"R {' '.join(map(str, range(n)))}"]
    lines += basis_round(rng, n, rng.randrange(1, 10))
    lines.append(f"M {' '.join(map(str, range(n)))}")
    text = "\n".join(lines)
    results = stim.Circuit(text).num_measurements
    lines += basis_detectors(rng, results, rng.randrange(1, 9), rng.randrange(0, 3))
    return str(stim.Circuit("\n".join(lines)))


def basis_loop(rng):
    """The same round again and again, inside REPEAT, for folding and for splitting at each flush."""
    n = rng.choice([2, 3, 4, 5])
    qubits = " ".join(map(str, range(n)))
    round_lines = basis_round(rng, n, rng.randrange(1, 6)) + [f"MR {qubits}" if rng.random() < 0.6 else f"M {qubits}"]
    count = stim.Circuit("\n".join(round_lines)).num_measurements
    body = list(round_lines)
    for _ in range(rng.randrange(1, 4)):
        here = rng.sample(range(1, count + 1), min(count, rng.choice([1, 2])))
        before = rng.sample(range(1, count + 1), min(count, rng.choice([0, 1, 2])))
        body.append("DETECTOR " + " ".join([f"rec[-{k}]" for k in here] + [f"rec[-{count + k}]" for k in before]))
    if rng.random() < 0.3:
        body.append(f"OBSERVABLE_INCLUDE({rng.randrange(2)}) rec[-{rng.randrange(1, count + 1)}]")
    if rng.random() < 0.3:
        body.append("SHIFT_COORDS(0, 1)")
    times = rng.choice([1, 2, 5, 13, 100, 997])
    block = "REPEAT %d {\n%s\n}" % (times, "\n".join("    " + x for line in body for x in line.split("\n")))
    lines = [f"R {qubits}"] + round_lines + [block, f"M {qubits}", "DETECTOR rec[-1] rec[-2]",
                                            "OBSERVABLE_INCLUDE(0) rec[-1]"]
    return str(stim.Circuit("\n".join(lines)))


def random_circuits(rng, count):
    out = []
    while len(out) < count:
        r = len(out) % 10
        if r < 5:
            out.append(basis_circuit(rng))
        elif r < 8:
            out.append(basis_loop(rng))
        else:
            out.append(flows.checked_circuit(rng))
    return out


# Error models.

def random_model(rng, small=False):
    """A model written directly: unsorted, with duplicate and zero-probability errors, parts joined by `^`."""
    detectors = rng.randrange(1, 7)
    observables = rng.choice([0, 1, 1, 2, 3])
    lines = []
    errors = rng.randrange(0, 11 if small else 15)
    for _ in range(errors):
        parts = []
        for _ in range(rng.choice([1, 1, 1, 1, 2, 3])):
            k = rng.choice([0, 1, 1, 2, 2, 2, 3, 4])
            names = [f"D{d}" for d in rng.sample(range(detectors), min(k, detectors))]
            if names and rng.random() < 0.04:
                names.append(names[0])
            if observables and rng.random() < 0.3:
                names += [f"L{o}" for o in rng.sample(range(observables), rng.choice([1, 1, min(2, observables)]))]
            rng.shuffle(names)
            if names:
                parts.append(" ".join(names))
        p = rng.choice(["0.1", "0.001", "0.25", "0.3", "0.499", "0.01", "0.125", "0.0000001", "0.1", "0.2"])
        if rng.random() < 0.15:
            p = rng.choice(["0", "0.5", "0.7", "0.999"])
        if rng.random() < 0.02:
            p = "1"
        tag = "[x]" if rng.random() < 0.05 else ""
        lines.append(f"error{tag}({p}) " + " ^ ".join(parts))
    if rng.random() < 0.1:
        lines.append(f"detector D{detectors + rng.randrange(3)}")
    if rng.random() < 0.1:
        lines.append(f"logical_observable L{rng.randrange(4)}")
    if not small and rng.random() < 0.15 and lines:
        cut = rng.randrange(len(lines))
        body = lines[cut:] + [f"shift_detectors {rng.randrange(1, 3)}"]
        lines = lines[:cut] + ["repeat %d {" % rng.randrange(1, 4)] + ["    " + x for x in body] + ["}"]
    if not small and rng.random() < 0.05:
        lines.append(f"error(0.1) D{rng.randrange(100, 130)} L{rng.choice([63, 64, 70, 200])}")
        lines.append(f"error(0.1) D{rng.randrange(100, 130)}")
    return str(stim.DetectorErrorModel("\n".join(lines)))


# What a model says.

def flat_errors(model):
    """(probability, parts) for each error of the flattened model; a part is (detectors, observables), each
    reduced by parity."""
    out = []
    for inst in model.flattened():
        if inst.type != "error":
            continue
        parts = [[]]
        for t in inst.targets_copy():
            if t.is_separator():
                parts.append([])
            else:
                parts[-1].append(t)
        reduced = []
        for part in parts:
            d, o = set(), set()
            for t in part:
                (d if t.is_relative_detector_id() else o).symmetric_difference_update({t.val})
            reduced.append((frozenset(d), frozenset(o)))
        out.append((inst.args_copy()[0], reduced))
    return out


def whole(parts):
    d, o = frozenset(), frozenset()
    for pd, po in parts:
        d, o = d ^ pd, o ^ po
    return d, o


# Stim's faults put right.

def names_of(part):
    return [f"D{d}" for d in sorted(part[0])] + [f"L{o}" for o in sorted(part[1])]


def graphlike_input(text, ignore):
    """The model given to Stim's search, which is then asked without `ignore_ungraphlike_errors`: parts reduced
    by parity, and with `ignore`, errors that have a part of more than two detectors emptied, and decomposed errors
    emptied too, as Stim does (its unit test asserts that, against its documentation)."""
    model = stim.DetectorErrorModel(text)
    lines = []
    for p, parts in flat_errors(model):
        if ignore and (len(parts) > 1 or any(len(d) > 2 for d, _ in parts)):
            parts = []
        lines.append(f"error({p!r}) " + " ^ ".join(" ".join(names_of(x)) for x in parts if x[0] or x[1]))
    if model.num_detectors:
        lines.append(f"detector D{model.num_detectors - 1}")
    if model.num_observables:
        lines.append(f"logical_observable L{model.num_observables - 1}")
    return "\n".join(lines)


def t_graphlike(text, ignore):
    return stim_answer(lambda: stim.DetectorErrorModel(graphlike_input(text, ignore)).shortest_graphlike_error(
        ignore_ungraphlike_errors=False))


def certain(model_text):
    return any(p == 1 for p, _ in flat_errors(stim.DetectorErrorModel(model_text)))


def sat_put_right(want):
    """Stim's WDIMACS with the literal of no variable removed and the header counting the clauses written."""
    if want == "error":
        return want
    lines = want.split("\n")
    head = lines[0].split()
    clauses = [" ".join(w for w in line.split(" ") if w != NO_LITERAL) for line in lines[1:] if line]
    head[3] = str(len(clauses))
    if want == "p wcnf 1 2 3\n3 -1 0\n3 1 0\n":
        return want
    return "\n".join([" ".join(head), *clauses]) + "\n"


# Running our program and the oracle.

def run_lines(command, cases):
    """One answer a case; `crash` for a case that ended the program."""
    answers = []
    while len(answers) < len(cases):
        rest = cases[len(answers):]
        done = subprocess.run(["prlimit", "--as=8000000000", "timeout", "600", *command],
                              input="".join(c.line() + "\n" for c in rest), capture_output=True, text=True)
        got = done.stdout.split("\n")[:-1]
        answers += got[:len(rest)]
        if len(got) < len(rest):
            answers.append("crash")
            print(f"  the program ended (exit {done.returncode}): {done.stderr.strip()[-300:]}")
            if answers.count("crash") > 5:
                answers += ["not run"] * (len(cases) - len(answers))
    return answers


def ask_oracle(args, cases):
    """Fills `want` of the cases whose want is None from the C++ functions."""
    asked = [c for c in cases if c.want is None]
    for case, answer in zip(asked, run_lines([str(args.oracle)], asked)):
        assert answer not in ("crash", "not run"), case.line()[:300]
        case.want = answer.replace(";", "\n")


# Row 3: splitting.

# decompose, fold, ignore failures, block remnant edges, gauge
SPLIT_FLAGS = ["".join(("1", fold, ignore, block, "0"))
               for fold in "01" for ignore in "01" for block in "01"]


def stim_dem(circuit, flags, threshold):
    d, f, i, b, g = (x == "1" for x in flags)
    return stim_answer(lambda: stim.Circuit(circuit).detector_error_model(
        decompose_errors=d, flatten_loops=not f, allow_gauge_detectors=g,
        approximate_disjoint_errors=float(threshold), ignore_decomposition_failures=i,
        block_decomposition_from_introducing_remnant_edges=b))


def split_circuits(args):
    """(name, circuit, threshold) for the 120 circuits and the random ones."""
    rng = random.Random(SEED + 3)
    out = [(name, str(c), "0") for name, c in base.cases_120(args.cases)]
    out += [(f"random {k}", c, "1") for k, c in enumerate(random_circuits(rng, RANDOM_CIRCUITS))]
    return out


def split_cases(args):
    out = []
    for name, c, threshold in split_circuits(args):
        for flags in SPLIT_FLAGS:
            out.append(Case("dem", [flags, threshold, c], stim_dem(c, flags, threshold), name=name))
    return out


def cli_cases(args):
    out = []
    for name, c, threshold in split_circuits(args):
        for flags in SPLIT_FLAGS:
            out.append((name, c, threshold, flags, stim_dem(c, flags, threshold)))
    return out


def run_cli(program, path, threshold, flags):
    words = ["--decompose_errors", "--fold_loops", "--ignore_decomposition_failures",
             "--block_decompose_from_introducing_remnant_edges", "--allow_gauge_detectors"]
    command = ["prlimit", "--as=8000000000", "timeout", "600", program, "analyze_errors",
               *[w for w, on in zip(words, flags) if on == "1"], "--approximate_disjoint_errors", threshold,
               "--in", str(path)]
    done = subprocess.run(command, capture_output=True, text=True)
    if done.returncode == 1 and not done.stdout and done.stderr:
        return "error"
    if done.returncode != 0:
        return "crash"
    return done.stdout[:-1] if done.stdout.endswith("\n") else done.stdout


def command_line_row(args, programs):
    cases = cli_cases(args)
    path = args.work / "cli.stim"
    wrong = []
    for width, program in programs.items():
        mine = cases if width == 256 else cases[::16]
        answers, last = [], None
        for name, c, threshold, flags, want in mine:
            if c != last:
                path.write_text(c + "\n")
                last = c
            answers.append(want if program == "STIM" else run_cli(program, path, threshold, flags))
        (args.work / f"cli.{width}.out").write_text("".join(a.replace("\n", ";") + "\n" for a in answers[::16]
                                                             if width == 256) if width == 256 else
                                                    "".join(a.replace("\n", ";") + "\n" for a in answers))
        if width == 256:
            wrong = [(n, f, c, w, a) for (n, c, _, f, w), a in zip(mine, answers) if a != w]
        elif "crash" in answers:
            sys.exit(f"width {width}: analyze_errors ended without a refusal")
    refused = sum(1 for c in cases if c[4] == "error")
    print(f"analyze_errors: {len(cases)} runs on {len(cases) // len(SPLIT_FLAGS)} circuits ({refused} refused)")
    if wrong:
        print(f"{len(wrong)} runs of analyze_errors differ")
        for n, f, c, w, a in wrong[:3]:
            print(f"  {n}, flags {f}: {c[:500]!r}\n    Stim: {w[:300]!r}\n    ours: {a[:300]!r}")
        sys.exit(1)


# Row 4: the searches.

def explained(result):
    """The errors of the model that Stim's explanations stand for, as sorted lines."""
    return sorted(" ".join(sorted(str(t.dem_target) for t in e.dem_error_terms)) for e in result)


def as_explained(expected):
    def how(answer):
        if expected is None:
            return answer == "error"
        if answer == "error":
            return False
        lines = []
        for line in answer.split(";"):
            if line:
                assert line.startswith("error(1)")
                lines.append(" ".join(sorted(line[len("error(1)"):].split())))
        return sorted(lines) == expected
    return how


def circuit_search(c, op, args):
    """The circuit-level function of Stim's Python."""
    circuit = stim.Circuit(c)
    try:
        if op == "cshortg":
            found = circuit.shortest_graphlike_error(ignore_ungraphlike_errors=args[0] == 1)
        else:
            found = circuit.search_for_undetectable_logical_errors(
                dont_explore_detection_event_sets_with_size_above=args[0],
                dont_explore_edges_with_degree_above=args[1],
                dont_explore_edges_increasing_symptom_degree=bool(args[2]))
    except ValueError:
        return None
    return explained(found)


def circuit_case(name, op, args, c):
    expected = circuit_search(c, op, args)
    return Case(op, [*args, c], "error" if expected is None else "\n".join(expected), as_explained(expected), name)


def circuit_sat(name, c, q):
    if q is None:
        want = stim_answer(lambda: stim.Circuit(c).shortest_error_sat_problem())
        return Case("csats", [c], sat_put_right(want), name=name)
    want = stim_answer(lambda: stim.Circuit(c).likeliest_error_sat_problem(quantization=q))
    return Case("csatl", [q, c], sat_put_right(want), name=name)


def model_cases(name, m, rng, out, left_out, limits):
    for ignore in (0, 1):
        out.append(Case("shortg", [ignore, m], t_graphlike(m, ignore), name=name))
    for a, b, c in limits:
        if (a, b) == (2, 2):
            out.append(Case("shorth", [a, b, c, m], t_graphlike(m, 1), name=name))
        else:
            out.append(Case("shorth", [a, b, c, m], None, name=name))
    out.append(Case("sats", [m], None, name=name))
    q = rng.choice([1, 2, 10, 10, 100, 1000])
    if certain(m):
        left_out["certain-error"] += 1
    else:
        out.append(Case("satl", [q, m], None, name=name))


def search_cases(args, left_out):
    rng = random.Random(SEED + 4)
    out = []
    for index, (name, circuit) in enumerate(base.cases_120(args.cases)):
        c = str(circuit)
        small = "-d3-" in name
        m = str(stim.DetectorErrorModel((args.cases / name / "model.dem").read_text()))
        split = str(circuit.detector_error_model(decompose_errors=True, ignore_decomposition_failures=True))
        wide = [(INF, INF, 0), (6, 6, 1)] if small else []
        model_cases(name, m, rng, out, left_out, [(2, 2, 0), (3, 3, 1), [(4, 4, 0), (3, 2, 0)][index % 2], *wide])
        for ignore in (0, 1):
            out.append(Case("shortg", [ignore, split], t_graphlike(split, ignore), name=name))
            out.append(circuit_case(name, "cshortg", [ignore], c))
        for limit in [(2, 2, 0), (3, 3, 0), (4, 4, 1), (4, 3, 0), *wide]:
            out.append(circuit_case(name, "chyper", list(limit), c))
        out.append(circuit_sat(name, c, None))
        out.append(circuit_sat(name, c, 10))
    every = [(INF, INF, 0), (2, 2, 0), (3, 3, 1), (4, 2, 0), (2, 3, 0), (INF, INF, 1), (3, INF, 0), (INF, 3, 0),
             (0, INF, 0), (INF, 0, 0)]
    for k in range(RANDOM_MODELS):
        m = random_model(rng)
        model_cases(f"model {k}", m, rng, out, left_out, [every[0], every[1], every[2 + k % (len(every) - 2)]])
    for k, c in enumerate(random_circuits(rng, 100)):
        try:
            split = str(stim.Circuit(c).detector_error_model(decompose_errors=True, approximate_disjoint_errors=1,
                                                             ignore_decomposition_failures=True))
        except ValueError:
            continue
        for ignore in (0, 1):
            out.append(Case("shortg", [ignore, split], t_graphlike(split, ignore), name=f"split {k}"))
        out.append(circuit_case(f"circuit {k}", "chyper", [INF, INF, 0], c))
        out.append(circuit_case(f"circuit {k}", "cshortg", [1], c))
        out.append(circuit_sat(f"circuit {k}", c, None))
        if not certain(split):
            out.append(circuit_sat(f"circuit {k}", c, 10))
        else:
            left_out["certain-error"] += 1
    ask_oracle(args, out)
    for c in out:
        if c.op in ("sats", "satl"):
            c.want = sat_put_right(c.want)
    return out


# Row 5: refusals.

def refusal_cases(args):
    out = []

    def model(op, extra, text):
        out.append(Case(op, [*extra, text], None, name=text[:40]))

    for text in ["", "error(0.1) D0 L0", "error(0.1) D0\nerror(0.1) D0 D1\nerror(0.1) D1", "error(0.1) D0 D1",
                 "logical_observable L0", "detector D0\nlogical_observable L0", "error(0) L0",
                 "error(0.1) D0 D1 D2 L0\nerror(0.1) D0\nerror(0.1) D1\nerror(0.1) D2"]:
        model("shortg", [0], text)
    for text in ["", "error(0.1) D0 L0", "error(0.1) D0\nerror(0.1) D1", "error(0.1) D0 D1 D2 L0"]:
        model("shortg", [1], text)
        model("shorth", [INF, INF, 0], text)
    model("shorth", [1, INF, 0], "error(0.1) D0 D1 L0\nerror(0.1) D0\nerror(0.1) D1")
    model("shorth", [INF, 1, 0], "error(0.1) D0 D1 L0\nerror(0.1) D0\nerror(0.1) D1")
    for text in ["error(0.1) Q0", "error(2) D0", "error D0", "repeat 2 {", "detector L0", "error(0.1) ^",
                 "shift_detectors D0", "nonsense"]:
        model("shortg", [1], text)
        model("sats", [], text)
    model("satl", [0], "error(0.1) D0 L0")
    model("satl", [-3], "error(0.1) D0 L0")

    def circuit(op, extra, text):
        out.append(Case(op, [*extra, text], None, name=text[:40]))

    hyper = "E(0.1) X0 X1 X2\nM 0 1 2\nDETECTOR rec[-1]\nDETECTOR rec[-2]\nDETECTOR rec[-3]"
    wide = ("E(0.1) " + " ".join(f"X{q}" for q in range(16)) + "\nDEPOLARIZE1(0.1) 0\nM " +
            " ".join(map(str, range(16))) + "\n" + "\n".join(f"DETECTOR rec[-{k}]" for k in range(1, 17)))
    many = ("DEPOLARIZE1(0.1) 0\nM " + "0 " * 20 + "\n" + "\n".join(f"DETECTOR rec[-{k}]" for k in range(1, 21)))
    large = "X_ERROR(0.1) 0\nM 0\nDETECTOR rec[-1]\nDETECTOR rec[-1]\nDETECTOR rec[-1]\nOBSERVABLE_INCLUDE(64) rec[-1]"
    for flags in ("10000", "10010", "11000"):
        for text in (hyper, wide, many, large):
            circuit("dem", [flags, "0"], text)
    circuit("dem", ["10000", "0"], "R 0\nH 0\nM 0\nDETECTOR rec[-1]")
    circuit("dem", ["10000", "0"], "PAULI_CHANNEL_2(0.01,0.02,0,0,0,0,0,0,0,0,0,0,0,0,0) 0 1\nM 0\nDETECTOR rec[-1]")
    for text in (hyper, "M 0", "X_ERROR(0.1) 0\nM 0\nDETECTOR rec[-1]", "R 0\nH 0\nM 0\nDETECTOR rec[-1]"):
        circuit("cshortg", [0], text)
        circuit("cshortg", [1], text)
        circuit("chyper", [4, 4, 0], text)
    for c in out:
        if c.op in ("shorth", "sats", "satl"):
            continue
        if c.op == "shortg":
            c.want = stim_answer(lambda: stim.DetectorErrorModel(c.args[1]).shortest_graphlike_error(
                ignore_ungraphlike_errors=c.args[0] == "1"))
        elif c.op == "dem":
            c.want = stim_dem(c.args[2], c.args[0], c.args[1])
        else:
            found = circuit_search(c.args[-1], c.op, [int(x) for x in c.args[:-1]])
            c.want = "error" if found is None else None
    ask_oracle(args, out)
    accepted = [c.line()[:200] for c in out if c.want != "error"]
    # One control for each operation, which must be answered: a program that refuses everything would pass.
    good = "error(0.1) D0 L0\nerror(0.1) D0"
    controls = [Case("shortg", [0, good], t_graphlike(good, 0)), Case("shorth", [INF, INF, 0, good], None),
                Case("sats", [good], None), Case("satl", [10, good], None)]
    ask_oracle(args, controls)
    print(f"{len(out)} inputs that Stim refuses; {len(controls)} controls that it answers")
    assert not accepted, f"Stim does not refuse: {accepted[:5]}"
    return out + controls


# Row 6: meaning.

def combined(errors):
    """symptoms -> the probability that an odd number of the errors with those symptoms happen."""
    out = {}
    for p, parts in errors:
        key = whole(parts)
        if not (key[0] or key[1]) or p == 0:
            continue
        old = out.get(key, 0.0)
        out[key] = old * (1 - p) + (1 - old) * p
    return out


def parts_right(reference, may_leave_hyper):
    def how(answer):
        if answer == "error":
            return False
        errors = flat_errors(stim.DetectorErrorModel(answer.replace(";", "\n")))
        if not may_leave_hyper and any(len(d) > 2 for p, parts in errors for d, _ in parts if p):
            return False
        ours = combined(errors)
        return ours.keys() == reference.keys() and all(abs(ours[k] - reference[k]) <= 1e-9 for k in ours)
    return how


def shortest(items):
    """The fewest of `items`, each (detectors, observables), that flip no detector and some observable."""
    for size in range(1, len(items) + 1):
        for chosen in itertools.combinations(items, size):
            d, o = whole(chosen)
            if not d and o:
                return size
    return None


def found_right(items, length):
    """The answer of a search: `length` errors, each one of `items`, that flip no detector and some observable."""
    allowed = set(items)

    def how(answer):
        if length is None:
            return answer == "error"
        if answer == "error":
            return False
        errors = flat_errors(stim.DetectorErrorModel(answer.replace(";", "\n")))
        parts = [whole(x) for _, x in errors]
        d, o = whole(parts)
        return len(errors) == length and not d and bool(o) and all(x in allowed for x in parts)
    return how


def solve(text, errors):
    """Every assignment of the first `errors` variables of a WDIMACS problem that satisfies the hard clauses,
    with the weight of the soft clauses it breaks."""
    lines = text.split("\n")
    _, _, variables, count, top = lines[0].split()
    clauses = [line.split() for line in lines[1:] if line]
    assert len(clauses) == int(count), "the header's clause count"
    hard, soft = [], []
    for words in clauses:
        literals = [int(x) for x in words[1:-1]]
        assert words[-1] == "0" and all(1 <= abs(x) <= int(variables) for x in literals), "a literal out of range"
        (hard if words[0] == top else soft).append((int(words[0]), literals))
    for bits in itertools.product((False, True), repeat=errors):
        value = {k + 1: bits[k] for k in range(errors)}
        changed, sound = True, True
        while changed and sound:
            changed = False
            for _, literals in hard:
                if any(value.get(abs(x)) == (x > 0) for x in literals):
                    continue
                free = [x for x in literals if abs(x) not in value]
                if not free:
                    sound = False
                    break
                if len(free) == 1:
                    value[abs(free[0])] = free[0] > 0
                    changed = True
        if sound:
            cost = sum(w for w, literals in soft if not any(value.get(abs(x)) == (x > 0) for x in literals))
            yield bits, cost


def shortest_sat_right(model_text):
    model = stim.DetectorErrorModel(model_text)
    errors = [whole(parts) for _, parts in flat_errors(model)]
    length = shortest(errors) if model.num_observables else None

    def how(answer):
        if answer == "error":
            return False
        costs = [cost for _, cost in solve(answer.replace(";", "\n"), 1 if not errors or not model.num_observables
                                            else len(errors))]
        return (not costs) if length is None else bool(costs) and min(costs) == length
    return how


def likeliest_sat_right(model_text, q):
    model = stim.DetectorErrorModel(model_text)
    errors = [(p, whole(parts)) for p, parts in flat_errors(model)]
    weight = [0 if p == 0 or p == 1 else math.log((1 - p) / p) for p, _ in errors]

    def allowed(bits):
        chosen = [e for e, b in zip(errors, bits) if b and e[0] > 0]
        d, o = whole([x for _, x in chosen])
        return not d and bool(o) and all(b for (p, _), b in zip(errors, bits) if p == 1)

    def true_cost(bits):
        return sum(w for w, (p, _), b in zip(weight, errors, bits) if b and p > 0)

    best = min((true_cost(bits) for bits in itertools.product((False, True), repeat=len(errors)) if allowed(bits)),
               default=None) if model.num_observables else None
    slack = (len(errors) + 1) * max([abs(w) for w in weight], default=0) / q + 1e-9

    def how(answer):
        if answer == "error":
            return False
        found = list(solve(answer.replace(";", "\n"), 1 if not errors or not model.num_observables else len(errors)))
        if best is None:
            return not found
        if not found:
            return False
        least = min(cost for _, cost in found)
        chosen = [bits for bits, cost in found if cost == least]
        return all(allowed(b) for b in chosen) and min(true_cost(b) for b in chosen) <= best + slack
    return how


def meaning_cases(args):
    rng = random.Random(SEED + 6)
    out = []
    # The parts of every split error multiply back to the error, and each flips at most two detectors.
    for name, c, threshold in split_circuits(args)[::2]:
        try:
            plain = stim.Circuit(c).detector_error_model(approximate_disjoint_errors=float(threshold))
        except ValueError:
            continue
        reference = combined(flat_errors(plain))
        for flags, may in (("10000", False), ("10100", True), ("10010", False), ("10110", True)):
            # A refusal to split is Stim's too, and is row split's to check.
            if stim_dem(c, flags, threshold) != "error":
                out.append(Case("dem", [flags, threshold, c], stim_dem(c, flags, threshold),
                                parts_right(reference, may), name=name))
    # On small models, the shortest length is the one found by trying every set of errors.
    for k in range(400):
        m = random_model(rng, small=True)
        model = stim.DetectorErrorModel(m)
        errors = flat_errors(model)
        for ignore in (0, 1):
            edges = []
            refused = False
            for p, parts in errors:
                if p == 0:
                    continue
                if ignore and len(parts) > 1:
                    continue  # as Stim, whose unit test asserts it
                if any(len(d) > 2 for d, _ in parts):
                    refused |= not ignore
                    continue
                edges += [x for x in parts if x[0] or x[1]]
            items = sorted(set(edges), key=repr)
            length = None if refused else shortest(items) if len(items) <= 18 else "skip"
            if length != "skip":
                out.append(Case("shortg", [ignore, m], t_graphlike(m, ignore), found_right(items, length),
                                name=f"small {k}"))
        items = sorted({whole(parts) for p, parts in errors if p > 0} - {(frozenset(), frozenset())}, key=repr)
        out.append(Case("shorth", [INF, INF, 0, m], None, found_right(items, shortest(items)), name=f"small {k}"))
        out.append(Case("sats", [m], None, shortest_sat_right(m), name=f"small {k}"))
        out.append(Case("satl", [1000, m], None, likeliest_sat_right(m, 1000), name=f"small {k}"))
    # Certain errors, which row searches leaves out.
    for k, m in enumerate(["error(1) D0 L0\nerror(0.1) D0", "error(1) D0\nerror(0.1) D0 L0\nerror(0.2) D0 L1",
                           "error(1) L0\nerror(0.1) D0", "error(1) D0 D1\nerror(0.1) D0 L0\nerror(0.3) D1"]):
        out.append(Case("satl", [1000, m], None, likeliest_sat_right(m, 1000), name=f"certain {k}"))
    ask_oracle(args, out)
    for c in out:
        if c.op in ("sats", "satl"):
            c.want = sat_put_right(c.want)
    return out


SETS = {"split": split_cases, "searches": search_cases, "refusals": refusal_cases, "meaning": meaning_cases}


def stand_in(cases, args):
    """Stim in our place. Its certain errors are the one thing it cannot stand in for."""
    out = []
    for c in cases:
        if c.name.startswith("certain "):
            out.append(None)
        elif c.op in ("cshortg", "chyper") and c.want != "error":
            out.append(";".join(f"error(1) {line}" for line in c.want.split("\n")))
        else:
            out.append(c.want.replace("\n", ";"))
    return out


def right(case, answer):
    if answer in ("crash", "not run"):
        return False
    if callable(case.how):
        try:
            return case.how(answer)
        except (ValueError, IndexError, AssertionError, SyntaxError):
            return False
    return answer == case.want.replace("\n", ";")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("set", choices=[*SETS, "widths"])
    parser.add_argument("--cases", type=pathlib.Path, required=True)
    parser.add_argument("--work", type=pathlib.Path, required=True)
    parser.add_argument("--oracle", type=pathlib.Path, required=True)
    for width in WIDTHS:
        parser.add_argument(f"--program{width}", required=True)
    args = parser.parse_args()
    assert stim.__version__ == "1.16.0", stim.__version__
    programs = {width: getattr(args, f"program{width}") for width in WIDTHS}
    args.work.mkdir(parents=True, exist_ok=True)

    if args.set == "widths":
        for name in [*SETS, "cli"]:
            by_width = []
            for width in WIDTHS:
                path = args.work / f"{name}.{width}.out"
                if not path.exists() or not path.read_bytes():
                    sys.exit(f"no output of set {name} at width {width}")
                by_width.append(path.read_bytes())
            if len(set(by_width)) != 1:
                sys.exit(f"set {name}: the output differs between widths")
            print(f"{name}: {len(by_width[0])} bytes, the same at 64, 128 and 256 bits")
        return

    if not args.oracle.exists():
        sys.exit(f"{args.oracle} is not built")
    left_out = collections.Counter()
    cases = SETS[args.set](args, left_out) if args.set == "searches" else SETS[args.set](args)

    wrong = []
    for width, program in programs.items():
        (args.work / f"{args.set}.{width}.out").unlink(missing_ok=True)
        if program == "STIM":
            answers = stand_in(cases, args)
        else:
            if not pathlib.Path(program).exists():
                sys.exit(f"{program} is not built")
            answers = run_lines([str(program), "search"], cases)
        (args.work / f"{args.set}.{width}.out").write_text("".join(f"{a}\n" for a in answers))
        # The answers at the other widths are only compared with these, by the row `widths`.
        if width == 256:
            wrong = [(c, a) for c, a in zip(cases, answers) if a is not None and not right(c, a)]
        elif "crash" in answers or "not run" in answers:
            sys.exit(f"width {width}: a case ended the program")

    ops = collections.Counter(c.op for c in cases)
    refused = sum(1 for c in cases if c.want == "error")
    print(f"{len(cases)} cases ({refused} refused): {dict(ops)}")
    if left_out:
        print(f"left out of this row, by name, and checked in `meaning`: {dict(left_out)}")
    if wrong:
        by = collections.Counter((c.op, str(c.args[0]) if c.op == "dem" else "") for c, _ in wrong)
        print(f"{len(wrong)} wrong: {by.most_common(10)}")
        for c, a in wrong[:4]:
            print(f"  {c.name}: {c.line()[:700]!r}")
            print(f"    Stim: {str(c.want)[:400]!r}")
            print(f"    ours: {a[:400]!r}")
        sys.exit(1)
    if args.set == "split":
        command_line_row(args, programs)


main()
