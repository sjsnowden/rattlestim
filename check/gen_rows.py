# Part of RattleStim. Apache License 2.0; see LICENSE and NOTICE.
"""Rows 3 to 8 of check_gen.sh. The expected answers are Stim 1.16.0's.

    generate  generated circuits: the calls of the stored cases, other calls, and the `gen` command
    explain   explained errors, with and without a filter and one representative, and through `explain_errors`
    crumble   Crumble links, with and without marked errors and with each option
    refusals  inputs that Stim refuses must be refused, without a crash
    meaning   what an explanation and a link say, checked against the circuit without the functions in question
    widths    the outputs of the five rows above are the same bytes at 64, 128 and 256 bits

A program given as the word STIM is Stim itself, which is how each row's generator is tried before there is anything
to compare it with.

Our side is `rattlestim gencases`: one case a line on standard input, `op\\targ\\t...`, with a newline written as the
byte 1, and one line of answer for each. A refusal is the word `error`. `gen` and `explain_errors` are also run as
commands.

Where Stim is wrong, a case is left out of a comparison by one of the names in LEFT_OUT, or Stim's answer is put
right before comparing (`crumble-mark-in-repeat`). Each is checked in `meaning`.
"""
import argparse
import collections
import itertools
import json
import pathlib
import random
import re
import subprocess
import sys
import types

import stim

WIDTHS = (64, 128, 256)
SEED = 20261231
CASE_COUNT = 120
NL = "\x01"
MARK_SEP = "\x02"

LEFT_OUT = {
    "noisy-mpad": "the error matcher does not explain the flip of a noisy MPAD, and leaves what its undoing added in "
                  "the analyzer for the next noise to be taken for",
    "gauge-detectors": "the error matcher leaves the 50/50 errors of non-deterministic detectors in the analyzer for "
                       "the next noise to be taken for",
    "qubit-coords-twice": "get_final_qubit_coords appends the coordinates of a qubit given twice, against its "
                          "documentation: only the last are returned",
}

PREFIX = "https://algassert.com/crumble#circuit="

HERE = pathlib.Path(__file__).resolve().parent


def load(name):
    """A sibling module that calls main() as its last line, without that call."""
    path = HERE / f"{name}.py"
    text = path.read_text()
    assert text.endswith("\nmain()\n")
    module = types.ModuleType(name)
    module.__file__ = str(path)
    exec(compile(text[:-len("main()\n")], str(path), "exec"), module.__dict__)
    return module


flows = load("flows_rows")
base = flows.base

REFUSED = (ValueError, IndexError, TypeError, KeyError, RuntimeError, OverflowError)


class Case:
    def __init__(self, op, args, want, how="exact", name=None):
        self.op, self.args, self.want, self.how, self.name = op, [str(a) for a in args], want, how, name or op

    def line(self):
        return "\t".join([self.op, *(a.replace("\n", NL) for a in self.args)])


def answer_of(f):
    try:
        return f()
    except REFUSED:
        return "error"


# Stim's answers.

def generated(code, task, rounds, distance, noise):
    return answer_of(lambda: str(stim.Circuit.generated(
        f"{code}:{task}", rounds=rounds, distance=distance, after_clifford_depolarization=noise[0],
        before_round_data_depolarization=noise[1], before_measure_flip_probability=noise[2],
        after_reset_flip_probability=noise[3])))


def explain(circuit, single, dem):
    return stim.Circuit(circuit).explain_detector_error_model_errors(
        dem_filter=None if dem is None else stim.DetectorErrorModel(dem), reduce_to_one_representative_error=single)


def explain_text(circuit, single, dem):
    return answer_of(lambda: "".join(str(e) + "\n" for e in explain(circuit, single, dem)))


# Circuits.

CODES = [("repetition_code", "memory"), ("surface_code", "rotated_memory_x"), ("surface_code", "rotated_memory_z"),
         ("surface_code", "unrotated_memory_x"), ("surface_code", "unrotated_memory_z"), ("color_code", "memory_xyz")]


def stored_cases(args):
    out = []
    for path in sorted(p for p in args.cases.iterdir() if (p / "circuit.stim").is_file()):
        meta = json.loads((path / "meta.json").read_text())
        out.append((meta, (path / "circuit.stim").read_text().rstrip("\n")))
    if len(out) != CASE_COUNT:
        sys.exit(f"{len(out)} cases under {args.cases}, not {CASE_COUNT}")
    return out


def probability(rng):
    if rng.random() < 0.45:
        return 0
    return rng.choice([0.001, 0.01, 0.1, 0.25, 0.5, 1, 1e-9, 0.123456789, 1234567e-7, rng.random()])


def random_call(rng):
    code, task = rng.choice(CODES)
    distance = rng.choice([2, 3, 3, 4, 5, 5, 6, 7, 9, 11])
    rounds = rng.choice([1, 2, 3, 4, 5, 6, 7, 20, 1000, 10**12])
    if code == "color_code":
        distance = rng.choice([3, 5, 7, 9])
        rounds = max(rounds, 2)
    if rng.random() < 0.02:
        distance = 25 if code != "color_code" else 25
    return code, task, rounds, distance, [probability(rng) for _ in range(4)]


ERRORS_NOISE = ["X_ERROR({p}) {q}", "Y_ERROR({p}) {q} {r}", "Z_ERROR[t]({p}) {q}", "DEPOLARIZE1({p}) {q} {r}",
                "DEPOLARIZE2({p}) {q} {r}", "PAULI_CHANNEL_1({p}, 0.01, {p}) {q}", "E({p}) X{q} Z{r}",
                "E({p}) Y{q}\nELSE_CORRELATED_ERROR({p}) Z{r} X{q}", "HERALDED_ERASE({p}) {q} {r}",
                "HERALDED_PAULI_CHANNEL_1({p}, {p}, 0, 0.01) {q}", "I_ERROR({p}) {q}", "II_ERROR({p}) {q} {r}",
                "PAULI_CHANNEL_2(0.01, 0, 0, 0, {p}, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0.02) {q} {r}",
                "M({p}) {q} !{r}", "MX({p}) {q}", "MY({p}) {r}", "MR({p}) {q} {q}", "MRX({p}) {r}", "MRY({p}) {q}",
                "MPP({p}) X{q}*Y{r} !Z{q}", "MPP({p}) Z{q}*Z{q}", "MXX({p}) {q} {r}", "MYY({p}) !{q} {r}",
                "MZZ({p}) {q} {r}", "MPAD({p}) 0 1", "X_ERROR(0) {q}", "DEPOLARIZE1(0) {q}"]


def noisy_body(rng, n, length, *, mpad_noise, repeat):
    m = flows.Rich(rng, n, noise=True, noisy_measure=True, mpad=rng.random() < 0.3, heralded=True, sweep=False,
                   feedback=rng.random() < 0.3, pauli_obs=rng.random() < 0.3)
    lines = [l for l in m.text(length).split("\n") if not l.startswith("DETECTOR")]
    for _ in range(rng.randrange(1, 6)):
        q = rng.randrange(n)
        r = (q + rng.randrange(1, n)) % n if n > 1 else None
        template = rng.choice(ERRORS_NOISE)
        if "{r}" in template and r is None:
            continue
        line = template.format(p=rng.choice([0.001, 0.125, 0.25]), q=q, r=r)
        if "MPAD" in line and not mpad_noise:
            continue
        lines.insert(rng.randrange(len(lines) + 1), line)
    text = "\n".join(lines)
    if repeat and rng.random() < 0.3 and "}" not in text and "rec[" not in text and lines:
        a = rng.randrange(len(lines))
        b = rng.randrange(a, len(lines)) + 1
        block = lines[a:b]
        if rng.random() < 0.3:
            block = [f"REPEAT {rng.randrange(1, 3)} {{", *block, "}", "SHIFT_COORDS(0, 1)"]
        lines[a:b] = [f"REPEAT {rng.randrange(1, 4)} {{", *block, "}"]
        text = "\n".join(lines)
    return text


def deterministic(c):
    return answer_of(lambda: c.without_noise().detector_error_model() and True) != "error"


def noisy_circuit(rng, *, mpad_noise=False, repeat=True, gauge=False):
    """A noisy circuit with detectors. Unless `gauge`, its detectors and observables are deterministic."""
    for _ in range(100):
        n = rng.choice([1, 2, 3, 4, 5]) if rng.random() > 0.03 else rng.choice([63, 65, 130])
        head = []
        if not gauge or rng.random() < 0.5:
            head.append(f"R {' '.join(map(str, range(n)))}")
        for q in rng.sample(range(n), min(n, rng.randrange(3))):
            head.append(f"QUBIT_COORDS({rng.randrange(5)}{rng.choice(['', ', 0.5', ', 1234567.25'])}) {q}")
        if rng.random() < 0.3:
            head.append("SHIFT_COORDS(1, 2)")
        body = noisy_body(rng, n, 14, mpad_noise=mpad_noise, repeat=repeat)
        c = answer_of(lambda: stim.Circuit("\n".join(head + [body])))
        if c == "error":
            continue
        found = answer_of(lambda: c.without_noise().missing_detectors(unknown_input=False))
        if found == "error":
            continue
        lines = []
        for op in found:
            a = f"({rng.randrange(4)}, {rng.randrange(4)}, 0.5)"[:None] if rng.random() < 0.5 else ""
            tag = "[d]" if rng.random() < 0.1 else ""
            lines.append(f"DETECTOR{tag}{a} " + " ".join(f"rec[{t.value}]" for t in op.targets_copy()))
        if gauge:
            if c.num_measurements:
                lines.append(f"DETECTOR rec[-{rng.randrange(1, c.num_measurements + 1)}]")
        if lines and rng.random() < 0.3:
            lines.append("OBSERVABLE_INCLUDE(0) " + " ".join(x for x in lines[0].split() if x.startswith("rec")))
        if lines and rng.random() < 0.2:
            lines.append("SHIFT_COORDS(0, 0, 1)\nDETECTOR(1) " +
                         " ".join(x for x in lines[0].split() if x.startswith("rec")))
        out = answer_of(lambda: stim.Circuit(str(c) + "\n" + "\n".join(lines)))
        if out == "error" or deterministic(out) == gauge:
            continue
        if answer_of(lambda: out.detector_error_model(allow_gauge_detectors=True, approximate_disjoint_errors=True)
                     and True) == "error":
            continue
        return str(out)
    raise AssertionError("no circuit could be made")


def walk(c, frames=(), iteration=0):
    """Every instruction run, with its stack: ((offset in the block, iterations of the block completed), ...)."""
    for k, op in enumerate(c):
        here = frames + ((k, iteration),)
        if isinstance(op, stim.CircuitRepeatBlock):
            body = op.body_copy()
            for it in range(op.repeat_count):
                yield from walk(body, here, it)
        else:
            yield here, op


def instructions(c):
    for op in c:
        if isinstance(op, stim.CircuitRepeatBlock):
            yield from instructions(op.body_copy())
        else:
            yield op


def keep(circuit):
    """The name under which this circuit is left out of a comparison of explanations, or None."""
    c = stim.Circuit(circuit)
    named = collections.Counter()
    for op in instructions(c):
        if op.name == "MPAD" and any(p > 0 for p in op.gate_args_copy()):
            return "noisy-mpad"
        if op.name == "QUBIT_COORDS":
            named.update(t.value for t in op.targets_copy())
    if any(v > 1 for v in named.values()):
        return "qubit-coords-twice"
    if not deterministic(c):
        return "gauge-detectors"
    return None


def filter_of(rng, circuit):
    """Some errors of the model, some twice or split by `^`, and some that no circuit error has."""
    model = stim.Circuit(circuit).detector_error_model(allow_gauge_detectors=True, approximate_disjoint_errors=True)
    errors = [i for i in model.flattened() if i.type == "error"]
    lines = []
    for e in rng.sample(errors, min(len(errors), rng.randrange(0, 6))):
        targets = [str(t) for t in e.targets_copy()]
        if len(targets) > 1 and rng.random() < 0.2:
            targets.insert(1, "^")
        lines.append("error(0.1) " + " ".join(targets))
    if lines and rng.random() < 0.3:
        lines.append(lines[0])
    if rng.random() < 0.3:
        lines.append(f"error(0.1) D{rng.randrange(20)} L{rng.randrange(3)}")
    if rng.random() < 0.05:
        lines.append("error(0.1) D0 D0")
    if lines and rng.random() < 0.15:
        lines = ["repeat 2 {", *lines, "shift_detectors 1", "}"]
    return "\n".join(lines)


EXPLAINED = None


def explained_circuits(args):
    """The 120 circuits and at least 300 random ones, a filter for each, left-out ones apart."""
    global EXPLAINED
    if EXPLAINED is None:
        rng = random.Random(SEED + 4)
        real = [(meta["name"], text) for meta, text in stored_cases(args)]
        made = [(f"random-{k}", noisy_circuit(rng, mpad_noise=k % 15 == 0)) for k in range(320)]
        made += [(f"gauge-{k}", noisy_circuit(rng, gauge=True)) for k in range(10)]
        EXPLAINED = [(name, text, filter_of(rng, text), keep(text)) for name, text in real + made]
    return EXPLAINED


# Row 3: generated circuits.

def command_calls(rng):
    """Arguments of `gen`, in the forms Stim takes."""
    out = []
    for k in range(150):
        code, task, rounds, distance, noise = random_call(rng)
        rounds = min(rounds, 10**12)
        flag = rng.choice(["--code", "--gen"])
        args = ["gen"]
        values = [(flag, code), ("--task", task), ("--rounds", str(rounds)), ("--distance", str(distance))]
        names = ["--after_clifford_depolarization", "--before_round_data_depolarization",
                 "--before_measure_flip_probability", "--after_reset_flip_probability"]
        for name, p in zip(names, noise):
            if p or rng.random() < 0.2:
                values.append((name, rng.choice([repr(p), f"{p:.12f}"])))
        rng.shuffle(values)
        for name, value in values:
            args += [f"{name}={value}"] if rng.random() < 0.3 else [name, value]
        out.append(args)
    return out


def stim_commands(calls, work, inputs=None):
    """Runs `stim.main` for many calls in one process each writing to a file: [(exit code, text)]."""
    script = ("import json,sys,stim\n"
              "for i,a in enumerate(json.load(sys.stdin)):\n"
              "    code = stim.main(command_line_args=a + ['--out', f'{sys.argv[1]}/stim-{i}.out'])\n"
              "    print(code, flush=True)\n")
    for k in range(len(calls)):
        (work / f"stim-{k}.out").unlink(missing_ok=True)
    done = subprocess.run([sys.executable, "-I", "-c", script, str(work)], input=json.dumps(calls),
                          capture_output=True, text=True, check=True)
    codes = [int(x) for x in done.stdout.split()]
    assert len(codes) == len(calls)
    out = []
    for k, code in enumerate(codes):
        path = work / f"stim-{k}.out"
        out.append((code, path.read_text() if path.exists() else ""))
    return out


def generate_cases(args):
    rng = random.Random(SEED + 3)
    cases = []
    for meta, text in stored_cases(args):
        code, task = meta["generator"]["code_task"].split(":")
        noise = meta["generator"]["noise"]
        values = [noise.get(n, 0) for n in ("after_clifford_depolarization", "before_round_data_depolarization",
                                           "before_measure_flip_probability", "after_reset_flip_probability")]
        rounds, distance = meta["generator"]["rounds"], meta["generator"]["distance"]
        assert generated(code, task, rounds, distance, values) == text, meta["name"]
        cases.append(Case("generate", [code, task, rounds, distance, *values], text, name="stored"))
    seen = set()
    while len(cases) < CASE_COUNT + 560:
        code, task, rounds, distance, noise = random_call(rng)
        key = (code, task, rounds, distance, tuple(noise))
        if key in seen:
            continue
        seen.add(key)
        cases.append(Case("generate", [code, task, rounds, distance, *noise],
                          generated(code, task, rounds, distance, noise)))
    return cases


def command_cases(args):
    rng = random.Random(SEED + 13)
    calls = command_calls(rng)
    got = stim_commands(calls, args.work)
    assert all(code == 0 for code, _ in got)
    return [(call, None, text) for call, (_, text) in zip(calls, got)]


# Row 4: explanations.

def explain_cases(args):
    cases = []
    for name, c, dem, why in explained_circuits(args):
        if why:
            continue
        for single in (0, 1):
            cases.append(Case("explain", [single, "-", c], explain_text(c, bool(single), None), name=name))
            cases.append(Case("explain", [single, "+" + dem, c], explain_text(c, bool(single), dem), name=name))
    return cases


def explain_command_cases(args):
    out = []
    for k, (name, c, dem, why) in enumerate(explained_circuits(args)):
        if why:
            continue
        single = k % 2 == 1
        use = dem if k % 3 != 0 else None
        flags = ["explain_errors"] + (["--single"] if single else [])
        files = {}
        if use is not None:
            files["filter"] = use
        out.append((flags, (c, files), explain_text(c, single, use)))
    return out


# Row 5: Crumble links.

def marks_of(c, specs):
    return {k: explain(str(c), single, dem) for k, single, dem in specs}


def fragment(op):
    url = stim.Circuit(str(op)).to_crumble_url()
    assert url.startswith(PREFIX) and url.endswith("_")
    return url[len(PREFIX):-1]


def locations(mark):
    """The first location of every marked error, as Stim's export takes them, in the order of the marks."""
    return [(k, e.circuit_error_locations[0]) for k in sorted(mark) for e in mark[k] if e.circuit_error_locations]


def put_right(c, skip, mark):
    """What write_crumble_url should write: Stim's text for each instruction, with a mark's frames matched from the
    outermost in (Stim matches the innermost against the top level), and the unrolled iterations of a repeat block
    separated (Stim writes them joined)."""
    def write(block, marks):
        out = []
        started = False
        for k, op in enumerate(block):
            active = [(i, frames[1:], loc) for i, frames, loc in marks if frames and frames[0].instruction_offset == k]
            here = [(i, loc) for i, frames, loc in active if not frames]
            if here:
                out.append(";TICK")
                for i, loc in here:
                    for t in loc.flipped_pauli_product:
                        out.append(f";MARK{t.gate_target.pauli_type}({i}){t.gate_target.qubit_value}")
                    if loc.flipped_measurement is not None and loc.flipped_measurement.observable:
                        t = loc.flipped_measurement.observable[0].gate_target
                        letter = "Z" if t.pauli_type == "X" else "X"
                        out.append(f";MARK{letter}({i}){t.qubit_value}")
                out.append(";TICK")
            if not isinstance(op, stim.CircuitRepeatBlock) and op.name == "DETECTOR" and skip:
                continue
            if started or k > 0 or here:
                out.append(";")
            if isinstance(op, stim.CircuitRepeatBlock):
                inner = [(i, frames, loc) for i, frames, loc in active if frames]
                if not inner:
                    out.append(f"REPEAT_{op.repeat_count}_{{;{write(op.body_copy(), [])};}}")
                else:
                    parts = []
                    for it in range(op.repeat_count):
                        parts.append(write(op.body_copy(), [m for m in inner if m[1][0].iteration_index == it]))
                    out.append(";".join(parts))
                continue
            out.append(fragment(op))
        return "".join(out)

    marks = [(i, list(loc.stack_frames), loc) for i, loc in locations(mark)]
    return PREFIX + write(c, marks) + "_"


def has_repeat(c):
    return any(isinstance(op, stim.CircuitRepeatBlock) for op in c)


def crumble_want(c, skip, specs):
    """(the link wanted, whether Stim's own was put right)."""
    mark = marks_of(c, specs) if specs else {}
    theirs = c.to_crumble_url(skip_detectors=skip, mark=mark or None)
    if not has_repeat(c):
        return theirs, False
    if all(len(loc.stack_frames) == 1 for _, loc in locations(mark)):
        return theirs, False
    return put_right(c, skip, mark), True


def spec_text(specs):
    return MARK_SEP.join(f"{k}|{int(single)}|{'-' if dem is None else '+' + dem}" for k, single, dem in specs)


def crumble_case(rng, c, name, marked):
    circuit = stim.Circuit(c)
    out = []
    for skip in (0, 1):
        want, _ = crumble_want(circuit, bool(skip), [])
        out.append(Case("crumble", [skip, "", c], want, name=name))
    if marked:
        specs = []
        for k in rng.sample(range(-1, 4), rng.choice([1, 1, 2])):
            dem = None if rng.random() < 0.3 else filter_of(rng, c)
            specs.append((k, rng.random() < 0.5, dem))
        skip = rng.randrange(2)
        want, fixed = crumble_want(circuit, bool(skip), specs)
        out.append(Case("crumble", [skip, spec_text(specs), c], want,
                        name="crumble-mark-in-repeat" if fixed else name))
    return out


def crumble_cases(args):
    rng = random.Random(SEED + 5)
    cases = []
    for name, c, _, why in explained_circuits(args):
        cases += crumble_case(rng, c, name, not why)
    for k in range(200):
        c = str(stim.Circuit(flows.random_circuit(rng, noise=True, heralded=True, sweep=True, mpad=True)))
        cases += crumble_case(rng, c, f"plain-{k}", False)
    cases += crumble_case(rng, str(stim.Circuit(ALL_OPERATIONS)), "all-operations", False)
    return cases


ALL_OPERATIONS = """
QUBIT_COORDS(1, 2, 3) 0
I 0
C_XYZ 0
SQRT_Y_DAG 3
CXSWAP 0 1
SPP X0*Y1*Z2 X3
SPP_DAG X0*Y1*Z2 X2
E(0.01) X1 Y2 Z3
ELSE_CORRELATED_ERROR(0.02) X4 Y7 Z6
PAULI_CHANNEL_2(0.001,0.002,0.003,0.004,0.005,0.006,0.007,0.008,0.009,0.010,0.011,0.012,0.013,0.014,0.015) 4 5
HERALDED_ERASE(0.04) 3
MPP X0*Y1*Z2 Z0*Z1
MR(0.01) 0
MZZ !2 3
REPEAT 3 {
    H 0
    CX 0 1
    TICK
}
SHIFT_COORDS(1.5, 2, 3000000)
DETECTOR(1234567.5, 2, 3) rec[-1]
OBSERVABLE_INCLUDE(1) Z2 Z3
MPAD 0 1 0
CX rec[-1] 0
CY sweep[0] 1
CZ 2 rec[-1]
"""


# Row 6: refusals.

def refusal_cases(args):
    cases = []
    calls = []
    good = {"--code": "surface_code", "--task": "rotated_memory_x", "--distance": "3", "--rounds": "3"}

    def call(**change):
        values = dict(good)
        values.update({"--" + k: v for k, v in change.items()})
        out = ["gen"]
        for k, v in values.items():
            if v is not None:
                out += [k, v]
        return out

    for change in [dict(code="nope"), dict(code=None), dict(task=None), dict(task="memory"), dict(task="nope"),
                   dict(distance=None), dict(distance="1"), dict(distance="2048"), dict(distance="x"),
                   dict(distance="3.0"), dict(distance="-3"), dict(rounds=None), dict(rounds="0"), dict(rounds="-1"),
                   dict(rounds="x"), dict(rounds="99999999999999999999"), dict(before_measure_flip_probability="1.5"),
                   dict(before_round_data_depolarization="-0.1"), dict(after_reset_flip_probability="abc"),
                   dict(after_clifford_depolarization="nan"), dict(foo="1"),
                   dict(code="color_code", task="memory_xyz", distance="4"),
                   dict(code="color_code", task="memory_xyz", distance="3", rounds="1"),
                   dict(code="color_code", task="rotated_memory_x"), dict(code="repetition_code", task="memory_x"),
                   dict(code="repetition_code", task="memory", distance="1")]:
        calls.append((call(**change), None))
    calls.append((["gen", "extra"], None))

    for flags in [["--nope"], ["--single", "yes"], ["--dem_filter"], ["extra"]]:
        calls.append((["explain_errors", *flags], ("M 0", {})))
    bad = ["H", "NOPE 0", "M 0 {", "REPEAT 0 {\nM 0\n}", "REPEAT 2 {\nM 0", "DETECTOR rec[-1]", "M 0\nDETECTOR rec[-2]",
           "MPP X0*Z0", "X_ERROR(2) 0", "CX 0", "CX 0 0", "M(0.1, 0.2) 0", "OBSERVABLE_INCLUDE(0) rec[-1]",
           "R 0\nH 0\nM 0\nOBSERVABLE_INCLUDE(0) rec[-1]\nX_ERROR(0.1) 0", "CX rec[-1] 0"]
    for text in bad:
        calls.append((["explain_errors"], (text, {})))
    for dem in ["error(0.1) D0 X", "nope", "error(2) D0", "repeat 2 {"]:
        calls.append((["explain_errors"], ("X_ERROR(0.1) 0\nM 0\nDETECTOR rec[-1]", {"filter": dem})))

    # Stim is asked with the same arguments and input. An input it accepts is no refusal case.
    theirs = []
    for flags, extra in calls:
        theirs.append(stim_refuses(args, flags, extra))
    # `gen` has written its header by the time it refuses a task, and ours must write the same.
    kept = [(flags, extra, wrote if flags[0] == "gen" else "")
            for (flags, extra), (refused, wrote) in zip(calls, theirs) if refused]
    dropped = [(flags, extra) for (flags, extra), (refused, _) in zip(calls, theirs) if not refused]
    if dropped:
        print(f"  accepted by Stim, so no refusal: {dropped}")

    for text in bad:
        for op, extra in [("explain", [0, "-", text]), ("crumble", [0, "", text])]:
            want = explain_text(text, False, None) if op == "explain" else answer_of(
                lambda: stim.Circuit(text).to_crumble_url())
            if want == "error":
                cases.append(Case(op, extra, "error"))
    for change in [("surface_code", "memory", 3, 3), ("repetition_code", "memory", 0, 3),
                   ("repetition_code", "memory", 3, 1), ("color_code", "memory_xyz", 3, 4),
                   ("color_code", "memory_xyz", 1, 3), ("nope", "memory", 3, 3)]:
        assert generated(*change, [0, 0, 0, 0]) == "error"
        cases.append(Case("generate", [*change, 0, 0, 0, 0], "error"))
    assert generated("repetition_code", "memory", 3, 3, [2, 0, 0, 0]) == "error"
    cases.append(Case("generate", ["repetition_code", "memory", 3, 3, 2, 0, 0, 0], "error"))
    return cases, kept


def stim_refuses(args, flags, extra):
    argv = list(flags)
    stdin = ""
    if extra is not None:
        stdin, files = extra
        for key, text in files.items():
            path = args.work / f"refuse.{key}"
            path.write_text(text)
            argv += ["--dem_filter", str(path)]
    script = "import sys,json,stim\nsys.exit(stim.main(command_line_args=json.loads(sys.argv[1])))\n"
    done = subprocess.run([sys.executable, "-I", "-c", script, json.dumps(argv)], input=stdin, capture_output=True,
                          text=True)
    return done.returncode != 0, done.stdout


# Row 7: meaning.

GATE_NAMES = sorted(list(stim.gate_data()) + ["DT", "Q", "OI"], key=len, reverse=True)


def parse_token(token):
    for name in GATE_NAMES:
        rest = token[len(name):]
        if token.startswith(name) and (not rest or rest[0] in "_("):
            break
    else:
        raise ValueError(f"no gate in {token!r}")
    args = ""
    if rest.startswith("("):
        args = rest[:rest.index(")") + 1]
        rest = rest[len(args):]
    rest = rest.lstrip("_")
    name = {"DT": "DETECTOR", "Q": "QUBIT_COORDS", "OI": "OBSERVABLE_INCLUDE"}.get(name, name)
    return f"{name}{args} " + " ".join(rest.split("_"))


def read_link(url):
    """The circuit text of a link, and its mark groups: [(number of instructions before, [marks])]. Repeat blocks
    are unrolled when `flat` is wanted by the caller, so their braces are kept here."""
    assert url.startswith(PREFIX) and url.endswith("_")
    tokens = url[len(PREFIX):-1].split(";")
    lines, groups = [], []
    k = 0
    while k < len(tokens):
        t = tokens[k]
        if t == "TICK" and k + 1 < len(tokens) and tokens[k + 1].startswith("MARK"):
            marks = []
            k += 1
            while tokens[k].startswith("MARK"):
                m = re.fullmatch(r"MARK([XYZ])\((-?\d+)\)(\d+)", tokens[k])
                marks.append((int(m[2]), m[1], int(m[3])))
                k += 1
            assert tokens[k] == "TICK", "a mark group does not end"
            k += 1
            groups.append((len(lines), marks))
            continue
        k += 1
        if not t:
            continue
        if t.startswith("REPEAT_"):
            lines.append(f"REPEAT {int(t.split('_')[1])} {{")
        elif t == "}":
            lines.append("}")
        else:
            lines.append(parse_token(t))
    return "\n".join(lines), groups


def plain(c, skip):
    """The circuit as a link holds it: no tags, numbers as printed."""
    lines = []
    for op in c:
        if isinstance(op, stim.CircuitRepeatBlock):
            lines.append(f"REPEAT {op.repeat_count} {{\n{plain(op.body_copy(), skip)}\n}}")
        elif not (skip and op.name == "DETECTOR"):
            lines.append(re.sub(r"^(\w+)\[[^\]]*\]", r"\1", str(op)))
    return "\n".join(lines)


def flat(c):
    return [str(op) for _, op in walk(c)]


def link_is_circuit(url, circuit, skip):
    text, groups = read_link(url)
    return not groups and str(stim.Circuit(text)) == str(stim.Circuit(plain(circuit, skip)))


def normal(line):
    """One instruction as Stim writes it, without its tag."""
    return re.sub(r"^(\w+)\[[^\]]*\]", r"\1", str(stim.Circuit(line)))


def unrolled(lines, start=0):
    """The instructions that the lines of a link run, one a line, and where each line's first run lies."""
    out, at, k = [], {}, start
    while k < len(lines) and lines[k] != "}":
        at[k] = len(out)
        if lines[k].startswith("REPEAT "):
            body, inner_at, end = unrolled(lines, k + 1)
            out += body * int(lines[k].split()[1])
            k = end + 1
        else:
            out.append(normal(lines[k]))
            k += 1
    return out, at, k


def marks_in_place(url, circuit, skip, specs):
    """The link read back runs the circuit's instructions, and each mark stands before the instruction named by the
    error that it marks."""
    text, groups = read_link(url)
    lines = text.split("\n")
    ran, at, _ = unrolled(lines)
    kept = [(frames, op) for frames, op in walk(circuit) if not (skip and op.name == "DETECTOR")]
    if ran != [normal(str(op)) for _, op in kept]:
        return False
    positions = {frames: n for n, (frames, _) in enumerate(kept)}
    wanted = collections.defaultdict(collections.Counter)
    for k, loc in locations(marks_of(circuit, specs)):
        frames = tuple((f.instruction_offset, 0 if i == 0 else f.iteration_index)
                       for i, f in enumerate(loc.stack_frames))
        marks = [(k, t.gate_target.pauli_type, t.gate_target.qubit_value) for t in loc.flipped_pauli_product]
        if loc.flipped_measurement is not None and loc.flipped_measurement.observable:
            t = loc.flipped_measurement.observable[0].gate_target
            marks.append((k, "Z" if t.pauli_type == "X" else "X", t.qubit_value))
        if marks:
            wanted[positions[frames]].update(marks)
    got = collections.defaultdict(collections.Counter)
    for before, marks in groups:
        # A mark inside a block that stayed a `REPEAT` would not name one run.
        head = lines[:before]
        if sum(line.endswith("{") - (line == "}") for line in head):
            return False
        got[at.get(before, len(ran))].update(marks)
    return got == wanted


def parse_explanations(text):
    """[(the terms as written, [location])] from the text of explained errors."""
    out = []
    for block in re.findall(r"ExplainedError \{\n(.*?)\n\}\n", text, re.DOTALL):
        lines = block.split("\n")
        assert lines[0].startswith("    dem_error_terms: ")
        terms = lines[0][len("    dem_error_terms: "):]
        locs = []
        for body in re.findall(r"    CircuitErrorLocation \{\n(.*?)\n    \}", block, re.DOTALL):
            loc = {"paulis": [], "record": None, "observable": [], "frames": []}
            iteration = 0
            for line in body.split("\n"):
                s = line.strip()
                if s.startswith("flipped_pauli_product: "):
                    loc["paulis"] = s.split(": ", 1)[1].split("*")
                elif s.startswith("flipped_measurement.measurement_record_index: "):
                    loc["record"] = int(s.split(": ")[1])
                elif s.startswith("flipped_measurement.measured_observable: "):
                    loc["observable"] = s.split(": ", 1)[1].split("*")
                elif s.startswith("(after "):
                    loc["ticks"] = int(s.split()[1])
                elif s.startswith("after "):
                    iteration = int(s.split()[1])
                elif s.startswith("at instruction #"):
                    loc["frames"].append((int(s.split("#")[1].split()[0]) - 1, iteration))
                elif s.startswith("at target #") or s.startswith("at targets #"):
                    numbers = [int(x) for x in re.findall(r"#(\d+)", s)]
                    loc["range"] = (numbers[0] - 1, numbers[-1])
                elif s.startswith("resolving to "):
                    loc["resolving"] = s[len("resolving to "):]
            locs.append(loc)
        out.append((terms, locs))
    return out


def plain_terms(terms):
    return frozenset(re.sub(r"\[coords [^\]]*\]", "", terms).split())


def pauli_of(text):
    """`!X12[coords 1,2]` to `X12`."""
    return re.sub(r"\[coords [^\]]*\]", "", text).lstrip("!")


def group_text(op, start, end):
    """Targets start..end of an instruction, as circuit text."""
    targets = op.targets_copy()[start:end]
    out = ""
    joined = False
    for t in targets:
        if t.is_combiner:
            out = out.rstrip() + "*"
            joined = True
            continue
        prefix = "!" if t.is_inverted_result_target else ""
        if t.is_x_target:
            prefix += "X"
        elif t.is_y_target:
            prefix += "Y"
        elif t.is_z_target:
            prefix += "Z"
        out += f"{prefix}{t.value} "
    return out.strip().replace("* ", "*")


def record_count(op):
    return stim.Circuit(str(op)).num_measurements


def faulty(circuit, loc):
    """The circuit without noise but for the one fault of the location, certain to happen. Raises if the place
    named is not there or the record named is not that of the place."""
    lines = []
    records = 0
    found = False
    frames = tuple(loc["frames"])
    for here, op in walk(circuit):
        here_key = tuple((k, 0 if i == 0 else it) for i, (k, it) in enumerate(here))
        data = stim.gate_data(op.name)
        start, end = loc["range"]
        if here_key == frames:
            found = True
            targets = op.targets_copy()
            paulis = " ".join(pauli_of(p) for p in loc["paulis"])
            if op.name.startswith("HERALDED"):
                assert end == start + 1
                assert loc["record"] == records + start
                letter = loc["paulis"][0][0] if loc["paulis"] else "I"
                args = ", ".join("1" if letter == x else "0" for x in "IXYZ")
                for k, t in enumerate(targets):
                    lines.append(f"HERALDED_PAULI_CHANNEL_1({args}) {t.value}" if k == start else "MPAD 0")
            elif loc["record"] is not None:
                width = 2 if data.is_two_qubit_gate else 1
                groups = []
                k = 0
                while k < len(targets):
                    e = k + width
                    while e < len(targets) and targets[e].is_combiner:
                        e += 2
                    groups.append((k, e))
                    k = e
                assert (start, end) in groups, "not a target group"
                assert loc["record"] == records + groups.index((start, end))
                for g in groups:
                    lines.append(f"{op.name}{'(1)' if g == (start, end) else ''} {group_text(op, *g)}")
                named = sorted(pauli_of(p) for p in loc["observable"])
                if named:
                    letter = {"MX": "X", "MRX": "X", "MXX": "X", "MY": "Y", "MRY": "Y", "MYY": "Y", "M": "Z",
                              "MR": "Z", "MZZ": "Z"}.get(op.name, "")
                    wanted = sorted(f"{letter}{t.value}" if letter else group_text(op, k, k + 1).lstrip("!")
                                    for k, t in enumerate(targets[start:end], start) if not t.is_combiner)
                    assert named == wanted, (named, wanted)
                else:
                    assert op.name == "MPAD"
            else:
                assert data.is_noisy_gate and not data.produces_measurements
                lines.append(f"E(1) {paulis}")
        elif op.name.startswith("HERALDED"):
            lines.append("MPAD " + " ".join("0" for _ in op.targets_copy()))
        elif data.produces_measurements:
            lines.append(re.sub(r"^(\w+(\[[^\]]*\])?)\([^)]*\)", r"\1", str(op)))
        elif not data.is_noisy_gate:
            lines.append(str(op))
        records += record_count(op)
    assert found, "no such place"
    return stim.Circuit("\n".join(lines))


def symptoms(circuit):
    model = circuit.detector_error_model(approximate_disjoint_errors=True).flattened()
    out = set()
    for inst in model:
        if inst.type == "error" and inst.args_copy()[0] > 0:
            assert abs(inst.args_copy()[0] - 1) < 1e-9, "not certain"
            out ^= {str(t) for t in inst.targets_copy() if not t.is_separator()}
    return frozenset(out)


def final_coords(circuit):
    """Per qubit the last coordinates given, shifted as they stood then."""
    out, shift = {}, []
    for _, op in walk(circuit):
        if op.name in ("SHIFT_COORDS", "QUBIT_COORDS"):
            a = op.gate_args_copy()
            shift += [0.0] * (len(a) - len(shift))
        if op.name == "SHIFT_COORDS":
            for k, x in enumerate(a):
                shift[k] += x
        elif op.name == "QUBIT_COORDS":
            for t in op.targets_copy():
                out[t.value] = [x + shift[k] for k, x in enumerate(a)]
    return out


def number(x):
    return f"{x:.6g}"


def explanations_right(circuit, text, single):
    """Every fault flips what its explanation says, coordinates are the circuit's, and every error of the model has
    an explanation."""
    detector_coords = circuit.get_detector_coordinates()
    qubit_coords = final_coords(circuit)
    explained = set()
    for terms, locs in parse_explanations(text):
        key = plain_terms(terms)
        for term in terms.split(" ") if terms else []:
            m = re.fullmatch(r"D(\d+)(?:\[coords ([^\]]*)\])?", term)
            if m:
                want = ",".join(number(x) for x in detector_coords[int(m[1])])
                if (m[2] or "") != want:
                    print(f"  detector coordinates of D{m[1]}: {m[2]} where {want}")
                    return False
        for loc in locs:
            explained.add(key)
            for p in loc["paulis"] + loc["observable"]:
                m = re.fullmatch(r"!?[XYZ]?(\d+)(?:\[coords ([^\]]*)\])?", p)
                want = ",".join(number(x) for x in qubit_coords.get(int(m[1]), []))
                if (m[2] or "") != want:
                    print(f"  qubit coordinates in {p}: where {want}")
                    return False
            flips = symptoms(faulty(circuit, loc))
            if flips != key:
                print(f"  a fault flips {sorted(flips)}, explained as {sorted(key)}: {loc}")
                return False
        if single and len(locs) > 1:
            return False
    model = circuit.detector_error_model(approximate_disjoint_errors=True).flattened()
    wanted = set()
    for inst in model:
        if inst.type == "error" and inst.args_copy()[0] > 0:
            targets = frozenset()
            for t in inst.targets_copy():
                targets ^= {str(t)}
            if targets:
                wanted.add(targets)
    if not wanted <= explained:
        print(f"  errors of the model with no explanation: {[sorted(x) for x in wanted - explained][:3]}")
        return False
    return True


def meaning_cases(args):
    rng = random.Random(SEED + 7)
    cases = []

    def explain_case(c, single, name):
        circuit = stim.Circuit(c)

        def verify(answer, circuit=circuit, single=single):
            return answer != "error" and explanations_right(circuit, answer.replace(NL, "\n"), single)
        # The stand-in is Stim's own answer, which the verifier must accept where Stim is right.
        cases.append(Case("explain", [int(single), "-", c], explain_text(c, single, None), verify, name))

    for k in range(350):
        c = noisy_circuit(rng)
        explain_case(c, rng.random() < 0.3, keep(c) or "explain")

    # Where Stim is wrong.
    made = 0
    while made < 60:
        c = noisy_circuit(rng, mpad_noise=True)
        if keep(c) == "noisy-mpad":
            made += 1
            explain_case(c, rng.random() < 0.3, "noisy-mpad")
    explain_case("X_ERROR(0.1) 1\nMPAD(0.2) 0\nDETECTOR rec[-1]\nM 1\nDETECTOR rec[-1]", False, "noisy-mpad")
    for k in range(40):
        head = "R 0 1 2 3 4\n"
        n = rng.choice([2, 3])
        given = "".join(f"QUBIT_COORDS({rng.randrange(9)}{rng.choice(['', ', 3'])}) {rng.randrange(n)}\n"
                        for _ in range(n + 2))
        c = noisy_circuit(rng)
        c = str(stim.Circuit(head + given + "REPEAT 2 {\nSHIFT_COORDS(1)\nQUBIT_COORDS(7) 0\n}\n") + stim.Circuit(c))
        if keep(c) == "qubit-coords-twice":
            explain_case(c, False, "qubit-coords-twice")

    # Gauge detectors: every explanation is an error of the model, and every error of the model that a noise
    # instruction makes is explained. The 50/50 errors are not circuit faults.
    for k in range(60):
        c = noisy_circuit(rng, gauge=True)
        circuit = stim.Circuit(c)

        def verify(answer, circuit=circuit):
            if answer == "error":
                return False
            model = circuit.detector_error_model(allow_gauge_detectors=True,
                                                 approximate_disjoint_errors=True).flattened()
            noise_keys, all_keys = set(), set()
            for inst in model:
                if inst.type == "error" and inst.args_copy()[0] > 0:
                    key = frozenset(str(t) for t in inst.targets_copy())
                    all_keys.add(key)
                    if inst.args_copy()[0] != 0.5:
                        noise_keys.add(key)
            ours = {plain_terms(t) for t, locs in parse_explanations(answer.replace(NL, "\n")) if locs}
            # Two certain errors with the same symptoms cancel to probability 0, and the model leaves
            # them out, though each is an error that explains them. So also take the symptoms of the
            # model with every certain error made uncertain.
            import re
            uncertain = re.sub(r"(?m)^(\s*(?:M[A-Z]*|E|ELSE_CORRELATED_ERROR|[XYZ]_ERROR)(?:\[[^\]]*\])?)\(1\)",
                               r"\1(0.25)", str(circuit))
            other = stim.Circuit(uncertain).detector_error_model(allow_gauge_detectors=True,
                                                                  approximate_disjoint_errors=True).flattened()
            for inst in other:
                if inst.type == "error" and inst.args_copy()[0] > 0:
                    all_keys.add(frozenset(str(t) for t in inst.targets_copy()))
            return noise_keys <= ours <= all_keys
        # No stand-in: Stim is wrong on these.
        cases.append(Case("explain", [0, "-", c], None, verify, "gauge-detectors"))

    # A link read back is the circuit.
    for k in range(300):
        c = str(stim.Circuit(flows.random_circuit(rng, noise=True, heralded=True, sweep=True, mpad=True)))
        circuit = stim.Circuit(c)
        skip = rng.random() < 0.3
        want = circuit.to_crumble_url(skip_detectors=skip)

        def verify(answer, circuit=circuit, skip=skip):
            return answer != "error" and link_is_circuit(answer, circuit, skip)
        cases.append(Case("crumble", [int(skip), "", c], want, verify, "link"))

    # The marks of a link stand where the errors are.
    made = 0
    while made < 250:
        c = noisy_circuit(rng)
        circuit = stim.Circuit(c)
        if keep(c) or (made % 2 == 0 and not has_repeat(circuit)):
            continue
        specs = [(k, rng.random() < 0.5, None if rng.random() < 0.3 else filter_of(rng, c))
                 for k in rng.sample(range(4), rng.choice([1, 2]))]
        mark = marks_of(circuit, specs)
        locs = locations(mark)
        if not locs or any(not loc.flipped_pauli_product and not (
                loc.flipped_measurement is not None and loc.flipped_measurement.observable) for _, loc in locs):
            continue
        made += 1
        skip = rng.random() < 0.3
        want, fixed = crumble_want(circuit, skip, specs)

        def verify(answer, circuit=circuit, skip=skip, specs=specs):
            return answer != "error" and marks_in_place(answer, circuit, skip, specs)
        cases.append(Case("crumble", [int(skip), spec_text(specs), c], want, verify,
                          "crumble-mark-in-repeat" if fixed else "marks"))
    return cases


# Running our program, and comparing.

SETS = {"generate": generate_cases, "explain": explain_cases, "crumble": crumble_cases,
        "refusals": refusal_cases, "meaning": meaning_cases}
COMMANDS = {"generate": command_cases, "explain": explain_command_cases}


def run_ours(program, cases):
    """One answer a case; `crash` for a case that ended the program."""
    answers = []
    while len(answers) < len(cases):
        rest = cases[len(answers):]
        done = subprocess.run(["prlimit", "--as=8000000000", "timeout", "600", str(program), "gencases"],
                              input="".join(c.line() + "\n" for c in rest), capture_output=True, text=True)
        got = done.stdout.split("\n")[:-1]
        answers += got[:len(rest)]
        if len(got) < len(rest):
            answers.append("crash")
            print(f"  the program ended (exit {done.returncode}): {done.stderr.strip()[-200:]}")
            if answers.count("crash") > 5:
                answers += ["not run"] * (len(cases) - len(answers))
    return answers


def run_command(program, args, flags, extra):
    argv = ["prlimit", "--as=8000000000", "timeout", "600", str(program), *flags]
    stdin = ""
    if extra is not None:
        stdin, files = extra
        for key, text in files.items():
            path = args.work / f"ours.{key}"
            path.write_text(text)
            argv += ["--dem_filter", str(path)]
    done = subprocess.run(argv, input=stdin, capture_output=True, text=True)
    return done.returncode, done.stdout, done.stderr


def right(case, answer):
    if callable(case.how):
        try:
            return case.how(answer)
        except (ValueError, IndexError, AssertionError, SyntaxError, KeyError, TypeError) as e:
            print(f"  the answer could not be read: {type(e).__name__} {e}")
            return False
    return answer == case.want.replace("\n", NL)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("set", choices=[*SETS, "widths"])
    parser.add_argument("--cases", type=pathlib.Path, required=True)
    parser.add_argument("--work", type=pathlib.Path, required=True)
    for width in WIDTHS:
        parser.add_argument(f"--program{width}", required=True)
    args = parser.parse_args()
    assert stim.__version__ == "1.16.0", stim.__version__
    programs = {width: getattr(args, f"program{width}") for width in WIDTHS}
    args.work.mkdir(parents=True, exist_ok=True)

    if args.set == "widths":
        for name in SETS:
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

    cases = SETS[args.set](args)
    commands = COMMANDS[args.set](args) if args.set in COMMANDS else []
    left_out = collections.Counter()
    if args.set == "refusals":
        cases, commands = cases
    if args.set in ("explain", "crumble"):
        for _, c, _, why in explained_circuits(args):
            if why:
                left_out[why] += 1

    wrong = []
    for width, program in programs.items():
        (args.work / f"{args.set}.{width}.out").unlink(missing_ok=True)
        outputs = []
        if program == "STIM":
            answers = [(c.want or "").replace("\n", NL) for c in cases]
            ran = [(1 if args.set == "refusals" else 0, want, "refused") for _, _, want in commands]
        else:
            if not pathlib.Path(program).exists():
                sys.exit(f"{program} is not built")
            answers = run_ours(program, cases)
            # The commands are run at 256 bits, and at the other widths for one call in ten.
            chosen = commands if width == 256 else commands[::10]
            ran = [run_command(program, args, flags, extra) for flags, extra, _ in chosen]
            if width != 256:
                whole = [run_command(programs[256], args, flags, extra) for flags, extra, _ in chosen]
                if ran != whole:
                    sys.exit(f"width {width}: a command does not give what it gives at 256 bits")
        outputs = [a for a in answers]
        (args.work / f"{args.set}.{width}.out").write_text("".join(a + "\n" for a in outputs))
        if width == 256:
            wrong = [(c.name, c.op, c.args, c.want, a) for c, a in zip(cases, answers)
                     if not (c.want is None and program == "STIM") and not right(c, a)]
            for (flags, extra, want), (code, out, err) in zip(commands, ran):
                if args.set == "refusals":
                    ok = code == 1 and out == want and err
                else:
                    ok = out == (want if want != "error" else "") and code == (1 if want == "error" else 0)
                if not ok:
                    wrong.append(("command", " ".join(flags), [str(extra)], want, f"exit {code} {out!r} {err[-200:]}"))
        elif "crash" in answers or "not run" in answers:
            sys.exit(f"width {width}: a case ended the program")

    ops = collections.Counter(c.op for c in cases)
    refused = sum(1 for c in cases if c.want == "error")
    print(f"{len(cases)} cases ({refused} refused): {dict(ops)}; {len(commands)} command calls")
    named = collections.Counter(c.name for c in cases if c.name in
                                {*LEFT_OUT, "crumble-mark-in-repeat", "link", "marks", "explain"})
    if named:
        print(f"by name: {dict(named)}")
    if left_out:
        print(f"circuits left out of this row, by name, and checked in `meaning`: {dict(left_out)}")
    if wrong:
        by = collections.Counter(w[0].split('-')[0] for w in wrong)
        for name, op, a, want, got in wrong[:3]:
            print(f"  WRONG {name} {op} {str(a)[:400]!r}\n    want {str(want)[:400]!r}\n    got  {got[:400]!r}")
        sys.exit(f"{len(wrong)} wrong: {dict(by)}")


main()
