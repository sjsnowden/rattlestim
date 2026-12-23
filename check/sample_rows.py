# Part of RattleStim. Apache License 2.0; see LICENSE and NOTICE.
"""Rows 3 to 8 of check_sample.sh. The expected answers are Stim 1.16.0's.

    reference   the reference sample is Stim's: the 120 circuits and RANDOM_REFERENCE random ones
    determined  on circuits whose every measurement is determined, `sample` gives Stim's bits
    formats     for fixed bits, every result format is byte for byte Stim's
    laws        random measurements have Stim's law
    widths      `sample` gives the same bytes at 64, 128 and 256 bits (rule D1)
    flows       FLOW_PRODUCTS products of flows that Stim accepts agree

`rattlestim reference_sample` is a command of ours; Stim has none.
"""
import argparse
import pathlib
import random
import subprocess
import sys

import numpy as np
import stim

WIDTHS = (64, 128, 256)
SEED = 20261222
CASE_COUNT = 120

RANDOM_REFERENCE = 600
RANDOM_DETERMINED = 400
RANDOM_SMALL = 300
FLOW_PRODUCTS = 1000

# Row 4. Each circuit is sampled this often by each program, and a rate passes if the two differ by at
# most SIGMAS standard deviations of the difference of two such rates (at the pooled rate), plus SLACK shots.
LAW_SHOTS = 100000
SIGMAS = 6.0
SLACK = 3
# The single-shot path (the tableau simulator) is held to the same law: a small circuit is repeated this often inside
# one shot, each repetition starting with a reset of its qubits.
ONE_SHOT_REPS = 20000

# Row 6: the shot counts.
WIDTH_SHOTS = (1, 63, 64, 65, 1000, 1024, 1025, 100000)
WIDTH_SHOTS_01 = 1025
WIDTH_SEED = 99


def run(program, arguments, stdin=None):
    command = ["prlimit", "--as=8000000000", "timeout", "600", str(program), *arguments]
    done = subprocess.run(command, input=stdin, capture_output=True)
    if done.returncode != 0:
        raise RuntimeError(f"exit {done.returncode}: {done.stderr.decode(errors='replace')[-400:]}")
    return done.stdout


def stim_main(arguments, work):
    out = work / "stim.out"
    out.unlink(missing_ok=True)
    code = stim.main(command_line_args=[*arguments, "--out", str(out)])
    if code != 0:
        raise RuntimeError(f"stim exit {code}")
    return out.read_bytes()


def cases(directory):
    found = sorted(p for p in directory.iterdir() if (p / "circuit.stim").is_file())
    if len(found) != CASE_COUNT:
        sys.exit(f"{len(found)} cases under {directory}, not {CASE_COUNT}")
    return [p / "circuit.stim" for p in found]


# Random circuits.

ONE = sorted(n for n, d in stim.gate_data().items() if d.is_unitary and d.is_single_qubit_gate)
TWO = sorted(n for n, d in stim.gate_data().items() if d.is_unitary and d.is_two_qubit_gate)
MEASURE_ONE = ["M", "MX", "MY", "MR", "MRX", "MRY"]
RESETS = ["R", "RX", "RY"]
MEASURE_PAIR = ["MXX", "MYY", "MZZ"]


def pairs(rng, n, count):
    out = []
    for _ in range(count):
        out += rng.sample(range(n), 2)
    return out


def join(values):
    return " ".join(map(str, values))


def product(rng, qubits, invert=True):
    return "*".join(f"{'!' if invert and rng.random() < 0.2 else ''}{rng.choice('XYZ')}{q}" for q in qubits)


class Builder:
    """Lines of a random circuit, counting the measurement results so that lookbacks are always in range."""

    def __init__(self, rng, n):
        self.rng = rng
        self.n = n
        self.results = 0

    def q(self):
        return self.rng.randrange(self.n)

    def qubits(self, most=4):
        return [self.q() for _ in range(self.rng.randrange(1, most))]

    def rec(self, reach):
        return f"rec[-{self.rng.randrange(1, min(reach, 12) + 1)}]"

    def noise_arg(self, noisy):
        if not noisy or self.rng.random() < 0.6:
            return ""
        return f"({self.rng.choice([0, 0.001, 0.1, 0.5, 0.9, 1])})"

    def line(self, noisy=True, reach=None):
        """One instruction. `reach` is how many results may be looked back at."""
        rng = self.rng
        n = self.n
        reach = self.results if reach is None else reach
        kind = rng.choice(["one"] * 8 + ["two"] * 8 + ["measure"] * 4 + ["reset"] * 2 + ["mpp", "mpp", "pair", "spp",
                          "mpad", "feedback", "feedback", "noise", "noise", "noise", "annotation", "herald"])
        if n < 2 and kind in ("two", "pair"):
            kind = "one"
        if kind == "one":
            return f"{rng.choice(ONE)} {join(self.qubits())}"
        if kind == "two":
            return f"{rng.choice(TWO)} {join(pairs(rng, n, rng.randrange(1, 4)))}"
        if kind == "measure":
            qs = self.qubits()
            self.results += len(qs)
            targets = [f"{'!' if rng.random() < 0.2 else ''}{q}" for q in qs]
            return f"{rng.choice(MEASURE_ONE)}{self.noise_arg(noisy)} {join(targets)}"
        if kind == "reset":
            return f"{rng.choice(RESETS)} {join(self.qubits())}"
        if kind == "pair":
            ps = pairs(rng, n, rng.randrange(1, 4))
            self.results += len(ps) // 2
            targets = [f"{'!' if rng.random() < 0.15 else ''}{q}" for q in ps]
            return f"{rng.choice(MEASURE_PAIR)}{self.noise_arg(noisy)} {join(targets)}"
        if kind in ("mpp", "spp"):
            groups = [product(rng, rng.sample(range(n), rng.randrange(1, min(n, 4) + 1)))
                      for _ in range(rng.randrange(1, 4))]
            if rng.random() < 0.05:
                groups.append(f"X{self.q()}*X0*X0*X{self.q()}" if n > 1 else "Z0*Z0")
                if not hermitian(groups[-1]):
                    groups.pop()
            if kind == "mpp":
                self.results += len(groups)
                return f"MPP{self.noise_arg(noisy)} {join(groups)}"
            return f"{rng.choice(['SPP', 'SPP_DAG'])} {join(groups)}"
        if kind == "mpad":
            bits = [rng.randrange(2) for _ in range(rng.randrange(1, 4))]
            self.results += len(bits)
            return f"MPAD{self.noise_arg(noisy)} {join(bits)}"
        if kind == "feedback":
            if reach == 0 or rng.random() < 0.15:
                bit = f"sweep[{rng.randrange(3)}]"
            else:
                bit = self.rec(reach)
            q = self.q()
            return rng.choice([f"CX {bit} {q}", f"CY {bit} {q}", f"CZ {bit} {q}", f"CZ {q} {bit}",
                               f"XCZ {q} {bit}", f"YCZ {q} {bit}"])
        if kind == "herald":
            qs = self.qubits()
            self.results += len(qs)
            if rng.random() < 0.5:
                return f"HERALDED_ERASE({rng.choice([0, 0.1, 1])}) {join(qs)}"
            return f"HERALDED_PAULI_CHANNEL_1(0.1,0.2,0.1,0.3) {join(qs)}"
        if kind == "noise":
            if not noisy:
                return "TICK"
            two = join(pairs(rng, n, 1)) if n > 1 else None
            options = [f"X_ERROR(0.2) {join(self.qubits())}", f"Y_ERROR(1) {self.q()}", f"Z_ERROR(0.01) {self.q()}",
                       f"DEPOLARIZE1(0.2) {join(self.qubits())}", f"PAULI_CHANNEL_1(0.1,0.2,0.05) {self.q()}",
                       f"E(0.3) X{self.q()}", f"ELSE_CORRELATED_ERROR(0.5) Z{self.q()}", f"I_ERROR(0.1) {self.q()}",
                       f"I {self.q()}"]
            if two:
                options += [f"DEPOLARIZE2(0.2) {two}", f"II_ERROR(0.1) {two}", f"II {two}",
                            "PAULI_CHANNEL_2(0.01,0.02,0,0.3,0,0,0,0,0,0,0,0,0,0,0.001) " + two]
            return rng.choice(options)
        annotations = ["TICK", f"QUBIT_COORDS(1, 2) {self.q()}", "SHIFT_COORDS(0, 1)",
                       f"OBSERVABLE_INCLUDE(0) Z{self.q()}"]
        if reach:
            annotations += [f"DETECTOR {self.rec(reach)}", f"OBSERVABLE_INCLUDE(1) {self.rec(reach)}"]
        return rng.choice(annotations)

    def block(self, depth, noisy):
        """A REPEAT block. Its lookbacks reach only what is there on the first iteration."""
        rng = self.rng
        before = self.results
        lines = []
        for _ in range(rng.randrange(1, 6)):
            if depth < 2 and rng.random() < 0.15:
                lines.append(self.block(depth + 1, noisy))
            else:
                lines.append(self.line(noisy))
        reps = rng.choice([1, 2, 5, 9, 10, 11, 17, 40]) if depth > 1 else rng.choice([2, 10, 25, 64, 130, 400])
        self.results = before + (self.results - before) * reps
        body = "\n".join("    " + l for chunk in lines for l in chunk.split("\n"))
        return f"REPEAT {reps} {{\n{body}\n}}"


def hermitian(group):
    try:
        stim.Circuit(f"MPP {group}").reference_sample()
        return True
    except ValueError:
        return False


def random_circuit(rng):
    n = rng.choice([1, 2, 2, 3, 3, 4, 5, 6, 8, 12] * 4 + [63, 65, 129, 257, 300])
    b = Builder(rng, n)
    lines = []
    for _ in range(rng.randrange(1, 30)):
        if rng.random() < 0.08:
            lines.append(b.block(1, True))
        else:
            lines.append(b.line(True))
    return "\n".join(lines) + "\n"


def periodic_circuit(rng):
    """A long loop of few gates, the kind whose reference sample folds."""
    n = rng.choice([2, 3, 4, 6])
    b = Builder(rng, n)
    lines = [b.line(False) for _ in range(rng.randrange(0, 6))]
    body = []
    for _ in range(rng.randrange(2, 7)):
        body.append(rng.choice([f"X {b.q()}", f"H {b.q()}", f"M {b.q()}", f"MR {b.q()}", f"CX {join(pairs(rng, n, 1))}",
                                f"SWAP {join(pairs(rng, n, 1))}", f"S {b.q()}", f"MX {b.q()}"]))
    body.append(f"M {b.q()}")
    if rng.random() < 0.5:
        body.append(f"CX rec[-1] {b.q()}")
    reps = rng.choice([10, 37, 100, 1000, 4096])
    inner = "\n".join("    " + l for l in body)
    lines.append(f"REPEAT {reps} {{\n{inner}\n}}")
    lines.append(f"M {join(range(n))}")
    return "\n".join(lines) + "\n"


def determined_circuit(rng):
    """A circuit all of whose measurements are determined: stabilizers of a random Clifford state, measured as
    products, then the Clifford undone and measured."""
    n = rng.choice([1, 2, 3, 4, 5, 8, 12, 65, 130])
    b = Builder(rng, n)
    unitary = [f"I {n - 1}"]
    for _ in range(rng.randrange(1, 3 * n + 5)):
        if n > 1 and rng.random() < 0.55:
            unitary.append(f"{rng.choice(TWO)} {join(pairs(rng, n, 1))}")
        else:
            unitary.append(f"{rng.choice(ONE)} {b.q()}")
    u = stim.Circuit("\n".join(unitary))
    tableau = u.to_tableau()
    stabilizers = []
    for q in rng.sample(range(n), min(n, 6)):
        out = tableau.z_output(q)
        terms = [f"{'_XYZ'[out[k]]}{k}" for k in range(n) if out[k]]
        if out.sign == -1:
            terms[0] = "!" + terms[0]
        stabilizers.append("*".join(terms))
    lines = [str(u), f"MPP {join(stabilizers)}", f"MPP {join(stabilizers[::-1])}", str(u.inverse())]
    everything = join(range(n))
    tail = rng.choice([
        f"M {everything}", f"MR {everything}\nM {everything}", f"X {b.q()}\nM {everything}",
        f"X_ERROR(1) {everything}\nM {everything}", f"R {everything}\nH {everything}\nMX {everything}",
        f"RY {everything}\nMY {everything}\nMRY !{b.q()}", f"RX {everything}\nMRX {everything}\nMRX {everything}",
    ])
    lines.append(tail)
    if n > 1:
        a, c = rng.sample(range(n), 2)
        lines.append(rng.choice([
            f"RX {a} {c}\nMXX {a} !{c}", f"R {a} {c}\nMZZ {a} {c} {a} {c}", f"RY {a} {c}\nMYY {a} {c}",
            f"R {a} {c}\nH {a}\nCX {a} {c}\nMXX {a} {c}\nMYY {a} {c}\nMZZ {a} {c}\nSPP X{a}*X{c}\nCX {a} {c}\nH {a}\nM {a} {c}",
            f"R {a} {c}\nX {a}\nM {a}\nCX rec[-1] {c}\nM {c}\nCZ rec[-1] {a}\nCY rec[-1] {a}\nM {a}",
        ]))
    lines.append(f"R {everything}\nMPAD 0 1 1\nHERALDED_ERASE(0) 0\nMPP X0*X0")
    if rng.random() < 0.4:
        reps = rng.choice([2, 10, 100, 500])
        lines.append(f"REPEAT {reps} {{\n    X 0\n    M 0\n    CX rec[-1] 0\n    M 0\n    X 0\n    MR 0\n}}")
    return "\n".join(lines) + "\n"


def names_used(circuit, into):
    for inst in circuit:
        if isinstance(inst, stim.CircuitRepeatBlock):
            into.add("REPEAT")
            names_used(inst.body_copy(), into)
        else:
            into.add(inst.name)


def bit_line(bits):
    return "".join("1" if b else "0" for b in bits).encode() + b"\n"


def reference(args):
    rng = random.Random(SEED)
    circuits = [(str(p), p.read_text()) for p in cases(args.cases)]
    circuits += [(f"random {k}", random_circuit(rng)) for k in range(RANDOM_REFERENCE - 150)]
    circuits += [(f"periodic {k}", periodic_circuit(rng)) for k in range(150)]
    used = set()
    total = 0
    wrong = []
    for name, text in circuits:
        circuit = stim.Circuit(text)
        names_used(circuit, used)
        want = bit_line(circuit.reference_sample())
        total += len(want) - 1
        path = args.work / "circuit.stim"
        path.write_text(text)
        for width, program in args.programs.items():
            for extra in ([], ["--skip_loop_folding"]):
                try:
                    got = run(program, ["reference_sample", "--in", str(path), *extra])
                except RuntimeError as error:
                    got = str(error).encode()
                if got != want:
                    wrong.append((name, width, extra))
                    (args.work / f"wrong_reference_{len(wrong)}.stim").write_text(text)
            if len(wrong) > 5:
                break
        if len(wrong) > 5:
            break
    missing = set(stim.gate_data()) - used
    if missing:
        wrong.append(("gates never reached", sorted(missing)))
    print(f"{len(circuits)} circuits, {total} reference bits, {len(used)} instruction names, folded and unfolded, "
          f"at {len(args.programs)} widths")
    return wrong


def determined(args):
    rng = random.Random(SEED + 1)
    wrong = []
    count = 0
    k = 0
    path = args.work / "circuit.stim"
    while count < RANDOM_DETERMINED:
        text = determined_circuit(rng)
        k += 1
        circuit = stim.Circuit(text)
        # The generator's own guard: no bit varies over 256 of Stim's shots. (Stim's count_determined_measurements
        # refuses MPAD and HERALDED_ERASE, and does not count MPP X0*X0.)
        many = circuit.compile_sampler(seed=k).sample(256)
        if (many != many[0]).any():
            sys.exit(f"circuit {k} of the generator is not determined")
        count += 1
        path.write_text(text)
        shots = [1, rng.choice([2, 64, 100])] + ([1025] if count % 20 == 0 else [])
        sample = circuit.compile_sampler(seed=k).sample(2)
        assert (sample[0] == sample[1]).all()
        for s in shots:
            want = bit_line(sample[0]) * s
            for extra in ([], ["--skip_loop_folding"]) if s > 1 else ([],):
                try:
                    got = run(args.programs[256], ["sample", "--shots", str(s), "--seed", str(k), "--in", str(path), *extra])
                except RuntimeError as error:
                    got = str(error).encode()
                if got != want:
                    wrong.append((k, s, extra))
                    (args.work / f"wrong_determined_{len(wrong)}.stim").write_text(text)
        if len(wrong) > 5:
            break
    print(f"{count} circuits with every measurement determined")
    return wrong


def mpad(bits):
    return "MPAD " + join(int(b) for b in bits) + "\n" if bits else "TICK\n"


def formats(args):
    rng = random.Random(SEED + 2)
    lists = [[], [0], [1], [1, 0, 1, 1, 0, 0, 1], [1] * 8, [0] * 9, [1] * 64, [0] * 64 + [1], [0] * 254 + [1],
             [0] * 255 + [1], [0] * 256 + [1], [0] * 1000, [1] + [0] * 600 + [1, 0, 0], [0] * 509 + [1, 1]]
    lists += [[rng.random() < p for _ in range(rng.choice([3, 8, 15, 17, 100, 255, 256, 257, 700]))]
              for p in (0.5, 0.01, 0.99, 0.2) for _ in range(4)]
    wrong = []
    compared = 0
    path = args.work / "circuit.stim"
    for k, bits in enumerate(lists):
        path.write_text(mpad(bits))
        for fmt in ["01", "b8", "r8", "hits", "dets", "ptb64"]:
            for shots in ([64, 128, 1088] if fmt == "ptb64" else [1, 2, 65, 1025]):
                for extra in ([], ["--skip_reference_sample"]):
                    if extra and (fmt == "ptb64" and shots == 1):
                        continue
                    arguments = ["sample", "--shots", str(shots), "--out_format", fmt, "--in", str(path), *extra]
                    want = stim_main(arguments, args.work)
                    for width, program in args.programs.items():
                        try:
                            got = run(program, arguments)
                        except RuntimeError as error:
                            got = str(error).encode()
                        compared += 1
                        if got != want:
                            wrong.append((k, fmt, shots, extra, width, got[:40], want[:40]))
                    if len(wrong) > 5:
                        return wrong
        # --out writes the same bytes to a file.
        out = args.work / "ours.out"
        out.unlink(missing_ok=True)
        arguments = ["sample", "--shots", "3", "--out_format", "dets", "--in", str(path)]
        run(args.programs[256], [*arguments, "--out", str(out)])
        if not out.exists() or out.read_bytes() != stim_main(arguments, args.work):
            wrong.append((k, "--out"))
    # ptb64 takes only multiples of 64 shots, and not the single-shot path: both programs refuse.
    path.write_text(mpad([1]))
    for shots in [1, 63]:
        try:
            run(args.programs[256], ["sample", "--shots", str(shots), "--out_format", "ptb64", "--in", str(path)])
            wrong.append(("ptb64 not refused", shots))
        except RuntimeError as error:
            if "exit 1:" not in str(error):
                wrong.append(("ptb64 crashed", shots, str(error)))
    print(f"{len(lists)} lists of bits, {compared} outputs compared byte for byte")
    return wrong


def parities(circuit):
    """The measurement indices of each detector."""
    count = 0
    sets = []
    for inst in circuit.flattened():
        if inst.name == "DETECTOR":
            sets.append([count + t.value for t in inst.targets_copy()])
        count += inst.num_measurements
    return sets


def table(program, path, shots, seed, m):
    data = run(program, ["sample", "--shots", str(shots), "--seed", str(seed), "--out_format", "b8", "--in", str(path)])
    stride = (m + 7) // 8
    if len(data) != stride * shots:
        raise RuntimeError(f"{len(data)} bytes, not {stride * shots}")
    raw = np.frombuffer(data, dtype=np.uint8).reshape(shots, stride)
    return np.unpackbits(raw, axis=1, bitorder="little")[:, :m].astype(bool)


class Law:
    def __init__(self):
        self.compared = 0
        self.largest = 0.0
        self.wrong = []

    def compare(self, name, ours, theirs, shots):
        """Vectors of counts out of `shots` each."""
        ours = np.asarray(ours, dtype=float)
        theirs = np.asarray(theirs, dtype=float)
        pooled = (ours + theirs) / (2 * shots)
        sigma = np.sqrt(2 * shots * pooled * (1 - pooled))
        diff = np.abs(ours - theirs)
        over = np.nonzero(diff > SIGMAS * sigma + SLACK)[0]
        self.compared += len(ours)
        if len(ours):
            z = np.where(sigma > 0, diff / np.maximum(sigma, 1e-300), 0)
            self.largest = max(self.largest, float(z.max()))
        if len(over):
            k = int(over[0])
            self.wrong.append((name, f"{len(over)} rates off, the first at {k}: {ours[k]} and {theirs[k]} of {shots}"))


def rates_of(sample, sets):
    out = list(sample.sum(axis=0))
    for s in sets:
        out.append(np.logical_xor.reduce(sample[:, s], axis=1).sum() if s else 0)
    return out


def histogram(sample):
    m = sample.shape[1]
    values = sample.astype(np.int64) @ (1 << np.arange(m, dtype=np.int64))
    return np.bincount(values, minlength=1 << m)


def small_circuit(rng):
    """At most 6 measurements, correlated: entangling gates, noise, products and feedback."""
    n = rng.choice([1, 2, 2, 3, 3, 4])
    b = Builder(rng, n)
    lines = []
    for _ in range(rng.randrange(3, 14)):
        line = b.line(True)
        if b.results > 6:
            break
        lines.append(line)
    measured = min(b.results, 6)
    # Lines past the sixth result were not kept, so count again.
    measured = stim.Circuit("\n".join(lines)).num_measurements
    if measured < 6:
        targets = rng.sample(range(n), min(n, 6 - measured))
        lines.append(f"{rng.choice(['M', 'MX', 'MY'])} {join(targets)}")
    return n, "\n".join(lines) + "\n"


def laws(args):
    law = Law()
    program = args.programs[256]
    path = args.work / "circuit.stim"
    for k, case in enumerate(cases(args.cases)):
        circuit = stim.Circuit(case.read_text())
        m = circuit.num_measurements
        sets = parities(circuit)
        theirs = circuit.compile_sampler(seed=1000 + k).sample(LAW_SHOTS)
        ours = table(program, case, LAW_SHOTS, 5000 + k, m)
        law.compare(str(case), rates_of(ours, sets), rates_of(theirs, sets), LAW_SHOTS)
        if len(law.wrong) > 5:
            return law.wrong
    rates = law.compared
    print(f"{CASE_COUNT} circuits, {rates} rates of measurements and detectors, {LAW_SHOTS} shots each")

    rng = random.Random(SEED + 3)
    count = 0
    single = 0
    while count < RANDOM_SMALL:
        n, text = small_circuit(rng)
        circuit = stim.Circuit(text)
        m = circuit.num_measurements
        if not 1 <= m <= 6:
            continue
        count += 1
        path.write_text(text)
        theirs = histogram(circuit.compile_sampler(seed=2000 + count).sample(LAW_SHOTS))
        ours = histogram(table(program, path, LAW_SHOTS, 7000 + count, m))
        before = len(law.wrong)
        law.compare(f"small {count}", ours, theirs, LAW_SHOTS)
        if len(law.wrong) > before:
            (args.work / f"wrong_law_{len(law.wrong)}.stim").write_text(text)
        # The single-shot path: the tableau simulator collapses at random.
        if count % 3 == 0 and "sweep" not in text:
            body = f"R {join(range(n))}\n" + text
            repeated = f"REPEAT {ONE_SHOT_REPS} {{\n{body}}}\n"
            path.write_text(repeated)
            out = run(program, ["sample", "--shots", "1", "--seed", str(count), "--in", str(path)]).strip()
            bits = np.frombuffer(out, dtype=np.uint8) == ord("1")
            if len(bits) != m * ONE_SHOT_REPS:
                law.wrong.append((f"one shot {count}", f"{len(bits)} bits"))
            else:
                theirs = histogram(circuit.compile_sampler(seed=3000 + count).sample(ONE_SHOT_REPS))
                before = len(law.wrong)
                law.compare(f"one shot {count}", histogram(bits.reshape(ONE_SHOT_REPS, m)), theirs, ONE_SHOT_REPS)
                if len(law.wrong) > before:
                    (args.work / f"wrong_law_{len(law.wrong)}.stim").write_text(repeated)
                single += 1
        if len(law.wrong) > 5:
            return law.wrong
    print(f"{count} small circuits, {law.compared - rates} outcome frequencies of their joint distributions, "
          f"{single} of them also on the single-shot path; bound {SIGMAS} sigma + {SLACK}, "
          f"largest gap {law.largest:.2f} sigma")
    return law.wrong


# 300 measurements, so that rows of the tables are padded differently at each width; noise of every method.
_MANY = join(range(300))
EXTRA = {
    "many qubits": f"H {_MANY}\nM(0.001) {_MANY}\nMX {_MANY}\nMY {_MANY}\nMR {_MANY}\n",
    "measurement noise": "R 0 1 2\nM(0.1) 0 1 2\nM(0.3) 0 1\nMX(0.02) 2\nM(0.5) 0 1 2\nM(0.7) 0 1\nM(1) 2\n",
    "channels": "E(0.2) X0 X1\nELSE_CORRELATED_ERROR(0.6) Y2\nPAULI_CHANNEL_1(0.1,0.2,0.05) 0 1\n"
    "HERALDED_ERASE(0.3) 0 1 2\nHERALDED_PAULI_CHANNEL_1(0.1,0.1,0.1,0.1) 0 1\nM 0 1 2 3\n",
    "products and feedback": "R 0 1 2 3\nREPEAT 30 {\n    DEPOLARIZE1(0.3) 0 1\n    DEPOLARIZE2(0.2) 0 1 2 3\n"
    "    Y_ERROR(0.6) 2\n    MPP(0.05) X0*X1 Z2*Z3\n    SPP X1*Y2\n    MXX(0.5) 0 2\n    MR 3\n"
    "    CX rec[-1] 0\n    CZ rec[-2] 1\n    MPAD(0.1) 0 1\n}\nMYY 0 1 1 2\nMZZ 3 0\n",
}


def widths(args):
    paths = cases(args.cases)
    for name, text in EXTRA.items():
        path = args.work / f"extra_{name.replace(' ', '_')}.stim"
        path.write_text(text)
        paths.append(path)
    wrong = []
    compared = 0
    total = 0
    for path in paths:
        for shots in WIDTH_SHOTS:
            for fmt in ["b8", "01"] if shots <= WIDTH_SHOTS_01 else ["b8"]:
                arguments = ["sample", "--shots", str(shots), "--seed", str(WIDTH_SEED), "--out_format", fmt,
                             "--in", str(path)]
                outputs = {w: run(p, arguments) for w, p in args.programs.items()}
                compared += 1
                total += len(outputs[256])
                if not outputs[256] or any(o != outputs[256] for o in outputs.values()):
                    wrong.append((str(path), shots, fmt))
            if len(wrong) > 5:
                return wrong
    print(f"{compared} outputs of {len(paths)} circuits, {total} bytes each width, the same at 64, 128 and 256 bits")
    return wrong


def pauli_text(rng, n, prefix):
    density = rng.choice([0.05, 0.5, 1.0])
    body = "".join(rng.choice("XYZ") if rng.random() < density else rng.choice("_I") for _ in range(n))
    return rng.choice(prefix) + body


def flow_side(rng, n):
    if rng.random() < 0.15:
        return rng.choice(["1", "-1", "+1"])
    if rng.random() < 0.3:
        terms = [f"{rng.choice('XYZ')}{rng.randrange(n)}" for _ in range(rng.randrange(1, 8))]
        return rng.choice(["", "+", "-", "i", "-i"]) + "*".join(terms)
    return pauli_text(rng, n, ("", "-", "i", "-i"))


def flow_text(rng, n):
    terms = []
    if rng.random() < 0.8:
        terms.append(flow_side(rng, n))
    for _ in range(rng.choice([0, 0, 1, 2, 3, 5])):
        terms.append(rng.choice([f"rec[{rng.randrange(-5, 6)}]", f"obs[{rng.randrange(0, 4)}]"]))
    return f"{flow_side(rng, n)} -> {' xor '.join(terms or ['1'])}"


def flows(args):
    rng = random.Random(SEED + 4)
    lines = []
    expected = []
    tried = 0
    while len(lines) < FLOW_PRODUCTS:
        n = rng.choice([1, 1, 2, 2, 3, 4, 5, 8, 63, 64, 65, 129, 257])
        a, b = flow_text(rng, n), flow_text(rng, n)
        tried += 1
        try:
            want = str(stim.Flow(a) * stim.Flow(b))
        except ValueError:
            continue
        lines.append(f"fmul\t{a}\t{b}\n")
        expected.append(want)
    wrong = []
    for width, program in args.programs.items():
        got = run(program, ["stab"], "".join(lines).encode()).decode().split("\n")[:-1]
        bad = [k for k in range(len(lines)) if k >= len(got) or got[k] != expected[k]]
        if bad or len(got) != len(lines):
            wrong.append((width, len(bad), lines[bad[0]] if bad else None))
    print(f"{len(lines)} products Stim accepts, out of {tried} tried, at {len(args.programs)} widths")
    return wrong


ROWS = {"reference": reference, "determined": determined, "formats": formats, "laws": laws, "widths": widths,
        "flows": flows}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("row", choices=ROWS)
    parser.add_argument("--cases", type=pathlib.Path, required=True)
    parser.add_argument("--work", type=pathlib.Path, required=True)
    for width in WIDTHS:
        parser.add_argument(f"--program{width}", type=pathlib.Path, required=True)
    args = parser.parse_args()
    assert stim.__version__ == "1.16.0", stim.__version__
    args.work.mkdir(parents=True, exist_ok=True)
    args.programs = {width: getattr(args, f"program{width}") for width in WIDTHS}
    for width, program in args.programs.items():
        if not program.exists():
            sys.exit(f"{program} is not built")
        said = run(program, ["width"]).decode().strip()
        if said != str(width):
            sys.exit(f"{program} says its width is {said!r}, not {width}")
    wrong = ROWS[args.row](args)
    for item in wrong[:6]:
        print("differs:", item)
    sys.exit(bool(wrong))


main()
