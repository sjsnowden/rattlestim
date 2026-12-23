# Part of RattleStim. Apache License 2.0; see LICENSE and NOTICE.
"""Rows 3 to 6 of check_stab.sh.

Cases are made here from a fixed seed, answered by Stim 1.16.0, and put to `rattlestim stab` (a command of ours;
Stim has none). A case is one line of fields separated by tabs, and the answer is one line. A newline inside a
field or an answer is written as `;`. Where Stim raises, the answer is `error`: the two messages are not compared.

A tableau is handed to the program as the text of its outputs, `X0,X1,..|Z0,Z1,..`, each a Pauli string.
The tableaus are made by Stim from seeded random circuits, so no random stream of ours has to match Stim's.
"""
import argparse
import collections
import pathlib
import random
import subprocess
import sys

import stim

SEED = 20261222
WIDTHS = (64, 128, 256)

ONE = ["I", "X", "Y", "Z", "H", "H_XY", "H_YZ", "H_NXY", "H_NXZ", "H_NYZ", "C_XYZ", "C_ZYX", "C_NXYZ", "C_XNYZ",
       "C_XYNZ", "C_NZYX", "C_ZNYX", "C_ZYNX", "SQRT_X", "SQRT_X_DAG", "SQRT_Y", "SQRT_Y_DAG", "S", "S_DAG"]
TWO = ["CX", "CY", "CZ", "XCX", "XCY", "XCZ", "YCX", "YCY", "YCZ", "SWAP", "ISWAP", "ISWAP_DAG", "CXSWAP", "SWAPCX",
       "CZSWAP", "SQRT_XX", "SQRT_XX_DAG", "SQRT_YY", "SQRT_YY_DAG", "SQRT_ZZ", "SQRT_ZZ_DAG", "II"]
ALIASES = ["CNOT", "ZCX", "ZCY", "ZCZ", "H_XZ", "SQRT_Z", "SQRT_Z_DAG"]
# Sizes on both sides of the word boundaries of the three widths.
SIZES = [1, 2, 3, 4, 5, 8, 17, 63, 64, 65, 127, 128, 129, 200, 255, 256, 257]


def one_line(text):
    return str(text).replace("\n", ";")


def answer(f):
    try:
        return one_line(f())
    except (ValueError, IndexError, KeyError, TypeError):
        return "error"


class Cases:
    def __init__(self):
        self.lines = []
        self.expected = []

    def add(self, fields, f):
        fields = [one_line(x) for x in fields]
        assert all("\t" not in x for x in fields)
        self.lines.append("\t".join(fields))
        self.expected.append(answer(f))


def size(rng, large=0.15):
    if rng.random() < large:
        return rng.choice(SIZES)
    return rng.choice([1, 1, 2, 2, 3, 3, 4, 5, 6, 8, 12])


def pauli_text(rng, n, prefix=("", "+", "-", "i", "+i", "-i")):
    density = rng.choice([0.05, 0.5, 1.0])
    body = "".join(rng.choice("XYZ") if rng.random() < density else rng.choice("_I") for _ in range(n))
    return rng.choice(prefix) + body


def sparse_text(rng, n):
    terms = [f"{rng.choice('XYZxyzI')}{rng.randrange(n)}" for _ in range(rng.randrange(1, 8))]
    return rng.choice(["", "+", "-", "i", "-i"]) + "*".join(terms)


def unitary_line(rng, n):
    if n > 1 and rng.random() < 0.5:
        gate = rng.choice(TWO)
        pairs = []
        for _ in range(rng.randrange(1, 4)):
            pairs += rng.sample(range(n), 2)
        return f"{gate} " + " ".join(map(str, pairs))
    return f"{rng.choice(ONE)} " + " ".join(str(rng.randrange(n)) for _ in range(rng.randrange(1, 4)))


def product_line(rng, n, gate):
    groups = []
    for _ in range(rng.randrange(1, 3)):
        qubits = rng.sample(range(n), rng.randrange(1, min(n, 3) + 1))
        groups.append("*".join(f"{rng.choice(['', '!'])}{rng.choice('XYZ')}{q}" for q in qubits))
    return f"{gate} " + " ".join(groups)


def other_line(rng, n):
    q = rng.randrange(n)
    r = rng.randrange(n)
    return rng.choice([
        f"M {q}", f"MX {q}", f"MY {q}", f"R {q}", f"RX {q}", f"RY {q}", f"MR {q}", f"MRX {q}", f"MRY {q}",
        product_line(rng, n, "MPP"), product_line(rng, n, "SPP"), product_line(rng, n, "SPP_DAG"),
        f"X_ERROR(0.1) {q}", f"DEPOLARIZE1(0.1) {q}", "TICK", f"QUBIT_COORDS(1, 2) {q}", "SHIFT_COORDS(1)",
        "MPAD 0 1", f"I_ERROR(0.1) {q}", f"CX rec[-1] {q}", f"CZ rec[-1] {q}", f"CY sweep[0] {q}",
        f"XCZ {q} rec[-1]", f"YCZ {q} sweep[1]", f"CZ {q} rec[-1]", f"REPEAT {rng.randrange(1, 4)} {{\n"
        f"    H {q}\n    CX {q} {(q + 1) % n if n > 1 else 'rec[-1]'}\n}}" if n > 1 else f"S {r}",
    ])


def circuit_text(rng, n, noisy):
    lines = []
    for _ in range(rng.randrange(1, 9)):
        lines.append(other_line(rng, n) if noisy and rng.random() < 0.25 else unitary_line(rng, n))
    if rng.random() < 0.03:
        lines.append(f"H {n + 3}")
    return "\n".join(lines)


def pauli_cases():
    rng = random.Random(SEED)
    c = Cases()
    for _ in range(250):
        n = size(rng)
        a = pauli_text(rng, n)
        b = pauli_text(rng, n if rng.random() < 0.8 else size(rng))
        c.add(["pmul", a, b], lambda: stim.PauliString(a) * stim.PauliString(b))
    for _ in range(250):
        n = size(rng)
        a = pauli_text(rng, n)
        b = pauli_text(rng, n if rng.random() < 0.8 else size(rng))
        c.add(["pcom", a, b], lambda: stim.PauliString(a).commutes(stim.PauliString(b)))
    for _ in range(200):
        n = size(rng)
        kind = rng.random()
        if kind < 0.45:
            a = pauli_text(rng, n)
        elif kind < 0.9:
            a = sparse_text(rng, n)
        else:
            a = list(sparse_text(rng, n) if kind < 0.95 else pauli_text(rng, n))
            a.insert(rng.randrange(len(a) + 1), rng.choice(["*", "q", "9", "-", "i", " ", "X"]))
            a = "".join(a)
        c.add(["ptext", a], lambda: stim.PauliString(a))
    # Every gate, both ways, on a string that reaches its targets.
    for gate in ONE + TWO + ALIASES:
        for direction in ("after", "before"):
            for _ in range(3):
                n = rng.choice([4, 5, 65, 130])
                a = pauli_text(rng, n)
                k = 2 if gate in TWO + ALIASES[:4] else 1
                targets = []
                for _ in range(rng.randrange(1, 4)):
                    targets += rng.sample(range(n), k)
                text = f"{gate} " + " ".join(map(str, targets))
                c.add(["papply", direction, a, text],
                      lambda: getattr(stim.PauliString(a), direction)(stim.Circuit(text)))
    for _ in range(600):
        n = size(rng, 0.1)
        a = pauli_text(rng, n)
        if rng.random() < 0.5:
            a = sparse_text(rng, n) if rng.random() < 0.5 else pauli_text(rng, n, ("", "-"))
        direction = rng.choice(["after", "before"])
        text = circuit_text(rng, n, True)
        c.add(["papply", direction, a, text], lambda: getattr(stim.PauliString(a), direction)(stim.Circuit(text)))
    for _ in range(150):
        gate = rng.choice(ONE + TWO)
        k = 2 if gate in TWO else 1
        n = rng.choice([2, 3, 5, 66, 129])
        a = pauli_text(rng, n)
        targets = []
        for _ in range(rng.randrange(1, 4)):
            targets += rng.sample(range(n), k)
        if rng.random() < 0.05:
            targets = targets[:-1] if k == 2 else targets + [n]
        direction = rng.choice(["after", "before"])
        c.add(["ptableau", direction, a, gate, " ".join(map(str, targets))],
              lambda: getattr(stim.PauliString(a), direction)(stim.Tableau.from_named_gate(gate), targets=targets))
    return c


def random_tableau(rng, n):
    lines = [f"I {n - 1}"] if n else []
    if n:
        for _ in range(min(3 * n + 4, 500)):
            if n > 1 and rng.random() < 0.6:
                lines.append(f"{rng.choice(TWO)} " + " ".join(map(str, rng.sample(range(n), 2))))
            else:
                lines.append(f"{rng.choice(ONE)} {rng.randrange(n)}")
    return stim.Circuit("\n".join(lines)).to_tableau()


def wire(t):
    n = len(t)
    return ",".join(str(t.x_output(k)) for k in range(n)) + "|" + ",".join(str(t.z_output(k)) for k in range(n))


def tableau_size(rng):
    return rng.choice([1, 2, 2, 3, 3, 4, 5, 6, 8, 9, 12]) if rng.random() < 0.94 else rng.choice([0] + SIZES[7:])


def tableau_cases():
    rng = random.Random(SEED + 1)
    c = Cases()
    gates = sorted(name for name, data in stim.gate_data().items() if data.is_unitary) + ALIASES + ["M", "nothing"]
    for name in gates:
        c.add(["tnamed", name], lambda: stim.Tableau.from_named_gate(name))
    large = [random_tableau(rng, n) for n in SIZES[7:]]
    for t in large:
        u = random_tableau(rng, len(t))
        c.add(["tshow", wire(t)], lambda: t)
        c.add(["tthen", wire(t), wire(u)], lambda: t.then(u))
        c.add(["tinv", wire(t), "0"], lambda: t.inverse())
    for _ in range(80):
        t = random_tableau(rng, tableau_size(rng))
        c.add(["tshow", wire(t)], lambda: t)
    for _ in range(160):
        n = tableau_size(rng)
        t, u = random_tableau(rng, n), random_tableau(rng, n)
        c.add(["tthen", wire(t), wire(u)], lambda: t.then(u))
    for k in range(160):
        t = random_tableau(rng, tableau_size(rng))
        unsigned = k % 4 == 0
        c.add(["tinv", wire(t), str(int(unsigned))], lambda: t.inverse(unsigned=unsigned))
    for _ in range(120):
        t = random_tableau(rng, rng.choice([1, 2, 3, 4, 5, 8, 65]))
        k = rng.choice([0, 1, 2, 3, -1, -2, 7, 15, 1000001, -97268201])
        c.add(["tpow", wire(t), str(k)], lambda: t**k)
    for _ in range(80):
        t, u = random_tableau(rng, tableau_size(rng)), random_tableau(rng, tableau_size(rng))
        c.add(["tadd", wire(t), wire(u)], lambda: t + u)
    for _ in range(200):
        n = tableau_size(rng)
        t = random_tableau(rng, n)
        p = pauli_text(rng, n if rng.random() < 0.97 else n + 1)
        c.add(["tapply", wire(t), p], lambda: t(stim.PauliString(p)))
    for _ in range(120):
        n = tableau_size(rng)
        t = random_tableau(rng, n)
        kind = rng.choice(["x", "y", "z", "ix", "iy", "iz"])
        k = rng.randrange(n + 1)
        name = {"x": "x_output", "y": "y_output", "z": "z_output",
                "ix": "inverse_x_output", "iy": "inverse_y_output", "iz": "inverse_z_output"}[kind]
        c.add(["tout", wire(t), kind, str(k)], lambda: getattr(t, name)(k))
    for _ in range(100):
        t = random_tableau(rng, tableau_size(rng))
        canonical = rng.randrange(2)
        c.add(["tstab", wire(t), str(canonical)],
              lambda: ",".join(map(str, t.to_stabilizers(canonicalize=bool(canonical)))))
    for _ in range(40):
        n = tableau_size(rng)
        t = stim.PauliString(pauli_text(rng, n, ("", "-"))).to_tableau()
        if rng.random() < 0.3:
            t = random_tableau(rng, n)
        c.add(["tpauli", wire(t)], lambda: t.to_pauli_string())
    for op in ["tprepend", "tappend"]:
        for _ in range(100):
            n = rng.choice([2, 3, 5, 9, 65, 130])
            t = random_tableau(rng, n)
            gate = rng.choice(ONE + TWO)
            targets = rng.sample(range(n), 2 if gate in TWO else 1)

            def f():
                copy = t.copy()
                method = copy.prepend if op == "tprepend" else copy.append
                method(stim.Tableau.from_named_gate(gate), targets)
                return copy

            c.add([op, wire(t), gate, " ".join(map(str, targets))], f)
    return c


def flow_text(rng, n):
    def side(is_output):
        if rng.random() < 0.15:
            return rng.choice(["1", "-1", "+1"])
        if rng.random() < 0.3:
            return sparse_text(rng, n)
        return pauli_text(rng, n, ("", "-", "i", "-i"))

    left = side(False)
    terms = []
    if rng.random() < 0.8:
        terms.append(side(True))
    for _ in range(rng.choice([0, 0, 1, 2, 3, 5])):
        terms.append(rng.choice([f"rec[{rng.randrange(-5, 6)}]", f"obs[{rng.randrange(0, 4)}]"]))
    if not terms:
        terms.append("1")
    right = " xor ".join(terms)
    if rng.random() < 0.1:
        right = "-" + right
    text = f"{left} -> {right}"
    if rng.random() < 0.05:
        chars = list(text)
        chars.insert(rng.randrange(len(chars) + 1), rng.choice([" ", ">", "-", "x", "[", "]", "r"]))
        text = "".join(chars)
    return text


def names(rng, n):
    return ",".join(rng.choice(ONE) for _ in range(n))


def clifford_size(rng):
    return rng.choice([0] + SIZES) if rng.random() < 0.3 else rng.randrange(1, 10)


def outputs(cs, kind):
    paulis, signs = getattr(cs, kind + "_outputs")()
    return str(paulis) + " " + "".join("1" if s else "0" for s in signs)


def flow_cases():
    rng = random.Random(SEED + 2)
    c = Cases()
    for _ in range(350):
        a = flow_text(rng, size(rng))
        c.add(["flow", a], lambda: stim.Flow(a))
    for _ in range(200):
        n = size(rng)
        a, b = flow_text(rng, n), flow_text(rng, n if rng.random() < 0.8 else size(rng))
        c.add(["fmul", a, b], lambda: stim.Flow(a) * stim.Flow(b))
    for _ in range(100):
        a = flow_text(rng, rng.choice([1, 2]))
        b = a if rng.random() < 0.5 else flow_text(rng, rng.choice([1, 2]))
        c.add(["feq", a, b], lambda: stim.Flow(a) == stim.Flow(b))
    # All 24 * 24 products at once, and each gate by name.
    left = ",".join(a for a in ONE for _ in ONE)
    right = ",".join(b for _ in ONE for b in ONE)
    c.add(["cmul", left, right], lambda: stim.CliffordString(left) * stim.CliffordString(right))
    for gate in ONE:
        c.add(["cstr", gate], lambda: stim.CliffordString(gate))
    for _ in range(100):
        a, b = names(rng, clifford_size(rng)), names(rng, clifford_size(rng))
        c.add(["cmul", a, b], lambda: stim.CliffordString(a) * stim.CliffordString(b))
    for _ in range(100):
        a, b = names(rng, clifford_size(rng)), names(rng, clifford_size(rng))
        c.add(["cadd", a, b], lambda: stim.CliffordString(a) + stim.CliffordString(b))
    for _ in range(80):
        a = names(rng, clifford_size(rng))
        k = rng.choice([0, 1, 2, 3, 5, -1, -2, 12, 13, 1000001, -97268201])
        c.add(["cpow", a, str(k)], lambda: stim.CliffordString(a) ** k)
    for _ in range(60):
        a = names(rng, clifford_size(rng))
        k = rng.randrange(0, 5)
        c.add(["crep", a, str(k)], lambda: stim.CliffordString(a) * k)
    for _ in range(120):
        n = size(rng)
        lines = []
        for _ in range(rng.randrange(1, 8)):
            qubits = " ".join(str(rng.randrange(n)) for _ in range(rng.randrange(1, 5)))
            lines.append(rng.choice([f"{rng.choice(ONE)} {qubits}"] * 8 + ["TICK", f"QUBIT_COORDS(1) {n - 1}"]))
        if rng.random() < 0.05:
            lines.append(rng.choice(["CX 0 1", "M 0", "X_ERROR(0.1) 0"]))
        text = "\n".join(lines)
        c.add(["cfrom", text], lambda: stim.CliffordString(stim.Circuit(text)))
    for kind in ["x", "y", "z"]:
        for _ in range(40):
            a = names(rng, clifford_size(rng))
            c.add(["cout", a, kind], lambda: outputs(stim.CliffordString(a), kind))
    return c


SETS = {"pauli": pauli_cases, "tableau": tableau_cases, "flow": flow_cases}


def run_set(name, programs, work):
    cases = SETS[name]()
    assert len(cases.lines) >= 1000, f"only {len(cases.lines)} cases"
    text = "".join(line + "\n" for line in cases.lines)
    (work / f"{name}.in").write_text(text)
    (work / f"{name}.expected").write_text("".join(line + "\n" for line in cases.expected))
    ok = True
    for width, program in programs.items():
        if not program.exists():
            sys.exit(f"{program} is not built")
        said = subprocess.run([str(program), "width"], capture_output=True, text=True).stdout.strip()
        if said != str(width):
            sys.exit(f"{program} says its width is {said!r}, not {width}")
        done = subprocess.run([str(program), "stab"], input=text, capture_output=True, text=True)
        (work / f"{name}.{width}.out").write_text(done.stdout)
        got = done.stdout.split("\n")[:-1]
        wrong = [k for k in range(len(cases.lines)) if k >= len(got) or got[k] != cases.expected[k]]
        if done.returncode != 0 or wrong or len(got) != len(cases.lines):
            ok = False
            print(f"width {width}: exit {done.returncode}, {len(got)} answers, {len(wrong)} of "
                  f"{len(cases.lines)} differ {done.stderr[-300:]}")
            ops = collections.Counter(cases.lines[k].split("\t")[0] for k in wrong)
            print(f"  by operation: {dict(ops)}")
            for k in wrong[:3]:
                print(f"  case {k}: {cases.lines[k][:200]!r}")
                print(f"    Stim: {cases.expected[k][:200]!r}")
                print(f"    ours: {(got[k] if k < len(got) else 'no answer')[:200]!r}")
    ops = collections.Counter(line.split("\t")[0] for line in cases.lines)
    errors = cases.expected.count("error")
    print(f"{len(cases.lines)} cases ({errors} of them refused by Stim): {dict(ops)}")
    return ok


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("set", choices=[*SETS, "widths"])
    parser.add_argument("--work", type=pathlib.Path, required=True)
    for width in WIDTHS:
        parser.add_argument(f"--program{width}", type=pathlib.Path, required=True)
    args = parser.parse_args()
    assert stim.__version__ == "1.16.0", stim.__version__
    if args.set == "widths":
        for name in SETS:
            outputs_by_width = []
            for width in WIDTHS:
                path = args.work / f"{name}.{width}.out"
                if not path.exists() or not path.read_bytes():
                    sys.exit(f"no output of set {name} at width {width}")
                outputs_by_width.append(path.read_bytes())
            if len(set(outputs_by_width)) != 1:
                sys.exit(f"set {name}: the output differs between widths")
            print(f"{name}: {len(outputs_by_width[0])} bytes, the same at 64, 128 and 256 bits")
        return
    programs = {width: getattr(args, f"program{width}") for width in WIDTHS}
    if not run_set(args.set, programs, args.work):
        sys.exit(1)


main()
