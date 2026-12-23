# Part of RattleStim. Apache License 2.0; see LICENSE and NOTICE.
"""Rows 3 to 8 of check_flows.sh. The expected answers are Stim 1.16.0's.

    text      every function Stim's Python reaches, as Stim writes its answer
    refusals  inputs that Stim refuses must be answered `error`, without a crash
    hasflow   whether a circuit has a flow, with signs and without, on true flows and on flows made false
    meaning   our own flows, inverses and time reversals, and the places where the port departs from Stim
    leftovers MPAD and the number of qubits, and the 88 inverted measurements
    widths    the answers of the five rows above are the same bytes at 64, 128 and 256 bits

A program given as the word STIM is Stim itself, which is how each row's generator is tried before there is
anything to compare it with. For a row that compares by meaning, Stim's stand-in writes an equal circuit another
way, since a circuit compared with itself shows nothing.

Our side is `rattlestim circuits`: one case a line on standard input, `op\\targ\\t...`, with a newline written as
`;`, and one line of answer for each. A refusal is the word `error`.

Where the text comparison leaves a case out, it does so by one of the names in LEFT_OUT, each a fault of Stim
1.16.0. Every such case is checked in `meaning`.

The circuit generator is check/circuits_rows.py's, loaded without running it, with observables on Pauli targets
added.
"""
import argparse
import cmath
import collections
import itertools
import math
import pathlib
import random
import re
import subprocess
import sys
import types

import stim

WIDTHS = (64, 128, 256)
SEED = 20261224
RANDOM = 500
CASE_COUNT = 120

LEFT_OUT = {
    "mr-repeated-qubit": "the flow generator solver takes the targets of an MR, MRX or MRY that names a qubit twice "
                         "as if they acted at once (flow_generators, solve_flow_measurements, missing_detectors)",
    "reset-repeated-qubit": "time_reversed_for_flows counts every target once for each disjoint segment of a reset "
                            "or measure-reset naming a qubit twice, and writes rec targets past the start",
    "quirk-repeated-qubit-product": "to_quirk_url draws the last factor of each qubit of a product that names one "
                                    "twice, not the product",
}


def load_circuits_rows():
    """check/circuits_rows.py, which calls main() as its last line, without that call."""
    path = pathlib.Path(__file__).with_name("circuits_rows.py")
    text = path.read_text()
    assert text.endswith("\nmain()\n")
    module = types.ModuleType("circuits_rows")
    module.__file__ = str(path)
    exec(compile(text[:-len("main()\n")], str(path), "exec"), module.__dict__)
    return module


base = load_circuits_rows()
Case, size, qubits = base.Case, base.size, base.qubits


def answer_of(f, show=str):
    try:
        return show(f())
    except (ValueError, IndexError, TypeError, KeyError, RuntimeError, OverflowError):
        return "error"


class Rich(base.Mixed):
    """Mixed, with observables on Pauli targets, several observables, and ticks."""

    def __init__(self, rng, n, *, feedback=True, pauli_obs=True, ticks=0.08, **kwargs):
        super().__init__(rng, n, **kwargs)
        self.feedback, self.pauli_obs, self.ticks = feedback, pauli_obs, ticks

    def line(self):
        rng = self.rng
        r = rng.random()
        if r < self.ticks:
            return "TICK"
        if r < self.ticks + 0.03 and self.pauli_obs:
            q = rng.randrange(self.n)
            extra = f" {self.rec()}" if self.results and rng.random() < 0.3 else ""
            return f"OBSERVABLE_INCLUDE({rng.randrange(3)}) {rng.choice('XYZ')}{q}{extra}"
        line = super().line()
        if not self.feedback and ("rec[" in line or "sweep[" in line) and line.split()[0][:2] in ("CX", "CY", "CZ",
                                                                                                "XC", "YC"):
            return "TICK"
        return line


def random_circuit(rng, **kwargs):
    n = size(rng)
    length = kwargs.pop("length", 16)
    return Rich(rng, n, **kwargs).text(length)


def checked_circuit(rng, *, reset=True, noise=True, coords=True, repeated=True, **kwargs):
    """A circuit whose detectors are deterministic: Stim's missing_detectors proposes them."""
    n = rng.choice([1, 2, 3, 4, 5]) if rng.random() > 0.03 else rng.choice([64, 65])
    m = Rich(rng, n, noise=noise, mpad=False, heralded=False, sweep=False, **kwargs)
    body = m.text(14)
    body = "\n".join(line for line in body.split("\n") if not line.startswith("DETECTOR"))
    head = [f"R {' '.join(map(str, range(n)))}"] if reset else []
    if rng.random() < 0.3:
        head.insert(0, f"QUBIT_COORDS({rng.randrange(5)}, 0.5) {rng.randrange(n)}")
        head.append("SHIFT_COORDS(1, 2)")
    c = stim.Circuit("\n".join(head + [body]))
    try:
        found = c.missing_detectors(unknown_input=not reset)
    except ValueError:
        return str(c)
    lines = []
    for op in found:
        args = f"({rng.randrange(4)}, {rng.randrange(4)})" if coords and rng.random() < 0.6 else ""
        tag = "[d]" if rng.random() < 0.1 else ""
        lines.append(f"DETECTOR{tag}{args} " + " ".join(f"rec[{t.value}]" for t in op.targets_copy()))
    if c.num_measurements and rng.random() < 0.3 and lines:
        lines.append(lines[0].replace("DETECTOR", "OBSERVABLE_INCLUDE(0)").split(")")[0] + ") " +
                     " ".join(x for x in lines[0].split() if x.startswith("rec")))
    return str(stim.Circuit(str(c) + "\n" + "\n".join(lines)))


def real_circuits(args):
    return [(name, str(c)) for name, c in base.cases_120(args.cases)]


# Which of Stim's answers are wrong.

def repeats_a_qubit(c, gates):
    for op in stim.Circuit(c):
        if isinstance(op, stim.CircuitRepeatBlock):
            if repeats_a_qubit(str(op.body_copy()), gates):
                return True
        elif op.name in gates:
            qs = [t.value for t in op.targets_copy()]
            if len(set(qs)) != len(qs):
                return True
    return False


def mr_repeated(c):
    return repeats_a_qubit(c, ("MR", "MRX", "MRY"))


def reset_repeated(c):
    return repeats_a_qubit(c, ("MR", "MRX", "MRY", "R", "RX", "RY"))


# Stim's answers.

def flows_text(flows):
    return "\n".join(str(f) for f in flows)


def flows_of(text):
    return [stim.Flow(line) for line in text.split("\n")] if text else []


def t_flowgen(c):
    return answer_of(lambda: stim.Circuit(c).flow_generators(), flows_text)


def t_solve(c, flows):
    return answer_of(lambda: stim.Circuit(c).solve_flow_measurements(flows_of(flows)))


def t_cinv(c):
    return answer_of(lambda: stim.Circuit(c).inverse())


def trev_show(pair):
    return str(pair[0]) + "\n#FLOWS#\n" + flows_text(pair[1])


def t_trev(c, flows, keep):
    return answer_of(lambda: stim.Circuit(c).time_reversed_for_flows(
        flows_of(flows), dont_turn_measurements_into_resets=bool(keep)), trev_show)


def t_missing(c, unknown):
    return answer_of(lambda: stim.Circuit(c).missing_detectors(unknown_input=bool(unknown)))


def regions_show(regions):
    return "\n".join(sorted(f"{target}@{tick}:{pauli}" for target, by_tick in regions.items()
                            for tick, pauli in by_tick.items()))


def t_regions(c, ignore, targets, ticks):
    def run():
        return stim.Circuit(c).detecting_regions(
            targets=None if targets == "all" else targets.split(",") if targets else [],
            ticks=None if ticks == "all" else [int(t) for t in ticks.split(",")] if ticks else [],
            ignore_anticommutation_errors=bool(ignore))
    return answer_of(run, regions_show)


# Stim's QASM is a wrong program in two places, and our port writes these right. Its text is put right here before
# it is compared. A custom gate's angles: Stim divides them by pi where it means pi/2, so eight of its fifteen
# definitions are another gate; the right ones are found here from Stim's matrix of the gate. Feedback: Stim reads
# a register `ms` it never declares, and applies `X`, `Y`, `Z`, which OpenQASM does not define.
QASM_CUSTOM = dict(cxyz="C_XYZ", czyx="C_ZYX", cnxyz="C_NXYZ", cxnyz="C_XNYZ", cxynz="C_XYNZ", cnzyx="C_NZYX",
                   cznyx="C_ZNYX", czynx="C_ZYNX", hxy="H_XY", hyz="H_YZ", hnxy="H_NXY", hnxz="H_NXZ",
                   hnyz="H_NYZ", sy="SQRT_Y", sydg="SQRT_Y_DAG")


def qasm_angles(gate):
    """The angles of OpenQASM's U, in quarter turns, whose matrix is the gate's up to a phase."""
    want = [complex(x) for row in stim.gate_data(gate).unitary_matrix for x in row]
    values = {"0": 0.0, "pi/2": math.pi / 2, "pi": math.pi, "-pi/2": -math.pi / 2}
    found = []
    for theta, phi, lam in itertools.product(values, repeat=3):
        t, p, q = values[theta] / 2, values[phi], values[lam]
        got = [math.cos(t), -cmath.exp(1j * q) * math.sin(t), cmath.exp(1j * p) * math.sin(t),
               cmath.exp(1j * (p + q)) * math.cos(t)]
        k = max(range(4), key=lambda i: abs(want[i]))
        if abs(got[k]) > 1e-3 and all(abs(a * got[k] / want[k] - b) < 1e-4 for a, b in zip(want, got)):
            found.append(f"{theta}, {phi}, {lam}")
    # Theta is taken positive; where it is pi only lambda - phi matters, and phi is taken 0.
    return sorted(found, key=lambda a: (a.startswith("-"), a.split(", ")[1] != "0"))[0]


QASM_ANGLES = {}


def qasm_put_right(text):
    def angles(m):
        name = m.group(1)
        if name not in QASM_ANGLES:
            QASM_ANGLES[name] = qasm_angles(QASM_CUSTOM[name])
        return f"gate {name} q0 {{ U({QASM_ANGLES[name]})"
    text = re.sub(r"gate (\w+) q0 \{ U\([^)]*\)", angles, text)
    text = text.replace("(ms[", "(rec[")
    return re.sub(r"(?m)^    ([XYZ]) q", lambda m: f"    {m.group(1).lower()} q", text)


def t_qasm(c, version, skip):
    return answer_of(lambda: qasm_put_right(
        stim.Circuit(c).to_qasm(open_qasm_version=version, skip_dets_and_obs=bool(skip))))


# Stim's Quirk link shows another circuit in two places, and ours does not. `MYY` and `MZZ` are drawn as X parities:
# here they are given to Stim as the `MPP` they are, which it draws with their own. The `!` of an `SPP` target is
# dropped: here Stim gets the other of SPP and SPP_DAG, which the signed product is. A product naming a qubit twice
# is left out by name (quirk-repeated-qubit-product): Stim draws the last factor of each qubit.
def quirk_put_right(circuit):
    out = stim.Circuit()
    for op in circuit:
        if isinstance(op, stim.CircuitRepeatBlock):
            out.append(stim.CircuitRepeatBlock(op.repeat_count, quirk_put_right(op.body_copy())))
        elif op.name in ("MYY", "MZZ"):
            targets = op.targets_copy()
            for a, b in zip(targets[::2], targets[1::2]):
                make = stim.target_y if op.name == "MYY" else stim.target_z
                out.append("MPP", [make(a.value), stim.target_combiner(), make(b.value)])
        elif op.name in ("SPP", "SPP_DAG"):
            for group in op.target_groups():
                flipped = sum(t.is_inverted_result_target for t in group) % 2
                name = {"SPP": "SPP_DAG", "SPP_DAG": "SPP"}[op.name] if flipped else op.name
                plain = []
                for t in group:
                    make = stim.target_x if t.is_x_target else stim.target_y if t.is_y_target else stim.target_z
                    plain += [make(t.value), stim.target_combiner()]
                out.append(name, plain[:-1])
        else:
            out.append(op)
    return out


def repeats_a_qubit_in_a_product(circuit):
    for op in circuit:
        if isinstance(op, stim.CircuitRepeatBlock):
            if repeats_a_qubit_in_a_product(op.body_copy()):
                return True
        elif op.name in ("MPP", "SPP", "SPP_DAG"):
            for group in op.target_groups():
                if len({t.value for t in group}) != len(group):
                    return True
    return False


def t_quirk(c):
    return answer_of(lambda: quirk_put_right(stim.Circuit(c)).to_quirk_url())


def t_dem(c, flags, approx):
    def run():
        return stim.Circuit(c).detector_error_model(
            flatten_loops=flags[0] == "1", allow_gauge_detectors=flags[1] == "1",
            approximate_disjoint_errors=float(approx) if approx else False,
            ignore_decomposition_failures=flags[2] == "1",
            block_decomposition_from_introducing_remnant_edges=flags[3] == "1")
    return answer_of(run)


def t_tsim(c):
    def run():
        sim = stim.TableauSimulator()
        sim.do(stim.Circuit(c))
        t = sim.current_inverse_tableau()
        return f"{sim.num_qubits} " + base.outputs(t)
    return answer_of(run)


# Flows to ask about.

def generators(c):
    try:
        return stim.Circuit(c).flow_generators()
    except ValueError:
        return []


def product_of(rng, gens):
    """A product of a few generators; None where they do not commute."""
    picked = rng.sample(gens, min(len(gens), rng.choice([1, 1, 2, 2, 3])))
    result = picked[0]
    for f in picked[1:]:
        try:
            result = result * f
        except ValueError:
            return None
    return result


def flow_parts(f):
    return [f.input_copy(), f.output_copy(), list(f.measurements_copy()), list(f.included_observables_copy())]


def make_flow(inp, out, meas, obs):
    """The flow's text. Signs sit on the output, as Stim writes them."""
    sign = inp.sign * out.sign
    inp, out = inp * (1 / inp.sign), out * (1 / out.sign)

    def pauli(p):
        return str(p)[1:] if len(p) else ""
    terms = ([pauli(out)] if out.weight else []) + [f"rec[{m}]" for m in meas] + [f"obs[{k}]" for k in obs]
    right = " xor ".join(terms) if terms else "1"
    return f"{pauli(inp) if inp.weight else '1'} -> {'-' if sign == -1 else ''}{right}"


def random_pauli(rng, n):
    return stim.PauliString("".join(rng.choice("___XYZ") for _ in range(n)))


def spoil(rng, f, num_measurements):
    """The flow with one thing changed."""
    inp, out, meas, obs = flow_parts(f)
    n = max(len(inp), len(out), 1)
    kind = rng.randrange(5)
    if kind == 0:
        out = -out if len(out) else stim.PauliString("-" + "_")
    elif kind == 1 or (kind == 2 and not num_measurements):
        which = rng.randrange(2)
        p = [inp, out][which]
        p = p + stim.PauliString(n - len(p)) if len(p) < n else p
        q = rng.randrange(n)
        p[q] = rng.choice([k for k in range(4) if k != p[q]])
        if which:
            out = p
        else:
            inp = p
    elif kind == 2:
        m = rng.randrange(num_measurements) - (num_measurements if meas and meas[0] < 0 else 0)
        meas = sorted(set(meas) ^ {m})
    elif kind == 3:
        obs = sorted(set(obs) ^ {rng.randrange(3)})
    else:
        inp = random_pauli(rng, n)
    return make_flow(inp, out, meas, obs)


def with_observable(rng, c, gens):
    """The circuit with a generator's output included in observable 0, and the flow that then holds."""
    candidates = [f for f in gens if f.output_copy().weight]
    if not candidates:
        return None
    f = rng.choice(candidates)
    inp, out, meas, obs = flow_parts(f)
    targets = " ".join(f"{'_XYZ'[out[q]]}{q}" for q in range(len(out)) if out[q])
    circuit = str(stim.Circuit(c + f"\nOBSERVABLE_INCLUDE(0) {targets}"))
    empty = stim.PauliString(len(out))
    flipped = empty if out.sign == 1 else -empty
    return circuit, make_flow(inp, flipped, meas, [0])


def solve_flows(rng, c):
    """A few flows to solve for: paulis of generators, and of nothing."""
    gens = generators(c)
    n = max(stim.Circuit(c).num_qubits, 1)
    lines = []
    for _ in range(rng.randrange(1, 4)):
        f = product_of(rng, gens) if gens and rng.random() < 0.8 else None
        if f is not None:
            inp, out = f.input_copy(), f.output_copy()
        else:
            inp, out = random_pauli(rng, n), random_pauli(rng, n)
        if inp.weight or out.weight:
            lines.append(make_flow(inp, out, [], []))
    return "\n".join(lines)


def reversal_flows(rng, c):
    gens = generators(c)
    lines = []
    for _ in range(rng.choice([0, 1, 1, 2, 3])):
        if gens:
            f = product_of(rng, gens)
            if f is not None:
                lines.append(str(f))
    return "\n".join(lines)


QASM_OPTIONS = [(2, 0), (2, 1), (3, 0), (3, 1)]


def regions_options(rng, c):
    circuit = stim.Circuit(c)
    targets, ticks = "all", "all"
    if rng.random() < 0.4:
        picks = ["D", "L"] + [f"D{k}" for k in range(circuit.num_detectors)] + \
            [f"L{k}" for k in range(circuit.num_observables)]
        targets = ",".join(rng.sample(picks, min(len(picks), rng.randrange(1, 4))))
    if rng.random() < 0.4:
        ticks = ",".join(str(rng.randrange(circuit.num_ticks + 2)) for _ in range(rng.randrange(1, 4)))
    return int(rng.random() < 0.4), targets, ticks


def dem_options(rng):
    flags = "".join(rng.choice("01") for _ in range(4))
    return flags, rng.choice(["", "", "0.01", "0.2", "1"])


# Row 3: the same text.

def text_cases(args):
    rng = random.Random(SEED + 3)
    out = []

    def add(op, a, want, name=None):
        out.append(Case(op, a, want, name=name))

    def all_functions(c, name):
        add("flowgen", [c], t_flowgen(c), name)
        flows = solve_flows(rng, c)
        add("solve", [c, flows], t_solve(c, flows), name)
        add("cinv", [c], t_cinv(c), name)
        for keep in (0, 1):
            add("trev", [keep, c, ""], t_trev(c, "", keep), name)
        flows = reversal_flows(rng, c)
        add("trev", [0, c, flows], t_trev(c, flows, 0), name)
        for unknown in (0, 1):
            add("missing", [unknown, c], t_missing(c, unknown), name)
        add("regions", [0, "all", "all", c], t_regions(c, 0, "all", "all"), name)
        for version, skip in QASM_OPTIONS:
            add("qasm", [version, skip, c], t_qasm(c, version, skip), name)
        add("quirk", [c], t_quirk(c), name)
        flags, approx = dem_options(rng)
        add("dem", [flags, approx, c], t_dem(c, flags, approx), name)

    for name, c in real_circuits(args):
        all_functions(c, name)
        noiseless = str(stim.Circuit(c).without_noise())
        for version, skip in QASM_OPTIONS:
            add("qasm", [version, skip, noiseless], t_qasm(noiseless, version, skip), name)
        kept = str(stim.Circuit("\n".join(l for l in c.split("\n")
                                          if not l.strip().startswith("DETECTOR") or rng.random() < 0.6)))
        for unknown in (0, 1):
            add("missing", [unknown, kept], t_missing(kept, unknown), name)

    for k in range(RANDOM + 100):
        c = random_circuit(rng, noisy_measure=rng.random() < 0.3, mpp_repeat=rng.random() < 0.2,
                           noise=rng.random() < 0.5)
        add("flowgen", [c], t_flowgen(c))
    for k in range(RANDOM + 100):
        c = random_circuit(rng, noise=rng.random() < 0.3, mpp_repeat=rng.random() < 0.2)
        flows = solve_flows(rng, c)
        add("solve", [c, flows], t_solve(c, flows))
    for k in range(RANDOM + 100):
        c = base.unitary_circuit(rng, size(rng)) if rng.random() < 0.9 else random_circuit(rng, length=6)
        if rng.random() < 0.3:
            c += "\nTICK\nH 0"
        add("cinv", [c], t_cinv(c))
    for k in range(RANDOM + 400):
        if rng.random() < 0.75:
            reset = rng.random() < 0.6
            c = checked_circuit(rng, reset=reset, feedback=False)
        else:
            c = base.unitary_circuit(rng, size(rng))
        flows = reversal_flows(rng, c)
        keep = int(rng.random() < 0.3)
        add("trev", [keep, c, flows], t_trev(c, flows, keep))
    for k in range(RANDOM + 200):
        c = checked_circuit(rng, noise=rng.random() < 0.3) if rng.random() < 0.5 else \
            random_circuit(rng, noise=rng.random() < 0.3, mpad=rng.random() < 0.1)
        if rng.random() < 0.6:
            c = "\n".join(l for l in c.split("\n") if not l.strip().startswith("DETECTOR") or rng.random() < 0.5)
        unknown = rng.randrange(2)
        add("missing", [unknown, c], t_missing(c, unknown))
    for k in range(RANDOM + 200):
        c = checked_circuit(rng, noise=rng.random() < 0.3, ticks=0.25, reset=rng.random() < 0.7) \
            if rng.random() < 0.7 else random_circuit(rng, ticks=0.25, noise=False)
        ignore, targets, ticks = regions_options(rng, c)
        add("regions", [ignore, targets, ticks, c], t_regions(c, ignore, targets, ticks))
    for version, skip in QASM_OPTIONS:
        for k in range(RANDOM + 100):
            c = random_circuit(rng, noise=rng.random() < 0.05, noisy_measure=False,
                               mpad=rng.random() < 0.3, feedback=version == 3 or rng.random() < 0.05,
                               mpp_repeat=rng.random() < 0.2, pauli_obs=rng.random() < 0.4)
            if version == 2 and not skip and rng.random() < 0.9:
                c = "\n".join(l for l in c.split("\n") if not l.startswith(("DETECTOR", "OBSERVABLE")))
            add("qasm", [version, skip, c], t_qasm(c, version, skip))
    for k in range(RANDOM + 100):
        c = random_circuit(rng, mpp_repeat=rng.random() < 0.2)
        add("quirk", [c], t_quirk(c))
    for k in range(20):
        # Wide circuits, where the export picks its spare qubit another way.
        c = Rich(rng, 20).text(16) + "\nMPP X17*Z18\nMZZ 3 19\nSPP Y1*Y18\nMPP Y9*Z2\nMYY 19 4"
        add("quirk", [c], t_quirk(c))
    for k in range(RANDOM + 300):
        c = checked_circuit(rng, noise=True, reset=rng.random() < 0.9)
        if rng.random() < 0.2:
            c += "\nREPEAT 5 {\n    X_ERROR(0.125) 0\n    MR 0\n    DETECTOR rec[-1]\n}"
        flags, approx = dem_options(rng)
        add("dem", [flags, approx, c], t_dem(c, flags, approx))
    return out


def coords_after_shift(c):
    """Whether a SHIFT_COORDS runs after a detector or a qubit coordinate, so that Stim's reversal shifts it."""
    def walk(circuit, seen):
        found = False
        for op in circuit:
            if isinstance(op, stim.CircuitRepeatBlock):
                body = op.body_copy()
                for _ in range(min(op.repeat_count, 2)):
                    inner, seen = walk(body, seen)
                    found |= inner
            elif op.name in ("DETECTOR", "QUBIT_COORDS"):
                seen = True
            elif op.name == "SHIFT_COORDS":
                found |= seen and any(op.gate_args_copy())
        return found, seen
    return walk(stim.Circuit(c), False)[0]


def without_coords(text):
    return re.sub(r"(?m)^(\s*(?:DETECTOR|QUBIT_COORDS)(?:\[[^\]]*\])?)\([^)]*\)", r"\1", text)


def coords_right(case, answer):
    """Stim's answer but for the coordinates; and the coordinates are the ones the original circuit gives."""
    if case.want == "error" or answer in ("error", "crash", "not run"):
        return answer == case.want
    ours_text = answer.replace(";", "\n")
    ours_circuit, _, ours_flows = ours_text.partition("\n#FLOWS#\n")
    stim_circuit, _, stim_flows = case.want.partition("\n#FLOWS#\n")
    ours = stim.Circuit(ours_circuit)
    original = stim.Circuit(case.args[1])
    if ours_flows.strip("\n") != stim_flows.strip("\n"):
        return False
    if str(stim.Circuit(without_coords(str(ours)))) != str(stim.Circuit(without_coords(str(stim.Circuit(stim_circuit))))):
        return False
    if ours.get_final_qubit_coordinates() != original.get_final_qubit_coordinates():
        return False
    mine = collections.Counter(tuple(v) for v in ours.get_detector_coordinates().values())
    theirs = collections.Counter(tuple(v) for v in original.get_detector_coordinates().values())
    return not mine - theirs


def keep(case):
    """Text cases left out of the comparison, by name."""
    if case.op in ("flowgen", "solve") and mr_repeated(case.args[0]):
        return "mr-repeated-qubit"
    if case.op == "missing" and mr_repeated(case.args[1]):
        return "mr-repeated-qubit"
    if case.op == "trev" and reset_repeated(case.args[1]):
        return "reset-repeated-qubit"
    if case.op == "quirk" and repeats_a_qubit_in_a_product(stim.Circuit(case.args[0])):
        return "quirk-repeated-qubit-product"
    return None


def multiplied_out(circuit):
    """The circuit with each product multiplied out by Stim's PauliString, the qubits in the order first named."""
    out = stim.Circuit()
    for op in circuit:
        if isinstance(op, stim.CircuitRepeatBlock):
            out.append(stim.CircuitRepeatBlock(op.repeat_count, multiplied_out(op.body_copy())))
        elif op.name in ("MPP", "SPP", "SPP_DAG"):
            for group in op.target_groups():
                product = stim.PauliString(circuit.num_qubits)
                for t in group:
                    one = stim.PauliString(circuit.num_qubits)
                    one[t.value] = "X" if t.is_x_target else "Y" if t.is_y_target else "Z"
                    product *= -one if t.is_inverted_result_target else one
                assert product.sign in (1, -1)
                name = op.name
                if name != "MPP" and product.sign == -1:
                    name = {"SPP": "SPP_DAG", "SPP_DAG": "SPP"}[name]
                targets = []
                for q in dict.fromkeys(t.value for t in group):
                    if product[q]:
                        make = (None, stim.target_x, stim.target_y, stim.target_z)[product[q]]
                        targets += [make(q), stim.target_combiner()]
                if targets:
                    out.append(name, targets[:-1])
        else:
            out.append(op)
    return out


# Row 4: the same refusals.

def refusal_cases(args):
    rng = random.Random(SEED + 4)
    out = []

    def refuse(op, a, stim_says, name):
        assert stim_says == "error", (op, a, stim_says, name)
        out.append(Case(op, a, "error", name=name))

    anti = ["MPP X0*Z0", "SPP X0*Z0", "MPP X0*Y0*Z0"]
    early = ["CX rec[-1] 0", "M 0\nCX rec[-2] 0", "DETECTOR rec[-1]", "OBSERVABLE_INCLUDE(0) rec[-1]"]
    for c in anti + early[:2]:
        refuse("flowgen", [c], t_flowgen(c), "flowgen")
        refuse("solve", [c, "Z -> Z"], t_solve(c, "Z -> Z"), "solve")
        refuse("missing", [0, c], t_missing(c, 0), "missing")
    for flows in ["1 -> 1", "1 -> rec[-1]", "Z -> Z\n1 -> obs[0]"]:
        refuse("solve", ["M 0", flows], t_solve("M 0", flows), "empty-flow")

    for c in ["M 0", "R 0", "MR 0", "MPP X0", "MPAD 0", "HERALDED_ERASE(0.1) 0", "X_ERROR(0.1) 0",
              "E(0.1) X0\nELSE_CORRELATED_ERROR(0.1) X0", "DETECTOR", "OBSERVABLE_INCLUDE(0)",
              "REPEAT 3 {\n    M 0\n}"]:
        refuse("cinv", [c], t_cinv(c), "no-inverse")

    bad_reversal = [
        ("E(0.1) X0\nELSE_CORRELATED_ERROR(0.1) X0", ""), ("MPAD 0\nCX rec[-1] 0", ""), ("M 0\nCZ 0 rec[-1]", ""),
        ("MXX(0.1) 0 1\nDETECTOR rec[-2]", ""), ("M 0\nDETECTOR rec[-1]", ""), ("MX 0\nDETECTOR rec[-1]", ""),
        ("R 0\nMX 0\nDETECTOR rec[-1]", ""), ("H 0", "Z -> Z"), ("M 0", "1 -> Z"), ("M 0", "Z -> rec[-2]"),
        ("M 0", "Z -> rec[1]"), ("R 0", "Z -> Z"), ("H 0", "X -> X"), ("CX 0 1", "Z_ -> _Z"),
        ("R 0\nOBSERVABLE_INCLUDE(0) X0", ""),
    ]
    for c, flows in bad_reversal:
        refuse("trev", [0, c, flows], t_trev(c, flows, 0), "trev")
    for k in range(400):
        c = checked_circuit(rng, feedback=False, noise=rng.random() < 0.3)
        lines = c.split("\n")
        if stim.Circuit(c).num_measurements and rng.random() < 0.7:
            lines.append(f"DETECTOR rec[-{rng.randrange(1, stim.Circuit(c).num_measurements + 1)}]")
        flows = reversal_flows(rng, c)
        if flows and rng.random() < 0.7:
            f = stim.Flow(flows.split("\n")[0])
            flows = spoil(rng, f, stim.Circuit(c).num_measurements)
        c = "\n".join(lines)
        if reset_repeated(c):
            continue
        try:
            says = t_trev(c, flows, 0)
        except ValueError:
            continue
        if says == "error":
            out.append(Case("trev", [0, c, flows], "error", name="random"))

    for c in ["MPP X0*Z0\nDETECTOR rec[-1]", "SPP X0*Z0"]:
        refuse("regions", [0, "all", "all", c], t_regions(c, 0, "all", "all"), "regions")
        refuse("dem", ["0000", "", c], t_dem(c, "0000", ""), "dem")
    for c in ["MX 0\nDETECTOR rec[-1]", "R 0\nTICK\nMX 0\nDETECTOR rec[-1]", "TICK\nR 0\nTICK\nMX 0\nDETECTOR rec[-1]",
              "MX 0\nOBSERVABLE_INCLUDE(0) rec[-1]", "DETECTOR rec[-1]"]:
        refuse("regions", [0, "all", "all", c], t_regions(c, 0, "all", "all"), "anticommutes")
    for k in range(200):
        c = random_circuit(rng, ticks=0.25, noise=False)
        says = t_regions(c, 0, "all", "all")
        if says == "error":
            out.append(Case("regions", [0, "all", "all", c], "error", name="random"))

    for version, c in [(1, "H 0"), (4, "H 0"), (0, "H 0"), (2, "X_ERROR(0.1) 0"), (3, "DEPOLARIZE1(0.1) 0"),
                       (3, "DEPOLARIZE2(0.1) 0 1"), (3, "E(0.1) X0"), (3, "HERALDED_ERASE(0.1) 0"),
                       (3, "PAULI_CHANNEL_1(0.1, 0, 0) 0"), (2, "M 0\nCX rec[-1] 0"), (2, "CX sweep[0] 0"),
                       (2, "MPAD 1"), (2, "M 0\nDETECTOR rec[-1]"), (2, "M 0\nOBSERVABLE_INCLUDE(0) rec[-1]"),
                       (3, "MPP X0*Z0"), (3, "M 0\nCX rec[-2] 0\nDETECTOR rec[-1]")]:
        refuse("qasm", [version, 0, c], t_qasm(c, version, 0), "qasm")
    # Stim is not asked here: it ends with a segmentation fault on the first, and for the second writes
    # `ms[18446744073709551615]`. A record before the first measurement is refused by its other functions.
    for c in ["DETECTOR rec[-1]", "M 0\nCX rec[-2] 0"]:
        out.append(Case("qasm", [3, 0, c], "error", name="stim-crashes-or-writes-garbage"))

    for c in ["MPP X0*Z0", "SPP X0*Z0"]:
        says = t_quirk(c)
        if says == "error":
            out.append(Case("quirk", [c], "error", name="quirk"))

    for c in ["M 0\nDETECTOR rec[-2]", "MX 0\nDETECTOR rec[-1]", "PAULI_CHANNEL_1(0.1, 0.2, 0.3) 0\nM 0",
              "HERALDED_ERASE(0.1) 0\nHERALDED_PAULI_CHANNEL_1(0.1, 0.1, 0, 0) 0",
              "E(0.1) X0\nTICK\nELSE_CORRELATED_ERROR(0.1) X0\nM 0\nDETECTOR rec[-1]", "DEPOLARIZE1(1) 0\nM 0"]:
        says = t_dem(c, "0000", "")
        if says == "error":
            out.append(Case("dem", ["0000", "", c], "error", name="dem"))
    for k in range(400):
        c = random_circuit(rng, noise=True)
        flags, approx = dem_options(rng)
        if t_dem(c, flags, approx) == "error":
            out.append(Case("dem", [flags, approx, c], "error", name="random"))
    return out


# Row 5: whether a circuit has a flow.

def hasflow_cases(args):
    rng = random.Random(SEED + 5)
    out = []

    def ask(c, flows, name=None):
        for unsigned in (0, 1):
            def run():
                circuit = stim.Circuit(c)
                return "".join("T" if circuit.has_flow(f, unsigned=bool(unsigned)) else "F" for f in flows_of(flows))
            out.append(Case("hasflows", [unsigned, c, flows], answer_of(run), name=name))

    def around(c, name=None):
        gens = generators(c)
        if not gens:
            return
        m = stim.Circuit(c).num_measurements
        true, false = [], []
        for _ in range(4):
            f = product_of(rng, gens)
            if f is not None:
                true.append(str(f))
                false.append(spoil(rng, f, m))
        if true:
            ask(c, "\n".join(true), name)
            ask(c, "\n".join(false), name)
        built = with_observable(rng, c, gens)
        if built is not None:
            circuit, flow = built
            ask(circuit, flow, name)
            ask(circuit, spoil(rng, stim.Flow(flow), m), name)

    for name, c in real_circuits(args):
        around(c, name)
    for k in range(RANDOM + 100):
        around(random_circuit(rng, noise=rng.random() < 0.3, mpp_repeat=rng.random() < 0.2,
                              mpad=rng.random() < 0.3, pauli_obs=rng.random() < 0.5))
    # Flows that name what the circuit has not: refused by both.
    for c, f in [("M 0", "Z -> rec[-2]"), ("M 0", "Z -> rec[1]"), ("H 0", "X -> rec[0]")]:
        ask(c, f, "out-of-range")
    for c, f in [("H 0", "X_ -> Z"), ("H 0", "XX -> ZX"), ("H 0", "___X -> ___X"), ("", "Z -> Z"), ("", "Z -> -Z")]:
        ask(c, f, "wider-than-the-circuit")
    return out


# Row 6: meaning.

def holds(circuit, flows):
    return circuit.has_all_flows(flows, unsigned=True)


def deterministic(circuit):
    try:
        circuit.without_noise().detector_error_model()
    except ValueError:
        return False
    return True


def split_trev(answer):
    circuit, _, flows = answer.replace(";", "\n").partition("\n#FLOWS#\n")
    return stim.Circuit(circuit), flows_of(flows.strip("\n"))


def reversal_right(original, flows, answer):
    """The reversed circuit has the reversed flows, its detectors stay deterministic, and it has no new ones."""
    if answer in ("error", "crash", "not run"):
        return False
    try:
        circuit, inverted = split_trev(answer)
    except ValueError:
        return False
    if len(inverted) != len(flows):
        return False
    for before, after in zip(flows, inverted):
        # The two ends swap; signs are dropped.
        a, b = before.input_copy(), after.output_copy()
        c, d = before.output_copy(), after.input_copy()
        if str(a)[1:].rstrip("_") != str(b)[1:].rstrip("_") or str(c)[1:].rstrip("_") != str(d)[1:].rstrip("_"):
            return False
    return (holds(circuit, inverted) and circuit.num_detectors <= original.num_detectors
            and circuit.num_observables <= original.num_observables
            and (not deterministic(original) or deterministic(circuit)))


def meaning_cases(args):
    rng = random.Random(SEED + 6)
    out = []

    # Every flow generator we give is a flow by our own test, with signs and without.
    def self_check(c, name=None):
        if t_flowgen(c) == "error":
            return
        out.append(Case("selfflows", [c], f"ok {len(generators(c))}", lambda a: a.startswith("ok "), name))

    for name, c in real_circuits(args):
        self_check(c, name)
    for k in range(RANDOM):
        self_check(random_circuit(rng, noise=rng.random() < 0.3, mpp_repeat=rng.random() < 0.2))

    # A circuit and its inverse leave nothing.
    for k in range(RANDOM):
        c = base.unitary_circuit(rng, size(rng))

        def verify(answer, c=c):
            if answer == "error":
                return False
            both = stim.Circuit(c) + stim.Circuit(answer.replace(";", "\n"))
            return both.to_tableau() == stim.Tableau(both.num_qubits)
        out.append(Case("cinv", [c], str(stim.Circuit(c).inverse() + stim.Circuit("H 0\nH 0")), verify, "cinv"))

    # A time-reversed circuit has the reversed flows. Reversing twice gives back the flows.
    made = 0
    while made < RANDOM:
        c = checked_circuit(rng, reset=rng.random() < 0.6, feedback=False, pauli_obs=False)
        flows = reversal_flows(rng, c)
        if reset_repeated(c) or t_trev(c, flows, 0) == "error":
            continue
        made += 1
        original, wanted = stim.Circuit(c), flows_of(flows)

        def once(answer, original=original, wanted=wanted):
            return reversal_right(original, wanted, answer)
        stand_in = t_trev(c, flows, 1)
        out.append(Case("trev", [0, c, flows], stand_in, once, "once"))

        def twice(answer, original=original, wanted=wanted):
            if answer in ("error", "crash", "not run"):
                return False
            circuit, back = split_trev(answer)
            unsigned = [stim.Flow(input=f.input_copy() * (1 / f.input_copy().sign),
                                  output=f.output_copy() * (1 / f.output_copy().sign),
                                  measurements=list(b.measurements_copy()))
                        for f, b in zip(wanted, back)]
            return (len(back) == len(wanted) and holds(circuit, back) and holds(circuit, unsigned)
                    and (not deterministic(original) or deterministic(circuit)))

        def stim_twice(c=c, flows=flows):
            a, f = stim.Circuit(c).time_reversed_for_flows(flows_of(flows))
            return a.time_reversed_for_flows(f, dont_turn_measurements_into_resets=True)
        twice_stand_in = answer_of(stim_twice, trev_show)
        if twice_stand_in != "error":
            out.append(Case("trev2", [c, flows], twice_stand_in, twice, "twice"))

    # Where Stim is wrong: MR naming a qubit twice. The right answer is Stim's for the targets taken one at a time.
    made = 0
    while made < RANDOM // 2:
        n = rng.choice([1, 2, 3])
        c = Rich(rng, n, noise=False, heralded=False, sweep=False).text(10)
        c += "\n" + rng.choice(["MR", "MRX", "MRY"]) + " " + " ".join(str(rng.randrange(n)) for _ in range(n + 1))
        c += "\n" + random_circuit(rng, noise=False, heralded=False, sweep=False, length=5, feedback=False)
        if not mr_repeated(c) or t_flowgen(c) == "error":
            continue
        made += 1
        original = stim.Circuit(c)
        apart = str(base.one_at_a_time(original))
        want = t_flowgen(apart)
        out.append(Case("flowgen", [c], want, name="mr-repeated-qubit"))
        unknown = rng.randrange(2)
        out.append(Case("missing", [unknown, c], t_missing(apart, unknown), name="mr-repeated-qubit"))
        flows = solve_flows(rng, apart)
        stim_solved = t_solve(apart, flows)

        def solved(answer, original=original, flows=flows, stim_solved=stim_solved):
            if answer in ("error", "crash", "not run"):
                return stim_solved == "error"
            ours, theirs = eval_solution(answer), eval_solution(stim_solved)
            if len(ours) != len(theirs) or [x is None for x in ours] != [x is None for x in theirs]:
                return False
            for f, m in zip(flows_of(flows), ours):
                if m is not None and not original.has_flow(stim.Flow(
                        input=f.input_copy(), output=f.output_copy(), measurements=m), unsigned=True):
                    return False
            return True
        out.append(Case("solve", [c, flows], stim_solved, solved, "mr-repeated-qubit"))

    # Where Stim is wrong: time reversal of a reset naming a qubit twice.
    made = 0
    fixed = ["R 0\nR 0 0\nM 0 0\nDETECTOR rec[-1]", "R 0\nMR 0 0\nDETECTOR rec[-1]", "R 0\nMR 0 0\nDETECTOR rec[-2]",
             "R 0 1\nH 0\nMR 0 1 0\nDETECTOR rec[-1]", "RX 0 0\nMX 0\nDETECTOR rec[-1]"]
    while made < RANDOM // 2:
        if fixed:
            c = fixed.pop()
        else:
            n = rng.choice([1, 2, 3])
            gate = rng.choice(["R", "RX", "RY", "MR", "MRX", "MRY"])
            c = checked_circuit(rng, reset=True, feedback=False, pauli_obs=False, noise=False)
            c += "\n" + gate + " " + " ".join(str(rng.randrange(n)) for _ in range(n + 1))
            apart = stim.Circuit(c)
            try:
                extra = base.one_at_a_time(apart).missing_detectors()
            except ValueError:
                continue
            c = str(apart + extra)
        if not reset_repeated(c):
            continue
        original = stim.Circuit(c)
        if not deterministic(original) and "DETECTOR" in c:
            # Stim's missing_detectors is itself wrong for some of these circuits.
            continue
        apart = str(base.one_at_a_time(original))
        flows = reversal_flows(rng, apart)
        if t_trev(apart, flows, 0) == "error":
            continue
        made += 1
        wanted = flows_of(flows)

        def once(answer, original=original, wanted=wanted):
            return reversal_right(original, wanted, answer)
        out.append(Case("trev", [0, c, flows], t_trev(apart, flows, 0), once, "reset-repeated-qubit"))

    # Where Stim is wrong: a Quirk link of a product naming a qubit twice. The right answer is Stim's link of the
    # product multiplied out.
    made = 0
    while made < RANDOM // 2:
        n = rng.choice([1, 2, 3, 20])
        lines = []
        for _ in range(rng.randrange(1, 4)):
            qs = [rng.randrange(n) for _ in range(rng.randrange(1, 3))]
            factors = [(rng.choice("XYZ"), q) for q in qs + [rng.choice(qs), rng.choice(qs)]]
            rng.shuffle(factors)
            lines.append(rng.choice(["MPP", "SPP", "SPP_DAG"]) + " " + ("!" if rng.random() < 0.3 else "")
                         + "*".join(f"{p}{q}" for p, q in factors))
        c = "\n".join(lines)
        original = stim.Circuit(c)
        try:
            reduced = multiplied_out(original)
        except AssertionError:
            continue
        reduced.append("QUBIT_COORDS", [original.num_qubits - 1], [0])
        made += 1
        out.append(Case("quirk", [c], t_quirk(str(reduced)), name="quirk-repeated-qubit-product"))
    return out


def eval_solution(text):
    """`[None, [0, 1]]`, as Stim's Python writes it."""
    assert re.fullmatch(r"[\[\]None, 0-9-]*", text), text
    return eval(text, {"__builtins__": {}})


# Row 7: MPAD and inverted measurements.

def leftover_cases(args):
    rng = random.Random(SEED + 7)
    out = []
    # MPAD's 0 and 1 count as qubits.
    fixed = ["MPAD 0", "MPAD 1", "H 0\nMPAD 0 1", "MPAD 1\nX 0", "REPEAT 3 {\n    MPAD 1\n}", "MPAD 0\nCX rec[-1] 0"]
    for c in fixed:
        out.append(Case("tsim", [c], t_tsim(c), name="mpad"))
    for k in range(RANDOM):
        lines = base.unitary_circuit(rng, 1, length=4, tags=False)
        lines = "\n".join(l for l in lines.split("\n") if not l.startswith("SPP"))
        c = lines + f"\nMPAD {rng.randrange(2)}\n"
        out.append(Case("tsim", [c], t_tsim(c), name="mpad"))

    # The 88 inputs with an inverted measurement, which check_circuits.sh leaves out of its text comparison.
    inverted = [case.args[0] for case in base.text_cases(args) if base.keep(case) == "inverted-measurement"]
    assert len(inverted) == 88, len(inverted)
    for c in inverted:
        original = stim.Circuit(c)
        try:
            base.one_at_a_time(original).without_noise().flow_generators()
        except ValueError:
            # A product that is not Hermitian: the circuit has no meaning, and must be refused.
            out.append(Case("simp", [c], "error", name="inverted-measurement"))
            continue

        def verify(answer, original=original):
            if answer == "error":
                return False
            ours = stim.Circuit(answer.replace(";", "\n"))
            return base.same_behaviour(original.without_noise(), ours.without_noise()) and \
                base.flip_probabilities(ours) == base.flip_probabilities(original)
        # The stand-in: an equal circuit, written another way.
        out.append(Case("simp", [c], str(base.one_at_a_time(original)), verify, "inverted-measurement"))
    return out


SETS = {"text": text_cases, "refusals": refusal_cases, "hasflow": hasflow_cases, "meaning": meaning_cases,
        "leftovers": leftover_cases}


# Running our program, and comparing.

def run_ours(program, cases):
    """One answer a case; `crash` for a case that ended the program."""
    answers = []
    while len(answers) < len(cases):
        rest = cases[len(answers):]
        done = subprocess.run(["prlimit", "--as=8000000000", "timeout", "600", str(program), "circuits"],
                              input="".join(c.line() + "\n" for c in rest), capture_output=True, text=True)
        got = done.stdout.split("\n")[:-1]
        answers += got[:len(rest)]
        if len(got) < len(rest):
            answers.append("crash")
            print(f"  the program ended (exit {done.returncode}): {done.stderr.strip()[-200:]}")
            if answers.count("crash") > 5:
                answers += ["not run"] * (len(cases) - len(answers))
    return answers


def stim_stand_in(cases):
    return [c.want.replace("\n", ";") for c in cases]


def right(case, answer):
    if callable(case.how):
        try:
            return case.how(case, answer) if case.how is coords_right else case.how(answer)
        except (ValueError, IndexError, AssertionError, SyntaxError):
            return False
    want = case.want.replace("\n", ";")
    if case.op == "regions" and answer not in ("error", "crash", "not run"):
        return sorted(x for x in answer.split(";") if x) == sorted(x for x in want.split(";") if x)
    return answer == want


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
    left_out = collections.Counter()
    by_meaning = collections.Counter()
    if args.set == "text":
        kept = []
        for c in cases:
            why = keep(c)
            if why:
                left_out[why] += 1
                continue
            if c.op == "trev" and coords_after_shift(c.args[1]):
                # Not left out: compared but for the coordinates, which are held against the original circuit's.
                c.how = coords_right
                by_meaning["coords-after-shift"] += 1
            kept.append(c)
        cases = kept

    wrong = []
    for width, program in programs.items():
        (args.work / f"{args.set}.{width}.out").unlink(missing_ok=True)
        if program == "STIM":
            answers = stim_stand_in(cases)
        else:
            if not pathlib.Path(program).exists():
                sys.exit(f"{program} is not built")
            answers = run_ours(program, cases)
        (args.work / f"{args.set}.{width}.out").write_text("".join(a + "\n" for a in answers))
        # The answers at the other widths are only compared with these, by the row `widths`.
        if width == 256:
            wrong = [(c, a) for c, a in zip(cases, answers) if not right(c, a)]
        elif "crash" in answers or "not run" in answers:
            sys.exit(f"width {width}: a case ended the program")

    ops = collections.Counter(c.op for c in cases)
    refused = sum(1 for c in cases if c.want == "error")
    print(f"{len(cases)} cases ({refused} refused): {dict(ops)}")
    if left_out:
        print(f"left out of this row, by name, and checked in `meaning`: {dict(left_out)}")
    if by_meaning:
        print(f"compared but for the coordinates, which are checked against the original's: {dict(by_meaning)}")
    if args.set == "hasflow":
        answered = "".join(c.want for c in cases if c.want != "error")
        print(f"{answered.count('T')} true and {answered.count('F')} false answers. A false flow passes our sampled "
              f"test with chance at most 2^-256 (256 samples, each catching it with chance 1/2).")
    if wrong:
        by = collections.Counter((c.op, c.name if len(c.name) < 30 else "") for c, _ in wrong)
        print(f"{len(wrong)} wrong: {by.most_common(10)}")
        for c, a in wrong[:4]:
            print(f"  {c.name}: {c.line()[:600]!r}")
            if not callable(c.how):
                print(f"    Stim: {str(c.want)[:400]!r}")
            print(f"    ours: {a[:400]!r}")
        sys.exit(1)


main()
