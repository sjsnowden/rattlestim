# Part of RattleStim. Apache License 2.0; see LICENSE and NOTICE.
"""Rows 3 to 8 of check_circuits.sh. The expected answers are Stim 1.16.0's.

    text      the functions whose answer is one definite text or number, as Stim writes it
    refusals  a stated list of inputs that must be refused, without a crash
    states    state vectors and unitary matrices, to within TOLERANCE on every amplitude
    meaning   what Stim's Python does not reach, and where the port departs from Stim, checked by meaning
    widths    the answers of the three rows above are the same bytes at 64, 128 and 256 bits

A program given as the word STIM is Stim itself, which is how each row's generator is tried before there is
anything to compare it with.

Our side is `rattlestim circuits`, a command of ours: one case a line on standard input, `op\targ\t...`, with a
newline written as `;`, and one line of answer for each. A refusal is the word `error`.

Where the comparison leaves a case out, it does so by one of the names in LEFT_OUT, each a fault of Stim 1.16.0 or a
place where Stim's Python is not the function ported. Every such case is checked another way.
"""
import argparse
import collections
import contextlib
import io
import os
import pathlib
import random
import re
import subprocess
import sys
import tempfile

import numpy as np
import stim

WIDTHS = (64, 128, 256)
SEED = 20261223
CASE_COUNT = 120
RANDOM = 500
TOLERANCE = 1e-5

LEFT_OUT = {
    "mpp-repeated-qubit": "count_determined_measurements overwrites, not multiplies, a qubit named twice in a product",
    "noisy-measurement": "decomposed() drops a measurement's flip probability",
    "classical-cz": "decomposed() writes CZ with a classical bit second as CX with the bit as its target",
    "inverted-measurement": "decomposed() raises on MX, MY, MR, MRX, MRY, MXX, MYY or MZZ with a `!` target",
    "unitary-annotation": "Circuit.inverse() is not circuit_inverse_unitary, which refuses all but unitary gates",
}

GATES = stim.gate_data()
ONE_QUBIT = sorted(n for n, g in GATES.items() if g.is_unitary and g.is_single_qubit_gate)
TWO_QUBIT = sorted(n for n, g in GATES.items() if g.is_unitary and g.is_two_qubit_gate and n not in ("SPP", "SPP_DAG"))
METHODS = ["elimination", "graph_state", "mpp_state", "mpp_state_unsigned"]


class Case:
    def __init__(self, op, args, want, how="exact", name=None):
        self.op, self.args, self.want, self.how = op, [str(a) for a in args], want, how
        self.name = name or op

    def line(self):
        return "\t".join([self.op, *(a.replace("\n", ";") for a in self.args)])


def stim_answer(f):
    try:
        return str(f())
    except (ValueError, IndexError, TypeError, KeyError, RuntimeError, OverflowError):
        return "error"


# Inputs.

def qubits(rng, n, k):
    return rng.sample(range(n), k)


def pauli_product(rng, n, allow_repeat=False):
    k = rng.randrange(1, min(n, 4) + 1)
    qs = [rng.randrange(n) for _ in range(k)] if allow_repeat else qubits(rng, n, k)
    return "*".join(("!" if rng.random() < 0.1 else "") + rng.choice("XYZ") + str(q) for q in qs)


def unitary_line(rng, n):
    r = rng.random()
    if r < 0.45 or n < 2:
        ts = [rng.randrange(n) for _ in range(rng.randrange(1, 4))]
        return f"{rng.choice(ONE_QUBIT)} {' '.join(map(str, ts))}"
    if r < 0.93:
        ts = []
        for _ in range(rng.randrange(1, 4)):
            ts += qubits(rng, n, 2)
        return f"{rng.choice(TWO_QUBIT)} {' '.join(map(str, ts))}"
    return f"{rng.choice(['SPP', 'SPP_DAG'])} " + " ".join(pauli_product(rng, n) for _ in range(rng.randrange(1, 3)))


def unitary_circuit(rng, n, length=None, repeat=True, tags=True):
    lines = []
    for _ in range(rng.randrange(0, length or 14)):
        r = rng.random()
        if repeat and r < 0.06:
            body = "\n".join(unitary_line(rng, n) for _ in range(rng.randrange(1, 4)))
            lines.append(f"REPEAT {rng.randrange(1, 4)} {{\n{body}\n}}")
        else:
            line = unitary_line(rng, n)
            if tags and r > 0.95:
                line = re.sub(r"^(\w+)", r"\1[t]", line)
            lines.append(line)
    return "\n".join(lines)


ANNOTATIONS = ["TICK", "QUBIT_COORDS(1, 2.5) 0", "SHIFT_COORDS(0, 0, 1)", "DETECTOR(1, 0.125)",
               "OBSERVABLE_INCLUDE(2)", "DETECTOR[tag](1234567, -0.5)"]
NOISE = ["X_ERROR({p}) {q}", "Y_ERROR({p}) {q}", "Z_ERROR({p}) {q}", "DEPOLARIZE1({p}) {q}", "I_ERROR({p}) {q}",
         "DEPOLARIZE2({p}) {q} {r}", "PAULI_CHANNEL_1({p}, {p}, {p}) {q}", "E({p}) X{q} Z{r}",
         "ELSE_CORRELATED_ERROR({p}) Y{q}", "HERALDED_ERASE({p}) {q}", "HERALDED_PAULI_CHANNEL_1({p}, {p}, 0, 0) {q}",
         "II_ERROR({p}) {q} {r}",
         "PAULI_CHANNEL_2(0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, {p}) {q} {r}"]


class Mixed:
    """A circuit with everything: measurements, resets, feedback, sweep bits, noise, annotations, blocks."""

    def __init__(self, rng, n, *, noise=True, noisy_measure=False, mpad=True, classical_cz=False, mpp_repeat=False,
                 heralded=True, sweep=True):
        self.rng, self.n = rng, n
        self.noise, self.noisy_measure, self.mpad = noise, noisy_measure, mpad
        self.classical_cz, self.mpp_repeat, self.heralded, self.sweep = classical_cz, mpp_repeat, heralded, sweep
        self.results = 0

    def arg(self):
        if self.noisy_measure and self.rng.random() < 0.5:
            return f"({self.rng.choice(['0.125', '0.001', '1'])})"
        return ""

    def rec(self):
        return f"rec[-{self.rng.randrange(1, self.results + 1)}]"

    def line(self):
        rng, n = self.rng, self.n
        r = rng.random()
        q = rng.randrange(n)
        if r < 0.45:
            return unitary_line(rng, n)
        if r < 0.55:
            name = rng.choice(["M", "MX", "MY", "MR", "MRX", "MRY"])
            ts = [rng.randrange(n) for _ in range(rng.randrange(1, 4))]
            self.results += len(ts)
            return f"{name}{self.arg()} " + " ".join(("!" if rng.random() < 0.1 else "") + str(t) for t in ts)
        if r < 0.62 and n >= 2:
            ts = []
            for _ in range(rng.randrange(1, 3)):
                a, b = qubits(rng, n, 2)
                ts.append(f"{a} {b}")
                self.results += 1
            return f"{rng.choice(['MXX', 'MYY', 'MZZ'])}{self.arg()} {' '.join(ts)}"
        if r < 0.69:
            k = rng.randrange(1, 4)
            self.results += k
            return f"MPP{self.arg()} " + " ".join(pauli_product(rng, n, self.mpp_repeat and rng.random() < 0.5)
                                                  for _ in range(k))
        if r < 0.74:
            return f"{rng.choice(['R', 'RX', 'RY'])} {q} {rng.randrange(n)}"
        if r < 0.80 and self.results:
            gate = rng.choice(["CX", "CY", "CZ", "XCZ", "YCZ"])
            bit = self.rec() if not self.sweep or rng.random() < 0.8 else f"sweep[{rng.randrange(3)}]"
            if gate in ("XCZ", "YCZ"):
                return f"{gate} {q} {bit}"
            if gate == "CZ" and self.classical_cz and rng.random() < 0.5:
                return f"CZ {q} {bit}"
            return f"{gate} {bit} {q}"
        if r < 0.82 and self.mpad:
            self.results += 1
            return f"MPAD{self.arg()} {rng.randrange(2)}"
        if r < 0.90 and self.noise:
            text = rng.choice(NOISE)
            if not self.heralded and text.startswith("HERALDED"):
                return "TICK"
            if "{r}" in text and n < 2:
                return "TICK"
            a, b = qubits(rng, n, 2) if n >= 2 else (q, q)
            if text.startswith("HERALDED"):
                self.results += 1
            return text.format(p=rng.choice(["0.125", "0.001", "0", "1e-07", "0.0123456789"]), q=a, r=b)
        if r < 0.93 and self.results:
            return f"{rng.choice(['DETECTOR', 'OBSERVABLE_INCLUDE(1)'])} {self.rec()}"
        return rng.choice(ANNOTATIONS)

    def text(self, length=16):
        lines = []
        for _ in range(self.rng.randrange(0, length)):
            if self.rng.random() < 0.05:
                before = self.results
                body = "\n".join(self.line() for _ in range(self.rng.randrange(1, 4)))
                times = self.rng.randrange(1, 4)
                self.results += (self.results - before) * (times - 1)
                lines.append(f"REPEAT {times} {{\n{body}\n}}")
            else:
                lines.append(self.line())
        return "\n".join(lines)


def size(rng, big=(1, 2, 3, 4, 5, 6)):
    if rng.random() < 0.04:
        return rng.choice([63, 64, 65, 130])
    return rng.choice(big)


def cases_120(directory):
    found = sorted(p for p in directory.iterdir() if (p / "circuit.stim").is_file())
    if len(found) != CASE_COUNT:
        sys.exit(f"{len(found)} cases under {directory}, not {CASE_COUNT}")
    return [(p.name, stim.Circuit((p / "circuit.stim").read_text())) for p in found]


def random_tableau(rng, n):
    c = stim.Circuit()
    if n:
        c.append("I", [n - 1])
    for _ in range(rng.randrange(0, 4 * n + 2) if n else 0):
        if n > 1 and rng.random() < 0.5:
            c.append(rng.choice(TWO_QUBIT), qubits(rng, n, 2))
        else:
            c.append(rng.choice(ONE_QUBIT), [rng.randrange(n)])
    return c.to_tableau()


def outputs(t):
    """A tableau as `rattlestim stab` and `rattlestim circuits` read one."""
    n = len(t)
    return ",".join(str(t.x_output(k)) for k in range(n)) + "|" + ",".join(str(t.z_output(k)) for k in range(n))


def amplitudes(values):
    return " ".join(f"{float(v.real)!r},{float(v.imag)!r}" for v in values)


def matrix(rows):
    return "/".join(amplitudes(row) for row in rows)


# Stim's answers.

def t_inverse(c):
    return stim_answer(lambda: stim.Circuit(c).inverse().flattened())


def t_count(c, unknown):
    return stim_answer(lambda: stim.Circuit(c).count_determined_measurements(unknown_input=bool(unknown)))


def t_c2t(c, flags, inverse=False):
    def run():
        t = stim.Circuit(c).to_tableau(ignore_noise=flags[0] == "1", ignore_measurement=flags[1] == "1",
                                       ignore_reset=flags[2] == "1")
        return t.inverse() if inverse else t
    return stim_answer(run)


def stabilizers_of(text):
    return [stim.PauliString(s) for s in text.split(",")] if text else []


def t_s2t(text, flags):
    return stim_answer(lambda: stim.Tableau.from_stabilizers(
        stabilizers_of(text), allow_redundant=flags[0] == "1", allow_underconstrained=flags[1] == "1"))


def t_s2t_inverse(text, flags):
    def run():
        sim = stim.TableauSimulator()
        sim.set_state_from_stabilizers(stabilizers_of(text), allow_redundant=flags[0] == "1",
                                       allow_underconstrained=flags[1] == "1")
        return sim.current_inverse_tableau()
    return stim_answer(run)


def t_simp(c):
    return stim_answer(lambda: stim.Circuit(c).decomposed())


def mpp_reduced(c):
    """The circuit with every product of MPP that names a qubit twice multiplied out."""
    out = []
    for line in c.split("\n"):
        m = re.match(r"(\s*MPP(?:\([^)]*\))?) (.*)", line)
        if not m:
            out.append(line)
            continue
        for product in m.group(2).split():
            terms = {}
            phase, flips = 1, 0
            for term in product.split("*"):
                flips ^= term.startswith("!")
                term = term.lstrip("!")
                p = stim.PauliString(term[0])
                q = int(term[1:])
                product_so_far = terms.get(q, stim.PauliString("_"))
                new = product_so_far * p
                phase *= new.sign
                terms[q] = new * (1 / new.sign)
            if phase.imag:
                return None
            kept = [f"{'_XYZ'[terms[q][0]]}{q}" for q in sorted(terms) if terms[q][0]]
            negate = flips ^ (phase.real < 0)
            if not kept:
                out.append(f"MPAD {int(negate)}")
            else:
                out.append(f"{m.group(1)} {'!' if negate else ''}{'*'.join(kept)}")
    return "\n".join(out)


def has_repeated_qubit_product(c):
    for line in c.split("\n"):
        if line.strip().startswith("MPP"):
            for product in line.split()[1:]:
                qs = [t.lstrip("!")[1:] for t in product.split("*")]
                if len(set(qs)) != len(qs):
                    return True
    return False


# Row 3: the same text.

def text_cases(args):
    rng = random.Random(SEED + 3)
    out = []
    real = cases_120(args.cases)
    for name, c in real:
        text = str(c)
        out.append(Case("inverse", [text], t_inverse(text), name=name))
        for unknown in (0, 1):
            out.append(Case("count", [unknown, text], t_count(text, unknown), name=name))
        out.append(Case("c2t", ["111", 0, text], t_c2t(text, "111"), name=name))
        out.append(Case("c2t", ["000", 0, text], t_c2t(text, "000"), name=name))
        if not noisy_measurement(c):
            out.append(Case("simp", [text], t_simp(text), name=name))
        else:
            out.append(Case("simp", [text], t_simp(text), how="without-measurement-noise", name=name))
        t = c.to_tableau(ignore_noise=True, ignore_measurement=True, ignore_reset=True)
        for method in METHODS:
            out.append(Case("t2c", [method, outputs(t)], stim_answer(lambda: t.to_circuit(method)), name=name))
        zs = ",".join(str(t.z_output(k)) for k in range(len(t)))
        out.append(Case("s2t", ["00", zs], t_s2t(zs, "00"), name=name))
        out.append(Case("s2tinv", ["00", zs], t_s2t_inverse(zs, "00"), name=name))

    for k in range(RANDOM + 100):
        c = unitary_circuit(rng, size(rng))
        if rng.random() < 0.08:
            c += "\n" + rng.choice(["M 0", "R 0", "X_ERROR(0.1) 0", "MPAD 0", "MPP X0"])
        out.append(Case("inverse", [c], t_inverse(c)))

    for k in range(RANDOM + 200):
        m = Mixed(rng, size(rng), noisy_measure=rng.random() < 0.3, mpad=rng.random() < 0.1,
                  heralded=rng.random() < 0.1, sweep=rng.random() < 0.2)
        c = m.text(20)
        unknown = rng.randrange(2)
        out.append(Case("count", [unknown, c], t_count(c, unknown)))

    for k in range(RANDOM + 200):
        n = size(rng)
        flags = "".join(rng.choice("01") for _ in range(3))
        if rng.random() < 0.6:
            c = unitary_circuit(rng, n)
        else:
            flags = "".join(rng.choice("0111") for _ in range(3))
            c = Mixed(rng, n, noise=rng.random() < 0.5, noisy_measure=rng.random() < 0.2).text(8)
        inverse = int(k % 5 == 0)
        out.append(Case("c2t", [flags, inverse, c], t_c2t(c, flags, inverse)))

    for k in range(RANDOM + 40):
        t = random_tableau(rng, rng.choice([0, 1, 2, 3, 4, 5, 6, 8]) if rng.random() > 0.04 else rng.choice([64, 65]))
        for method in METHODS:
            out.append(Case("t2c", [method, outputs(t)], stim_answer(lambda: t.to_circuit(method))))
    for k in range(20):
        t = random_tableau(rng, rng.choice([1, 2]))
        method = rng.choice(["nonsense", "", "Elimination"])
        out.append(Case("t2c", [method, outputs(t)], stim_answer(lambda: t.to_circuit(method))))

    for op, answer in (("s2t", t_s2t), ("s2tinv", t_s2t_inverse)):
        for k in range(RANDOM + 200):
            text, flags = stabilizer_set(rng)
            out.append(Case(op, [flags, text], answer(text, flags)))

    for k in range(RANDOM + 200):
        c = Mixed(rng, size(rng), mpp_repeat=rng.random() < 0.3, noisy_measure=False).text()
        out.append(Case("simp", [c], t_simp(c)))
    return out


def noisy_measurement(c):
    for op in c:
        if isinstance(op, stim.CircuitRepeatBlock):
            if noisy_measurement(op.body_copy()):
                return True
        elif GATES[op.name].produces_measurements and op.name not in ("MPAD",) and op.gate_args_copy():
            if not op.name.startswith("HERALDED"):
                return True
    return False


def stabilizer_set(rng):
    n = rng.choice([1, 2, 3, 4, 5, 6, 8]) if rng.random() > 0.03 else rng.choice([64, 65])
    t = random_tableau(rng, n)
    strings = [t.z_output(k) for k in range(n)]
    rng.shuffle(strings)
    r = rng.random()
    if r < 0.25:
        strings = strings[:rng.randrange(0, n + 1)]
    elif r < 0.5:
        for _ in range(rng.randrange(1, 4)):
            a, b = rng.choice(strings), rng.choice(strings)
            extra = a * b
            if rng.random() < 0.25:
                extra = -extra
            strings.insert(rng.randrange(len(strings) + 1), extra)
    elif r < 0.6:
        strings.insert(rng.randrange(len(strings) + 1), t.x_output(rng.randrange(n)))
    elif r < 0.7:
        strings = [s for s in strings] + [stim.PauliString(rng.randrange(1, n + 1))]
        if rng.random() < 0.5:
            strings[-1] = -strings[-1]
    elif r < 0.75:
        strings = strings[:rng.randrange(0, n + 1)]
        strings.append(stim.PauliString.random(rng.randrange(1, n + 1)) if False else
                       stim.PauliString("".join(rng.choice("_XYZ") for _ in range(rng.randrange(1, n + 3)))))
    flags = "".join(rng.choice("01") for _ in range(2))
    return ",".join(str(s) for s in strings), flags


# Row 4: the same refusals. Every case here must be answered `error`.

def refusal_cases(args):
    rng = random.Random(SEED + 4)
    out = []

    def refuse(op, a, stim_says, name):
        # Stim must refuse it too, unless the name is in LEFT_OUT.
        if name not in LEFT_OUT:
            assert stim_says == "error", (op, a, stim_says, name)
        out.append(Case(op, a, "error", name=name))

    for c in ["M 0", "MX 0", "MY 0", "R 0", "RX 0", "MR 0", "X_ERROR(0.1) 0", "DEPOLARIZE1(0.1) 0", "E(0.1) X0",
              "MPP X0*Z1", "MXX 0 1", "MPAD 0", "HERALDED_ERASE(0.1) 0", "H 0\nREPEAT 3 {\n M 0\n}"]:
        refuse("inverse", [c], t_inverse(c), "dissipative")
    for c in ["TICK", "H 0\nTICK\nH 0", "QUBIT_COORDS(1) 0", "SHIFT_COORDS(1)", "H 0\nDETECTOR"]:
        refuse("inverse", [c], t_inverse(c), "unitary-annotation")

    # count_determined_measurements refuses what it cannot peek.
    for c in ["MPAD 0", "HERALDED_ERASE(0) 0", "HERALDED_PAULI_CHANNEL_1(0,0,0,0) 0", "MPP X0*Z0", "MPP X0*Y0*Z0",
              "CX rec[-1] 0", "SPP X0*Z0", "M 0\nCX rec[-2] 0"]:
        for unknown in (0, 1):
            refuse("count", [unknown, c], t_count(c, unknown), "count")

    for flags, c in [("000", "M 0"), ("000", "R 0"), ("000", "MR 0"), ("000", "X_ERROR(0.1) 0"),
                     ("011", "DEPOLARIZE1(0.1) 0"), ("101", "M 0"), ("110", "R 0"), ("101", "MR 0"),
                     ("110", "MR 0"), ("011", "M(0.1) 0"), ("000", "MPP X0"), ("000", "MPAD 0"),
                     ("000", "HERALDED_ERASE(0.1) 0"), ("010", "CX rec[-1] 0"), ("111", "MPP X0*Z0"),
                     ("111", "SPP X0*Z0"), ("111", "M 0\nCX rec[-2] 0")]:
        if c == "M 0\nCX rec[-2] 0" or c == "MPP X0*Z0":
            continue
        refuse("c2t", [flags, 0, c], t_c2t(c, flags), "no-tableau")

    for text, flags in [("+XX,+ZZ,+YY", "00"), ("+XX,+ZZ,+YY", "10"), ("+Z,-Z", "11"), ("+Z,+X", "11"),
                        ("+YY,+YX", "00"), ("+XX,+ZZ,-YY", "00"), ("+XX", "00"), ("+X_,+_X,+ZZ", "11"),
                        ("-_", "11"), ("+_", "00"), ("+XX,+ZZ,+Z_", "11")]:
        refuse("s2t", [flags, text], t_s2t(text, flags), "stabilizers")
        refuse("s2tinv", [flags, text], t_s2t_inverse(text, flags), "stabilizers")

    h = 0.5 ** 0.5
    vectors = [[], [0], [1, 1, 1], [1, 2], [1, 1, 1, 0], [0, 0, 0, 0], [h, h * np.exp(1j * np.pi / 4)],
               [0.5, 0.5, 0.5, 0.25], [1, 0, 0, 1, 0, 0, 0, 0, 0], [0.6, 0.8], [1, 1, 1, 1j],
               [1, 1, 1, 1, 1, 1, 1, 0]]
    for k in range(60):
        n = rng.randrange(1, 4)
        vectors.append([rng.choice([0, 1, -1, 1j, -1j, 2, 0.5]) for _ in range(1 << n)])
    for v in vectors:
        a = np.array(v, dtype=np.complex64)
        for little in (0, 1):
            says = stim_answer(lambda: stim.Tableau.from_state_vector(a, endian="little" if little else "big"))
            if says != "error":
                continue
            out.append(Case("v2t", [little, amplitudes(a)], "error", name="vector"))
            out.append(Case("v2c", [little, amplitudes(a)], "error", name="vector"))

    matrices = [[[1, 0], [0, 0]], [[h, h], [h, h]], [[1, 0], [0, np.exp(1j * np.pi / 4)]],
                [[1, 0], [0]], [[1]] * 2, [[1, 0, 0], [0, 1, 0], [0, 0, 1]],
                np.diag([1, 1, 1, 1j]).tolist(), np.eye(8)[[0, 1, 2, 3, 4, 5, 7, 6]].tolist(),
                np.zeros((4, 4)).tolist(), np.eye(2)[[0, 0]].tolist(), [], [[1, 0], [0, 2]]]
    for k in range(60):
        n = rng.randrange(1, 4)
        u = np.array(random_tableau(rng, n).to_unitary_matrix(endian="little"))
        if rng.random() < 0.5:
            u[:, rng.randrange(1 << n)] *= rng.choice([1j, -1, np.exp(1j * np.pi / 4)])
        else:
            a, b = rng.sample(range(1 << n), 2)
            u[[a, b]] = u[[b, a]]
        matrices.append(u.tolist())
    for m in matrices:
        rows = [np.array(row, dtype=np.complex64) for row in m]
        for little in (0, 1):
            says = stim_answer(lambda: stim.Tableau.from_unitary_matrix(rows, endian="little" if little else "big"))
            if says != "error":
                continue
            out.append(Case("u2t", [little, matrix(rows)], "error", name="matrix"))

    for c in ["M 0", "R 0", "MR 0", "X_ERROR(0.1) 0", "X_ERROR(0) 0", "MPP X0", "MPAD 0"]:
        out.append(Case("sv", [1, c], "error", name="noisy-or-dissipative"))

    for c in ["MPP X0*Z0", "SPP X0*Z0"]:
        refuse("simp", [c], t_simp(c), "anti-hermitian")

    for k in range(300):
        c = "H 0\n" + rng.choice(["M", "MX", "R", "RY", "MRX"]) + " 0"
        refuse("inverse", [c], t_inverse(c), "dissipative")
    return out


# Row 5: state vectors.

def state_cases(args):
    rng = random.Random(SEED + 5)
    out = []
    real = cases_120(args.cases)
    for name, c in real:
        if c.num_qubits <= 8:
            t = c.to_tableau(ignore_noise=True, ignore_measurement=True, ignore_reset=True)
            for little, endian in ((1, "little"), (0, "big")):
                out.append(Case("t2u", [little, outputs(t)], t.to_unitary_matrix(endian=endian), "matrix", name))
    for k in range(RANDOM + 100):
        n = rng.choice([0, 1, 2, 3, 4, 5, 6, 7, 8])
        c = unitary_circuit(rng, max(n, 1), 4 * n + 3)
        if n == 0:
            c = ""
        little = rng.randrange(2)
        endian = "little" if little else "big"
        want = stim.Circuit(c).to_tableau().to_state_vector(endian=endian)
        out.append(Case("sv", [little, c], want, "vector"))

    for k in range(RANDOM + 100):
        n = rng.choice([0, 1, 2, 3, 4, 5, 6, 7, 8])
        little = rng.randrange(2)
        endian = "little" if little else "big"
        v = np.array(random_tableau(rng, n).to_state_vector(endian=endian), dtype=np.complex64)
        if rng.random() < 0.4:
            v = v * np.complex64(rng.uniform(-100, 100) + 1j * rng.uniform(-100, 100))
        want = stim_answer(lambda: stim.Tableau.from_state_vector(v, endian=endian))
        out.append(Case("v2t", [little, amplitudes(v)], want))
        # Back to amplitudes: the circuit built from them gives them again.
        out.append(Case("vrt", [little, amplitudes(v)],
                        stim.Tableau.from_state_vector(v, endian=endian).to_state_vector(endian=endian), "vector"))

    for k in range(RANDOM + 40):
        n = rng.choice([0, 1, 1, 2, 2, 3, 3, 4, 5]) if k % 25 else rng.choice([6, 7, 8])
        little = rng.randrange(2)
        endian = "little" if little else "big"
        t = random_tableau(rng, n)
        u = t.to_unitary_matrix(endian=endian)
        out.append(Case("t2u", [little, outputs(t)], u, "matrix"))
        rows = [np.array(row, dtype=np.complex64) for row in u]
        if rng.random() < 0.3:
            phase = np.complex64(np.exp(1j * rng.uniform(0, 6.3)))
            rows = [row * phase for row in rows]
        want = stim_answer(lambda: stim.Tableau.from_unitary_matrix(rows, endian=endian))
        out.append(Case("u2t", [little, matrix(rows)], want))

    for k in range(RANDOM + 100):
        text, flags = stabilizer_set(rng)
        strings = stabilizers_of(text)
        if not strings or max(len(s) for s in strings) > 8:
            continue

        def run(flags=flags, strings=strings):
            return stim.Tableau.from_stabilizers(strings, allow_redundant=flags[0] == "1",
                                                 allow_underconstrained=flags[1] == "1")
        try:
            t = run()
        except ValueError:
            continue
        little = rng.randrange(2)
        endian = "little" if little else "big"
        v = t.to_state_vector(endian=endian)
        # Stabilizers to amplitudes, and amplitudes back to stabilizers.
        out.append(Case("s2v", [flags, little, text], v, "vector"))
        v = np.array(v, dtype=np.complex64)
        want = stim_answer(lambda: stim.Tableau.from_state_vector(v, endian=endian))
        out.append(Case("v2t", [little, amplitudes(v)], want))
    return out


# Row 6: meaning.

def same_state(a, b, n):
    states = []
    for c in (a, b):
        sim = stim.TableauSimulator()
        sim.do(c)
        sim.set_num_qubits(n)
        states.append(sim.canonical_stabilizers())
    return states[0] == states[1]


def one_at_a_time(c):
    """The same circuit with every target group in an instruction of its own, kept apart by TICKs.

    Stim 1.16.0's flow generators take the targets of an `MR` that names a qubit twice as if they acted at once.
    """
    out = stim.Circuit()
    for op in c:
        if isinstance(op, stim.CircuitRepeatBlock):
            out.append(stim.CircuitRepeatBlock(op.repeat_count, one_at_a_time(op.body_copy())))
            continue
        groups = op.target_groups()
        if not groups:
            out.append(op)
        for group in groups:
            if op.name in ("MPP", "SPP", "SPP_DAG"):
                group = [x for t in group for x in (stim.target_combiner(), t)][1:]
            out.append(stim.CircuitInstruction(op.name, group, op.gate_args_copy()))
            out.append("TICK")
    return out


def same_behaviour(original, ours):
    """Without noise: the same stabilizer flows, which cover every input state, the record and the signs.

    Equal circuits need not give equal random results from one seed, so sampled records are not compared.
    """
    if ours.num_qubits < original.num_qubits:
        # A dropped I or II may have been all that named the last qubit.
        ours = ours + stim.Circuit(f"I {original.num_qubits - 1}")
    return original.num_qubits == ours.num_qubits and original.num_measurements == ours.num_measurements and \
        one_at_a_time(original).flow_generators() == one_at_a_time(ours).flow_generators()


def stim_help_decomposition(name):
    text = io.StringIO()
    with tempfile.TemporaryFile(mode="w+b") as f:
        saved = os.dup(1)
        sys.stdout.flush()
        os.dup2(f.fileno(), 1)
        try:
            stim.main(command_line_args=["help", name])
        finally:
            os.dup2(saved, 1)
            os.close(saved)
        f.seek(0)
        text = f.read().decode()
    at = text.find("MBQC Decomposition")
    if at < 0:
        return None
    lines = []
    for line in text[at:].split("\n")[1:]:
        if line.strip() and not line.startswith("    "):
            break
        line = line.strip()
        if line and not line.startswith("#"):
            lines.append(line)
    return str(stim.Circuit("\n".join(lines)))


def meaning_cases(args):
    rng = random.Random(SEED + 6)
    out = []
    real = cases_120(args.cases)

    # The measurement based decompositions: Stim's help prints them, and each must have the gate's flows.
    names = sorted({g.name for g in GATES.values()})
    for name in names:
        gate = GATES[name]
        want = stim_help_decomposition(name)

        def verify(answer, gate=gate, want=want, name=name):
            if want is None:
                return answer == "none"
            if answer == "none" or answer == "error":
                return False
            circuit = stim.Circuit(answer.replace(";", "\n"))
            if str(circuit) != want:
                return False
            flows = [f for f in (gate.flows or []) if f.input_copy().weight and f.output_copy().weight]
            return circuit.has_all_flows(flows)
        stand_in = "none" if want is None else want
        out.append(Case("mbqc", [name], stand_in, verify, name))

    # The graph simulator, on every unitary gate, and the circuit it writes: the same state.
    circuits = [f"{g} 2 5" if GATES[g].is_two_qubit_gate else f"{g} 2" for g in ONE_QUBIT + TWO_QUBIT]
    circuits = ["H 0 1 2 3 4 5 6 7\nCZ 0 2 2 5 5 7 1 2 3 5\nS 0 2\n" + c for c in circuits]
    for k in range(RANDOM):
        c = unitary_circuit(rng, size(rng), 24)
        circuits.append("\n".join(l for l in c.split("\n") if not l.startswith("SPP")))
    for c in circuits:
        circuit = stim.Circuit(c)
        for hs in (0, 1):
            def verify(answer, circuit=circuit):
                return answer != "error" and same_state(circuit, stim.Circuit(answer.replace(";", "\n")),
                                                        circuit.num_qubits)
            stand_in = str(circuit.to_tableau().to_circuit("graph_state"))
            out.append(Case("graph", [hs, c], stand_in, verify, "graph"))

    # The circuit built from amplitudes: it makes them, up to a global factor.
    for k in range(RANDOM):
        n = rng.choice([0, 1, 2, 3, 4, 5, 6, 7, 8])
        little = rng.randrange(2)
        endian = "little" if little else "big"
        v = np.array(random_tableau(rng, n).to_state_vector(endian=endian), dtype=np.complex64)
        v = v * np.complex64(rng.uniform(0.1, 30) + 1j * rng.uniform(-30, 30))

        def verify(answer, v=v, endian=endian, n=n):
            if answer == "error":
                return False
            c = stim.Circuit(answer.replace(";", "\n"))
            if c.num_qubits != n:
                return False
            got = np.array(c.to_tableau().to_state_vector(endian=endian))
            unit = v / np.linalg.norm(v)
            return abs(abs(np.vdot(got, unit)) - 1) < TOLERANCE
        stand_in = str(stim.Tableau.from_state_vector(v, endian=endian).to_circuit("elimination"))
        out.append(Case("v2c", [little, amplitudes(v)], stand_in, verify, "v2c"))

    # The inverse of a unitary circuit: after the circuit it leaves nothing.
    for k in range(RANDOM):
        c = unitary_circuit(rng, size(rng))

        def verify(answer, c=c):
            if answer == "error":
                return False
            both = stim.Circuit(c) + stim.Circuit(answer.replace(";", "\n"))
            return both.to_tableau() == stim.Tableau(both.num_qubits)
        out.append(Case("inverse", [c], t_inverse(c), verify, "inverse"))

    # MPP products that name a qubit twice: Stim's count for the multiplied-out circuit.
    made = 0
    while made < RANDOM // 2:
        c = Mixed(rng, rng.choice([1, 2, 3, 4]), mpp_repeat=True, mpad=False, heralded=False, sweep=False).text(12)
        if not has_repeated_qubit_product(c):
            continue
        reduced = mpp_reduced(c)
        unknown = rng.randrange(2)
        if reduced is None:
            continue
        if "MPAD" in reduced:
            # Stim counts nothing with MPAD in it; a product that is +-1 is a result already known.
            pads = len(re.findall(r"^\s*MPAD", reduced, re.MULTILINE))
            if "REPEAT" in reduced or "rec[" in reduced:
                continue
            rest = "\n".join(l for l in reduced.split("\n") if not l.lstrip().startswith("MPAD"))
            want = t_count(rest, unknown)
            if want == "error":
                continue
            if stim.Circuit(rest).num_qubits != stim.Circuit(c).num_qubits:
                continue
            want = str(int(want) + pads)
        else:
            want = t_count(reduced, unknown)
            if want == "error":
                continue
        out.append(Case("count", [unknown, c], want, name="mpp-repeated-qubit"))
        made += 1

    # The simplified circuit where it departs from Stim: a classical bit second in CZ.
    made = 0
    while made < RANDOM // 2:
        c = Mixed(rng, rng.choice([1, 2, 3, 4]), noise=False, classical_cz=True, sweep=False, mpad=True).text(16)
        if not re.search(r"^\s*CZ \d+ rec", c, re.MULTILINE):
            continue
        original = stim.Circuit(c)

        def verify(answer, original=original):
            return answer != "error" and same_behaviour(original, stim.Circuit(answer.replace(";", "\n")))
        stand_in = str(original)
        out.append(Case("simp", [c], stand_in, verify, "classical-cz"))
        made += 1

    # Where a measurement is noisy: the same error model, and the same record and state.
    for name, c in real:
        def verify(answer, c=c):
            if answer == "error":
                return False
            ours = stim.Circuit(answer.replace(";", "\n"))

            def model(x):
                return x.detector_error_model(approximate_disjoint_errors=True, allow_gauge_detectors=False)
            # Depolarizing noise keeps its instruction, so the models agree mechanism for mechanism.
            return model(ours).approx_equals(model(c), atol=1e-12) and \
                same_behaviour(c.without_noise(), ours.without_noise())
        out.append(Case("simp", [str(c)], str(c), verify, "noisy-measurement"))
    made = 0
    while made < RANDOM // 2:
        c = Mixed(rng, rng.choice([1, 2, 3, 4]), noise=False, noisy_measure=True, sweep=False).text(12)
        original = stim.Circuit(c)
        if not noisy_measurement(original):
            continue

        def verify(answer, original=original):
            if answer == "error":
                return False
            ours = stim.Circuit(answer.replace(";", "\n"))
            return same_behaviour(original.without_noise(), ours.without_noise()) and \
                flip_probabilities(ours) == flip_probabilities(original)
        out.append(Case("simp", [c], str(original), verify, "noisy-measurement"))
        made += 1

    # Where a measurement is inverted and Stim raises.
    fixed = [f"{name} !0 1" for name in ("MX", "MY", "MR", "MRX", "MRY")] + \
        [f"{name} {a} {b} 2 3" for name in ("MXX", "MYY", "MZZ") for a, b in (("!0", "1"), ("0", "!1"), ("!0", "!1"))]
    fixed = ["H 0 2\n" + c for c in fixed]
    made = 0
    while made < RANDOM // 2:
        if fixed:
            c = fixed.pop()
        else:
            c = Mixed(rng, rng.choice([1, 2, 3, 4]), noise=False, sweep=False).text(12)
        if not copies_inversion(c):
            continue
        original = stim.Circuit(c)

        def verify(answer, original=original):
            return answer != "error" and same_behaviour(original, stim.Circuit(answer.replace(";", "\n")))
        out.append(Case("simp", [c], str(original), verify, "inverted-measurement"))
        made += 1
    return out


def flip_probabilities(c):
    """The flip probability of each measurement result, in order."""
    out = []
    for op in c.flattened():
        g = GATES[op.name]
        if not g.produces_measurements:
            continue
        args = op.gate_args_copy()
        p = args[0] if args and not op.name.startswith("HERALDED") else 0.0
        targets = op.targets_copy()
        if op.name in ("MPP",):
            count = sum(1 for t in targets if not t.is_combiner) - sum(1 for t in targets if t.is_combiner)
        elif g.is_two_qubit_gate:
            count = len(targets) // 2
        else:
            count = len(targets)
        out += [p] * count
    return out


SETS = {"text": text_cases, "refusals": refusal_cases, "states": state_cases, "meaning": meaning_cases}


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
    out = []
    for c in cases:
        if c.how in ("vector", "matrix"):
            out.append(amplitudes(c.want) if c.how == "vector" else matrix(c.want))
        else:
            out.append(c.want.replace("\n", ";"))
    return out


def complex_of(text):
    out = []
    for pair in text.split():
        re_, im = pair.split(",")
        out.append(complex(float(re_), float(im)))
    return np.array(out)


def right(case, answer):
    if callable(case.how):
        return case.how(answer)
    if case.how == "exact":
        return answer == case.want.replace("\n", ";")
    if answer in ("error", "crash", "not run"):
        return False
    if case.how == "vector":
        got, want = complex_of(answer), np.array(case.want)
        return got.shape == want.shape and bool(np.all(np.abs(got - want) <= TOLERANCE))
    if case.how == "matrix":
        got = np.array([complex_of(row) for row in answer.split("/")])
        want = np.array(case.want)
        return got.shape == want.shape and bool(np.all(np.abs(got - want) <= TOLERANCE))
    if case.how == "without-measurement-noise":
        # Everything but the departure: ours without the measurements' arguments is Stim's.
        stripped = re.sub(r"(?m)^(\s*(?:M|MPAD)(?:\[[^\]]*\])?)\([^)]*\)", r"\1", answer.replace(";", "\n"))
        return str(stim.Circuit(stripped)) == str(stim.Circuit(case.want.replace(";", "\n")))
    raise ValueError(case.how)


def copies_inversion(c):
    """Whether Stim's decomposed() fails on the circuit by putting a measurement's `!` on a gate."""
    try:
        stim.Circuit(c).decomposed()
    except ValueError as ex:
        return "invalid modifiers" in str(ex)
    return False


def keep(case):
    """Text cases of a kind that is left out of the comparison, by name."""
    if case.op == "count" and has_repeated_qubit_product(case.args[1]):
        return "mpp-repeated-qubit"
    if case.op == "simp" and case.how == "exact":
        if case.want == "error":
            return "inverted-measurement" if copies_inversion(case.args[0]) else None
        c = case.args[0]
        if re.search(r"(?m)^\s*CZ(\[[^\]]*\])? (\d+ (rec|sweep)|(rec|sweep)\[\S+ (rec|sweep))", c):
            return "classical-cz"
        if noisy_measurement(stim.Circuit(c)):
            return "noisy-measurement"
    return None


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
    if args.set == "text":
        kept = []
        for c in cases:
            why = keep(c)
            if why:
                left_out[why] += 1
            else:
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
    refused = sum(1 for c in cases if isinstance(c.want, str) and c.want == "error")
    print(f"{len(cases)} cases ({refused} refused): {dict(ops)}")
    if left_out:
        print(f"left out of this row, by name, and checked in `meaning`: {dict(left_out)}")
    if wrong:
        by = collections.Counter((c.op, c.name if len(c.name) < 30 else "") for c, _ in wrong)
        print(f"{len(wrong)} wrong: {by.most_common(8)}")
        for c, a in wrong[:4]:
            print(f"  {c.name}: {c.line()[:300]!r}")
            if not callable(c.how):
                print(f"    Stim: {str(c.want)[:300]!r}")
            print(f"    ours: {a[:300]!r}")
        sys.exit(1)


main()
