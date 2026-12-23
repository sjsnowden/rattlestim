# Part of RattleStim. Apache License 2.0; see LICENSE and NOTICE.
"""Rows 2 to 6 of check_fast.sh.

    draw      the drawing alone: each place's rate, the gaps between hits, pairs of places
    samplers  `sample_dem`, `detect` and `sample` of the fast build have Stim's statistics
    bytes     the same bytes at 64, 128 and 256 bits, and for a batch drawn alone or among others
    noise     noise as a function: flat, a table (by qubit and round), a spread, idle time, refusals
    speed     the fast build against the default one

Every statistical bound is SIGMAS standard deviations (see each test); the seeds are fixed, so a row is repeatable.
`--quick` draws fewer shots, for the mutants.
"""
import argparse
import itertools
import os
import pathlib
import random
import subprocess
import sys
import tempfile
import time

import numpy as np
import stim

CAP = ["prlimit", "--as=8000000000", "timeout", "600"]
BATCH = 1024
SIGMAS = 5.5

wrong = []


def bad(message):
    wrong.append(message)
    if len(wrong) <= 20:
        print("WRONG", message)


def run(command, stdin_text=None, expect=0):
    done = subprocess.run(CAP + [str(c) for c in command], capture_output=True, input=stdin_text)
    if expect is not None and done.returncode != expect:
        raise RuntimeError(f"{command} exited {done.returncode}: {done.stderr[-600:]!r}")
    return done


def z_score(count, trials, p):
    """Standard deviations of `count` from its expectation; exact where the rate is 0 or 1."""
    mean = trials * p
    if p <= 0.0 or p >= 1.0:
        return 0.0 if count == mean else 1e9
    sd = max((trials * p * (1 - p)) ** 0.5, 1.0)
    return (count - mean) / sd


def expect_rate(name, count, trials, p, sigmas=SIGMAS):
    z = z_score(count, trials, p)
    # Rare events: the normal bound is too tight for a mean of a few, so some slack in counts.
    if abs(z) > sigmas and abs(count - trials * p) > 8:
        bad(f"{name}: {count} of {trials}, expected {trials * p:.1f} (z = {z:.1f})")


def expect_chi(name, statistic, cells):
    z = (statistic - cells) / (2 * cells) ** 0.5
    if z > 6.0:
        bad(f"{name}: chi-square {statistic:.1f} on {cells} cells (z = {z:.1f})")


# Row "draw".

def rate_places(rng):
    """(rate, count) runs, each run one instruction in the order a simulator meets them."""
    runs = []
    for _ in range(100):
        runs.append((0.001, rng.randint(1, 4)))
    # Unequal rates within one factor of two, which only the second half of clause 4 can draw rightly.
    for _ in range(60):
        runs.append((rng.uniform(1 / 64, 1 / 32), rng.randint(1, 3)))
        runs.append((rng.uniform(1 / 4, 1 / 2), 1))
    # Spread over six orders of magnitude.
    for _ in range(150):
        runs.append((10 ** rng.uniform(-6.3, -0.31), rng.randint(1, 3)))
    for p in [0.0, 1.0, 0.4999999, 0.5, 0.75, 0.999, 1e-9, 0.0, 1.0]:
        runs.append((p, 3))
    rng.shuffle(runs)
    return runs


def draw(args, mode, seed, first, count, runs):
    path = args.work / "rates"
    path.write_text("".join(f"{p!r} {n}\n" for p, n in runs))
    done = run([args.draw, mode, seed, first, count, path])
    places = sum(n for _, n in runs)
    data = np.frombuffer(done.stdout, dtype=np.uint8)
    assert data.size == count * places * BATCH // 8, (data.size, count, places)
    # batch, place, byte -> place, shot
    data = data.reshape(count, places, BATCH // 8).transpose(1, 0, 2).reshape(places, count * BATCH // 8)
    return data


def row_draw(args):
    batches = 300 if args.quick else 1500
    runs = rate_places(random.Random(7))
    rates = np.array([p for p, n in runs for _ in range(n)])
    places = len(rates)
    shots = batches * BATCH
    for mode in ["list", "stream"]:
        packed = draw(args, mode, 12345, 0, batches, runs)
        bits = np.unpackbits(packed, axis=1, bitorder="little").astype(bool)
        counts = bits.sum(axis=1)

        # Each place's rate, and all of them together.
        squares, cells = 0.0, 0
        for i in range(places):
            expect_rate(f"{mode} place {i} (p = {rates[i]:g})", int(counts[i]), shots, rates[i])
            if 0 < rates[i] < 1 and shots * rates[i] >= 10:
                squares += z_score(int(counts[i]), shots, rates[i]) ** 2
                cells += 1
        expect_chi(f"{mode} all rates", squares, cells)

        # The gaps between a place's hits, pooled over places of like rate. Gap g has probability p (1-p)^g.
        for low, high in [(5e-4, 2e-3), (1 / 64, 1 / 32), (1 / 4, 1 / 2), (0.49, 0.5000001), (2e-3, 1 / 64)]:
            chosen = [i for i in range(places) if low <= rates[i] < high]
            typical = float(np.median(rates[chosen]))
            edges = [0]
            for target in np.linspace(0.1, 0.9, 9):
                edge = int(np.ceil(np.log(1 - target) / np.log(1 - typical)))
                if edge > edges[-1]:
                    edges.append(edge)
            observed = np.zeros(len(edges))
            expected = np.zeros(len(edges))
            for i in chosen:
                at = np.flatnonzero(bits[i])
                if len(at) < 2:
                    continue
                gaps = np.diff(at) - 1
                observed += np.histogram(gaps, bins=edges + [shots + 1])[0]
                survival = np.append((1 - rates[i]) ** np.array(edges, dtype=float), 0.0)
                expected += len(gaps) * -np.diff(survival)
            keep = expected >= 20
            expect_chi(f"{mode} gaps at rates {low:g} to {high:g}",
                       float(((observed[keep] - expected[keep]) ** 2 / expected[keep]).sum()), int(keep.sum()) - 1)

        # Pairs: two places in one shot, a place and its neighbour, a place with itself later, also a batch later.
        live = [i for i in range(places) if 0.005 <= rates[i] < 0.999]
        picker = random.Random(11)
        pairs = [tuple(picker.sample(live, 2)) for _ in range(600)]
        pairs += [(i, i + 1) for i in range(places - 1) if rates[i] > 0.005 and rates[i + 1] > 0.005]
        for i, j in pairs:
            expect_rate(f"{mode} places {i} and {j} together", int((bits[i] & bits[j]).sum()), shots,
                        rates[i] * rates[j])
        for i in live:
            for lag in [1, 64, BATCH, 2 * BATCH]:
                expect_rate(f"{mode} place {i} at shots {lag} apart", int((bits[i, :-lag] & bits[i, lag:]).sum()),
                            shots - lag, rates[i] ** 2)
        for i, j in pairs[:400]:
            expect_rate(f"{mode} places {i} and {j} a batch apart", int((bits[i, :-BATCH] & bits[j, BATCH:]).sum()),
                        shots - BATCH, rates[i] * rates[j])

        # Each batch against the next, over all places: one repeated batch is lost in the sums above.
        both = (bits[:, :-BATCH] & bits[:, BATCH:]).sum(axis=0, dtype=np.int64).reshape(batches - 1, BATCH).sum(axis=1)
        mean = BATCH * float((rates ** 2).sum())
        spread = (BATCH * float((rates ** 2 * (1 - rates ** 2)).sum())) ** 0.5
        for k in np.flatnonzero(np.abs(both - mean) > 6 * spread):
            bad(f"{mode} batches {k} and {k + 1} share {both[k]} hits, expected {mean:.0f} +- {spread:.0f}")

        # The number of hits of a shot: its variance is that of independent places.
        per_shot = bits.sum(axis=0, dtype=np.int64)
        variance = float((rates * (1 - rates)).sum())
        fourth = float((rates * (1 - rates) * (1 - 6 * rates * (1 - rates))).sum()) + 3 * variance ** 2
        sd = ((fourth - variance ** 2) / shots) ** 0.5
        seen = float(((per_shot - rates.sum()) ** 2).mean())
        if abs(seen - variance) > 6 * sd:
            bad(f"{mode} variance of the hits of a shot: {seen:.3f}, expected {variance:.3f} +- {sd:.3f}")
        print(f"{mode}: {places} places, {shots} shots each, {int(counts.sum())} hits")
    # Rare places, too few hits each to judge alone: all of them together.
    for mode in ["list", "stream"]:
        for p in [3e-7, 1e-5]:
            packed = draw(args, mode, 54321, 0, 300, [(p, 4000)])
            expect_rate(f"{mode} 4000 places at {p:g}", int(np.unpackbits(packed).sum()), 4000 * 300 * BATCH, p)
    for p in [0.0, 1.0]:
        packed = draw(args, "list", 1, 0, 3, [(p, 5)])
        if not (packed == (0xFF if p else 0)).all():
            bad(f"rate {p} alone")


# Circuits and models.

def noisy_circuit(rng, qubits, layers, rate):
    """A random circuit using every kind of noise, every instruction with a rate of its own."""
    lines = ["R " + " ".join(map(str, range(qubits)))]
    measured = 0
    for _ in range(layers):
        order = list(range(qubits))
        rng.shuffle(order)
        a, b, c, d = order[:4]
        kind = rng.randrange(14)
        lines.append(f"{rng.choice(['H', 'S', 'SQRT_X', 'C_XYZ'])} {order[4 % qubits]}")
        lines.append(f"{rng.choice(['CX', 'CZ', 'SWAP', 'SQRT_XX'])} {a} {b}")
        p = rate()
        if kind == 0:
            lines.append(f"{rng.choice(['X_ERROR', 'Y_ERROR', 'Z_ERROR'])}({p}) {c} {d}")
        elif kind == 1:
            lines.append(f"DEPOLARIZE1({min(p, 0.7)}) {a} {c}")
        elif kind == 2:
            lines.append(f"DEPOLARIZE2({min(p, 0.9)}) {a} {b} {c} {d}")
        elif kind == 3:
            w = [rng.random() for _ in range(3)]
            lines.append(f"PAULI_CHANNEL_1({','.join(str(p * x / sum(w)) for x in w)}) {a} {d}")
        elif kind == 4:
            w = [rng.random() for _ in range(15)]
            lines.append(f"PAULI_CHANNEL_2({','.join(str(p * x / sum(w)) for x in w)}) {a} {b}")
        elif kind == 5:
            lines.append(f"E({p}) X{a} Z{b}")
            lines.append(f"ELSE_CORRELATED_ERROR({rate()}) Y{c}")
            lines.append(f"ELSE_CORRELATED_ERROR({rate()}) X{d} X{a}")
        elif kind == 6:
            lines.append(f"HERALDED_ERASE({p}) {a} {b}")
            measured += 2
        elif kind == 7:
            w = [rng.random() for _ in range(4)]
            lines.append(f"HERALDED_PAULI_CHANNEL_1({','.join(str(p * x / sum(w)) for x in w)}) {c}")
            measured += 1
        elif kind == 8:
            lines.append(f"{rng.choice(['M', 'MX', 'MY', 'MR', 'MRX', 'MRY'])}({p}) {a} {b}")
            measured += 2
        elif kind == 9:
            lines.append(f"{rng.choice(['MXX', 'MYY', 'MZZ'])}({p}) {a} {b} {c} {d}")
            measured += 2
        elif kind == 10:
            lines.append(f"MPP({p}) X{a}*Z{b}*Y{c} Z{d}")
            measured += 2
        elif kind == 11:
            lines.append(f"MPAD({p}) 0 1")
            measured += 2
        elif kind == 12 and measured:
            lines.append(f"CX rec[-1] {c}")
        else:
            lines.append(f"{rng.choice(['R', 'RX', 'RY'])} {a}")
    lines.append("M " + " ".join(map(str, range(qubits))))
    measured += qubits
    for k in range(min(measured, 24)):
        other = 1 + rng.randrange(measured)
        lines.append(f"DETECTOR rec[-{1 + k}] rec[-{other}]")
    lines.append("OBSERVABLE_INCLUDE(0) rec[-1]")
    return "\n".join(lines) + "\n"


def heterogeneous(seed, qubits=6, layers=60, low=1e-4, high=0.3):
    rng = random.Random(seed)
    return noisy_circuit(rng, qubits, layers, lambda: float(f"{10 ** rng.uniform(np.log10(low), np.log10(high)):.6g}"))


def model_text(seed, detectors, observables, errors, rate):
    rng = random.Random(seed)
    lines = []
    for _ in range(errors):
        targets = [f"D{rng.randrange(detectors)}" for _ in range(rng.randint(1, 3))]
        if rng.random() < 0.3:
            targets.append(f"L{rng.randrange(observables)}")
        lines.append(f"error({rate(rng)}) {' '.join(targets)}")
    lines.append(f"detector D{detectors - 1}")
    lines.append(f"logical_observable L{observables - 1}")
    return "\n".join(lines) + "\n"


def parse_model(text):
    """(probabilities, detector matrix, observable matrix) of the flattened model."""
    model = stim.DetectorErrorModel(text)
    errors = []
    for inst in model.flattened():
        if inst.type == "error":
            errors.append((inst.args_copy()[0], inst.targets_copy()))
    h = np.zeros((model.num_detectors, len(errors)), dtype=np.int64)
    o = np.zeros((model.num_observables, len(errors)), dtype=np.int64)
    for e, (_, targets) in enumerate(errors):
        for t in targets:
            if t.is_relative_detector_id():
                h[t.val, e] ^= 1
            elif t.is_logical_observable_id():
                o[t.val, e] ^= 1
    return np.array([p for p, _ in errors]), h, o


def read01(data, width):
    text = np.frombuffer(data, dtype=np.uint8)
    if width == 0:
        return np.zeros((text.size, 0), dtype=bool)
    assert text.size % (width + 1) == 0, (text.size, width)
    return text.reshape(-1, width + 1)[:, :width] == ord("1")


def sample_dem(args, program, text, shots, seed, want_errors=False):
    model = args.work / "model.dem"
    model.write_text(text)
    p, h, o = parse_model(text)
    command = [program, "sample_dem", "--in", model, "--shots", shots, "--seed", seed, "--obs_out", args.work / "obs",
               "--out", args.work / "det"]
    if want_errors:
        command += ["--err_out", args.work / "err"]
    run(command)
    det = read01((args.work / "det").read_bytes(), len(h))
    obs = read01((args.work / "obs").read_bytes(), len(o))
    err = read01((args.work / "err").read_bytes(), len(p)) if want_errors else None
    return det, obs, err


def circuit_shots(args, program, command, text, shots, seed, out_format="01"):
    circuit = args.work / "c.stim"
    circuit.write_text(text)
    extra = ["--append_observables"] if command == "detect" else []
    run([program, command, "--in", circuit, "--shots", shots, "--seed", seed, "--out", args.work / "shots",
         "--out_format", out_format, *extra])
    return (args.work / "shots").read_bytes()


def stim_shots(text, command, shots, seed):
    circuit = stim.Circuit(text)
    if command == "sample":
        return circuit.compile_sampler(seed=seed).sample(shots)
    det, obs = circuit.compile_detector_sampler(seed=seed).sample(shots, separate_observables=True)
    return np.concatenate([det, obs], axis=1)


def compare_rates(name, ours, theirs):
    """Every column's rate, in the first 1,024 shots and in the rest apart."""
    if ours.shape != theirs.shape:
        bad(f"{name}: shape {ours.shape} against {theirs.shape}")
        return
    for part, a, b in [("first", ours[:BATCH], theirs[:BATCH]), ("rest", ours[BATCH:], theirs[BATCH:])]:
        x, y, n = a.sum(axis=0), b.sum(axis=0), len(a)
        pooled = (x + y) / (2 * n)
        bound = 6.0 * np.sqrt(pooled * (1 - pooled) * 2 * n) + 4
        for k in np.flatnonzero(np.abs(x - y) > bound):
            bad(f"{name} column {k} ({part}): {x[k]} against Stim's {y[k]} of {n}")


def joint_counts(table):
    weights = 1 << np.arange(table.shape[1], dtype=np.int64)
    return np.bincount(table.astype(np.int64) @ weights, minlength=1 << table.shape[1])


def expect_joint(name, table, probabilities):
    counts = joint_counts(table)
    n = len(table)
    for k, p in enumerate(probabilities):
        expect_rate(f"{name} outcome {k:#x}", int(counts[k]), n, float(p))


def exact_model_law(p, matrix):
    """The probability of each outcome of `matrix @ errors` (mod 2), by taking the errors one at a time."""
    law = np.zeros(1 << len(matrix))
    law[0] = 1.0
    index = np.arange(len(law))
    for e in range(len(p)):
        flip = int(sum(1 << d for d in range(len(matrix)) if matrix[d, e]))
        law = law * (1 - p[e]) + law[index ^ flip] * p[e]
    return law


def cases(args):
    return sorted(p for p in args.cases.iterdir() if p.is_dir())


def case_text(directory):
    for name in ["circuit.stim", "noisy.stim"]:
        if (directory / name).exists():
            return (directory / name).read_text()
    return sorted(directory.glob("*.stim"))[0].read_text()


def row_samplers(args):
    shots = 30000 if args.quick else 100000
    fast = args.program256
    names = cases(args)
    if len(names) != 120:
        bad(f"{len(names)} cases, expected 120")
    for number, directory in enumerate(names[::10] if args.quick else names):
        text = case_text(directory)
        model = str(stim.Circuit(text).detector_error_model())
        # sample_dem: every error's, detector's and observable's rate, from the model itself.
        p, h, o = parse_model(model)
        det, obs, err = sample_dem(args, fast, model, shots, 100 + number, want_errors=True)
        for k in range(len(p)):
            expect_rate(f"{directory.name} sample_dem error {k}", int(err[:, k].sum()), shots, p[k])
        for what, table, matrix in [("detector", det, h), ("observable", obs, o)]:
            for k in range(len(matrix)):
                exact = (1 - np.prod(1 - 2 * p[matrix[k] == 1])) / 2
                expect_rate(f"{directory.name} sample_dem {what} {k}", int(table[:, k].sum()), shots, exact)
        # What it wrote is what its errors give.
        if not np.array_equal((err.astype(np.int64) @ h.T) % 2, det):
            bad(f"{directory.name}: sample_dem's detectors are not its errors'")
        stats = stim.Circuit(text)
        width = stats.num_detectors + stats.num_observables
        ours = read01(circuit_shots(args, fast, "detect", text, shots, 200 + number), width)
        compare_rates(f"{directory.name} detect", ours, stim_shots(text, "detect", shots, 300 + number))
        ours = read01(circuit_shots(args, fast, "sample", text, shots, 400 + number), stats.num_measurements)
        compare_rates(f"{directory.name} sample", ours, stim_shots(text, "sample", shots, 500 + number))
    print("cases done")

    # Every place its own rate, every kind of noise.
    for seed in range(6 if args.quick else 40):
        text = heterogeneous(seed)
        stats = stim.Circuit(text)
        for command, width in [("detect", stats.num_detectors + stats.num_observables),
                               ("sample", stats.num_measurements)]:
            ours = read01(circuit_shots(args, fast, command, text, shots, 600 + seed), width)
            compare_rates(f"heterogeneous {seed} {command}", ours, stim_shots(text, command, shots, 700 + seed))
    print("heterogeneous circuits done")

    # Whole joint distributions on small models, exact; and independence of one batch from the next.
    big = 100000 if args.quick else 1000000
    for seed in range(4 if args.quick else 40):
        rates = [lambda r: r.choice([0.3, 0.17, 0.02]), lambda r: float(f"{10 ** r.uniform(-3, -0.31):.5g}"),
                 lambda r: r.choice([0.0, 1.0, 0.4999999, 0.5, 0.75])][seed % 3]
        text = model_text(seed, detectors=5, observables=2, errors=8, rate=rates)
        p, h, o = parse_model(text)
        det, obs, err = sample_dem(args, fast, text, big, 800 + seed, want_errors=True)
        both = np.concatenate([det, obs], axis=1)
        expect_joint(f"small model {seed} detectors", both, exact_model_law(p, np.concatenate([h, o])))
        expect_joint(f"small model {seed} errors", err, exact_model_law(p, np.eye(len(p), dtype=np.int64)))
    print("small models done")

    # Correlated chains and heralded errors by name, against their exact laws.
    def law(columns, events):
        out = np.zeros(1 << columns)
        for probability, bits in events:
            out[bits] += probability
        return out

    a, b, c = 0.2, 0.35, 0.6
    named = [
        ("chain", "R 0 1 2\nE({0}) X0\nELSE_CORRELATED_ERROR({1}) X1\nELSE_CORRELATED_ERROR({2}) X2\nM 0 1 2\n"
         .format(a, b, c),
         law(3, [(a, 1), ((1 - a) * b, 2), ((1 - a) * (1 - b) * c, 4), ((1 - a) * (1 - b) * (1 - c), 0)])),
        ("heralded erase", "R 0\nHERALDED_ERASE(0.3) 0\nM 0\n",
         law(2, [(0.7, 0), (0.15, 1), (0.15, 3)])),
        ("heralded channel", "R 0 1\nH 1\nCX 1 0\nHERALDED_PAULI_CHANNEL_1(0.05,0.1,0.15,0.2) 0\nCX 1 0\nH 1\nM 0 1\n",
         law(3, [(0.5, 0), (0.05, 1), (0.1, 1 | 2), (0.15, 1 | 2 | 4), (0.2, 1 | 4)])),
        ("pauli channel 2", "R 0 1\nPAULI_CHANNEL_2(0.01,0.02,0.03,0.04,0.05,0.06,0.07,0.08,0.09,0.1,0.01,0.02,"
         "0.03,0.04,0.05) 0 1\nM 0 1\n", None),
        ("depolarize2", "R 0 1\nDEPOLARIZE2(0.3) 0 1\nM 0 1\n", law(2, [(0.76, 0), (0.08, 1), (0.08, 2), (0.08, 3)])),
        ("noisy measurement", "R 0\nM(0.13) 0 0\n", law(2, [(0.87 ** 2, 0), (0.13 * 0.87, 1), (0.13 * 0.87, 2),
                                                             (0.13 ** 2, 3)])),
    ]
    for number, (name, text, exact) in enumerate(named):
        width = stim.Circuit(text).num_measurements
        ours = read01(circuit_shots(args, fast, "sample", text, big, 900 + number), width)
        if exact is None:
            theirs = joint_counts(stim_shots(text, "sample", big, 1000 + number)) / big
            for k in range(len(theirs)):
                x = int(joint_counts(ours)[k])
                if abs(x - theirs[k] * big) > 6 * (2 * big * theirs[k]) ** 0.5 + 8:
                    bad(f"{name} outcome {k}: {x} against Stim's {theirs[k] * big:.0f}")
        else:
            expect_joint(name, ours, exact)
    print("chains and heralds done")

    # One batch says nothing of the next.
    model = "error(0.3) D0\nerror(0.3) D1\n"
    text = "R 0 1\nX_ERROR(0.3) 0 1\nM 0 1\nDETECTOR rec[-2]\nDETECTOR rec[-1]\n"
    for name, table in [("sample_dem", sample_dem(args, fast, model, big, 5)[0]),
                        ("detect", read01(circuit_shots(args, fast, "detect", text, big, 6), 2)),
                        ("sample", read01(circuit_shots(args, fast, "sample", text, big, 7), 2))]:
        for i, j in itertools.product(range(2), range(2)):
            for lag in [BATCH, 2 * BATCH]:
                expect_rate(f"{name}: bit {i} and bit {j} a batch apart",
                            int((table[:-lag, i] & table[lag:, j]).sum()), big - lag, 0.09)


def row_bytes(args):
    programs = [args.program64, args.program128, args.program256]
    circuits = [heterogeneous(seed, qubits=9, layers=50) for seed in range(6)]
    circuits += [case_text(d) for d in cases(args)[::17]]
    counts = [1, 2, 63, 64, 65, 1000, 1024, 1025, 2048, 3000, 5000]
    for number, text in enumerate(circuits):
        stats = stim.Circuit(text)
        model = args.work / "m.dem"
        model.write_text(str(stats.detector_error_model(decompose_errors=False, approximate_disjoint_errors=True))
                         if number >= 6 else model_text(number, 60, 3, 300,
                                                        lambda r: float(f"{10 ** r.uniform(-4, -0.4):.5g}")))
        circuit = args.work / "c.stim"
        circuit.write_text(text)
        for command in ["detect", "sample", "sample_dem"]:
            whole = None
            for shots in counts[::-1]:
                outputs = []
                for program in programs:
                    source = model if command == "sample_dem" else circuit
                    extra = ["--append_observables"] if command == "detect" else []
                    done = run([program, command, "--in", source, "--shots", shots, "--seed", 42, *extra])
                    outputs.append(done.stdout)
                if len(set(outputs)) != 1:
                    bad(f"circuit {number} {command} {shots} shots: the widths differ")
                if whole is None:
                    whole = outputs[0].splitlines()
                elif outputs[0].splitlines() != whole[:shots]:
                    bad(f"circuit {number} {command}: {shots} shots are not the first of {counts[-1]}")
    # A batch drawn alone, and among others.
    runs = rate_places(random.Random(3))
    for mode in ["list", "stream"]:
        together = draw(args, mode, 99, 0, 6, runs)
        for k in [0, 1, 5]:
            alone = draw(args, mode, 99, k, 1, runs)
            if not np.array_equal(alone, together[:, k * BATCH // 8:(k + 1) * BATCH // 8]):
                bad(f"{mode}: batch {k} alone differs from batch {k} among six")


# Row "noise".

TWO_QUBIT = {"CX", "CY", "CZ", "XCX", "XCY", "XCZ", "YCX", "YCY", "YCZ", "SWAP", "ISWAP", "ISWAP_DAG", "CXSWAP",
             "SWAPCX", "CZSWAP", "SQRT_XX", "SQRT_XX_DAG", "SQRT_YY", "SQRT_YY_DAG", "SQRT_ZZ", "SQRT_ZZ_DAG"}
ONE_QUBIT = {"H", "H_XY", "H_YZ", "H_NXY", "H_NXZ", "H_NYZ", "C_XYZ", "C_ZYX", "C_NXYZ", "C_XNYZ", "C_XYNZ",
             "C_NZYX", "C_ZNYX", "C_ZYNX", "SQRT_X", "SQRT_X_DAG", "SQRT_Y", "SQRT_Y_DAG", "S", "S_DAG", "X", "Y",
             "Z"}


def canonical(text):
    """What a circuit does, up to the order of instructions on different qubits and how they are fused."""
    wires, record, checks = {}, [], []
    qubits = range(stim.Circuit(text).num_qubits)
    for q in qubits:
        wires[q] = []
    for inst in stim.Circuit(text).flattened():
        name, args = inst.name, tuple(round(a, 12) for a in inst.gate_args_copy())
        if name == "TICK":
            for q in qubits:
                wires[q].append("TICK")
        elif name in ("DETECTOR", "OBSERVABLE_INCLUDE"):
            checks.append((name, len(record), tuple(t.value for t in inst.targets_copy())))
        elif name in ("QUBIT_COORDS", "SHIFT_COORDS"):
            continue
        else:
            for group in inst.target_groups():
                values = tuple(t.value for t in group)
                for slot, q in enumerate(values):
                    wires[q].append((name, args, values, slot))
                if name.startswith("M"):
                    record.append((name, values))
    return wires, record, checks


def data_by_rule(text):
    """The rule `idle`: the qubits no instruction inside a top-level repeated block measures or resets by itself."""
    whole = stim.Circuit(text)
    alone = {"M", "MX", "MY", "R", "RX", "RY", "MR", "MRX", "MRY"}
    taken = []
    for item in whole:
        if isinstance(item, stim.CircuitRepeatBlock):
            checking = {t.value for i in item.body_copy().flattened() if i.name in alone for t in i.targets_copy()}
            taken.append(checking)
    assert taken and all(x == taken[0] for x in taken)
    used = {t.value for i in whole.flattened() if i.name not in ("DETECTOR", "OBSERVABLE_INCLUDE", "QUBIT_COORDS")
            for t in i.targets_copy() if t.qubit_value is not None}
    return sorted(used - taken[0])


def expected_noisy(noiseless, rate, ticks_per_round, data=None):
    """The noisy circuit that the rule of the noise command gives, written here apart from it.
    `rate(kind, qubits, round)` is a number or None."""
    circuit = stim.Circuit(noiseless).flattened()
    if data is None:
        data = data_by_rule(noiseless) if ticks_per_round else []
    out, ticks, rounds = [], 0, 1

    def add(name, qubits, p):
        if p is not None and p > 0:
            out.append(f"{name}({p!r}) {' '.join(map(str, qubits))}")

    for inst in circuit:
        name = inst.name
        line = str(inst)
        if name == "TICK":
            ticks += 1
            out.append(line)
            if ticks_per_round:
                rounds = 1 + (ticks - 1) // ticks_per_round
                if (ticks - 1) % ticks_per_round == 0:
                    for q in data:
                        add("DEPOLARIZE1", [q], rate("before_round", (q,), rounds))
            continue
        groups = [tuple(t.value for t in g) for g in inst.target_groups()]
        if name in ("M", "MR", "MX", "MRX", "MY", "MRY"):
            anti = "Z_ERROR" if name in ("MX", "MRX") else "X_ERROR"
            for (q,) in groups:
                add(anti, [q], rate("before_measure", (q,), rounds))
        out.append(line)
        if name in ("R", "RX", "RY", "MR", "MRX", "MRY"):
            anti = "Z_ERROR" if name in ("RX", "MRX") else "X_ERROR"
            for (q,) in groups:
                add(anti, [q], rate("after_reset", (q,), rounds))
        elif name in ONE_QUBIT:
            for (q,) in groups:
                add("DEPOLARIZE1", [q], rate("after_gate", (q,), rounds))
        elif name in TWO_QUBIT:
            for pair in groups:
                add("DEPOLARIZE2", pair, rate("after_gate", pair, rounds))
    return "\n".join(out) + "\n"


def noise(args, text, *flags, expect=0):
    circuit = args.work / "noiseless.stim"
    circuit.write_text(text)
    done = run([args.plain, "noise", "--in", circuit, *flags], expect=None)
    if expect == 0 and done.returncode != 0:
        bad(f"noise {flags} exited {done.returncode}: {done.stderr[-300:]!r}")
    if expect != 0 and done.returncode != 1:
        bad(f"noise {flags} exited {done.returncode}, should have refused")
    return done.stdout.decode() if expect == 0 else done.stderr.decode()


def same_circuit(name, ours, want):
    try:
        a, b = canonical(ours), canonical(want)
    except Exception as error:
        bad(f"{name}: {error}")
        return
    for part, x, y in zip(["wires", "record", "checks"], a, b):
        if x != y:
            bad(f"{name}: the {part} differ")


def table_file(args, name, lines, header="kind,qubits,round,rate"):
    path = args.work / name
    path.write_text("\n".join([header] + lines) + "\n")
    return path


def generated(task, distance, rounds, **noise_args):
    return str(stim.Circuit.generated(task, distance=distance, rounds=rounds, **noise_args))


def places_of(text, ticks_per_round):
    """Every (kind, qubits, round) the noise command asks a table for."""
    seen = []

    def note(kind, qubits, number):
        seen.append((kind, qubits, number))
        return None

    expected_noisy(text, note, ticks_per_round)
    return seen


def round_noise(args, name, text, data, *flags):
    """The start-of-round noise alone falls on exactly `data`, at every round."""
    rate = ["--before_round_data_depolarization", "0.1"]
    ours = noise(args, text, *rate, *flags)
    ticks = stim.Circuit(text).flattened()
    if not any(i.name == "TICK" for i in ticks):
        raise RuntimeError("no TICK")
    seen = set()
    for inst in stim.Circuit(ours).flattened():
        if inst.name == "DEPOLARIZE1":
            seen.update(t.value for t in inst.targets_copy())
    if sorted(seen) != data:
        bad(f"{name}: start-of-round noise on {sorted(seen)}, expected {data}")


def data_qubit_rows(args):
    """Which qubits hold data is a typed choice: named, by rule, or idle."""
    def block(body, times=3):
        return f"REPEAT {times} {{\n    TICK\n" + "".join(f"    {line}\n" for line in body) + "}\n"

    head, tail = "R 0 1 2 3 4\n", "M 0 1 2 3 4\n"
    together = head + block(["CX 0 1 2 1", "CX 2 3 4 3", "MR 1 3"]) + tail
    apart = head + block(["CX 0 1 2 1", "CX 2 3 4 3", "M 1 3", "R 1 3"]) + tail
    round_noise(args, "by rule, MR", together, [0, 2, 4])
    round_noise(args, "by rule, M then R", apart, [0, 2, 4])
    round_noise(args, "by rule, said", apart, [0, 2, 4], "--data_qubits", "rule")
    round_noise(args, "by rule, X and Y forms", head + block(["RX 1", "MY 3"]) + tail, [0, 2, 4])
    joint = head + block(["MXX 0 1", "MPP Z2*Z3 X4", "MR 3"]) + tail
    round_noise(args, "by rule, joint measurements", joint, [0, 1, 2, 4])
    # The list is printed.
    circuit = args.work / "noiseless.stim"
    circuit.write_text(apart)
    said = run([args.plain, "noise", "--in", circuit, "--before_round_data_depolarization", "0.1"]).stderr.decode()
    if "data qubits by rule: 0 2 4" not in said:
        bad(f"the list the rule took is not printed: {said!r}")
    # Two blocks that agree are one rule; two that do not are refused; so is no block.
    round_noise(args, "two blocks that agree", head + block(["MR 1 3"]) + block(["M 1 3", "R 1 3"]) + tail, [0, 2, 4])
    swapped = head + block(["MR 1 3"]) + block(["MR 0 2"]) + tail
    message = noise(args, swapped, "--before_round_data_depolarization", "0.1", expect=1)
    if "blocks" not in message or "--data_qubits" not in message:
        bad(f"swapped roles are not refused by name: {message!r}")
    flat_one = head + "TICK\nMR 1 3\n" + tail
    message = noise(args, flat_one, "--before_round_data_depolarization", "0.1", "--ticks_per_round", "1", expect=1)
    if "no repeated block" not in message or "--data_qubits" not in message:
        bad(f"a circuit with no block is not refused by name: {message!r}")
    # A named list overrides the rule, and needs no block.
    round_noise(args, "named", together, [1, 4], "--data_qubits", "1,4")
    round_noise(args, "named, no block", flat_one, [0, 2], "--data_qubits", "0,2", "--ticks_per_round", "1")
    round_noise(args, "named, roles swap", swapped, [4], "--data_qubits", "4")
    message = noise(args, together, "--before_round_data_depolarization", "0.1", "--data_qubits", "0,7", expect=1)
    if "qubit 7" not in message:
        bad(f"a named qubit the circuit lacks is not refused by name: {message!r}")
    # Idle: no roles, so no block is needed; there is then no start-of-round noise to place.
    text = "R 0 1\nTICK\nH 1\nTICK\nM 0 1\n"
    same_circuit("idle choice", noise(args, text, "--data_qubits", "idle", "--idle_depolarization", "0.1"),
                 "R 0 1\nTICK\nH 1\nDEPOLARIZE1(0.1) 0\nTICK\nM 0 1\n")
    message = noise(args, together, "--data_qubits", "idle", "--before_round_data_depolarization", "0.1", expect=1)
    if "idle" not in message:
        bad(f"start-of-round noise with no roles is not refused: {message!r}")
    # Without start-of-round noise no roles are asked for.
    noise(args, flat_one, "--after_reset_flip_probability", "0.1")
    print("data qubits done")


def row_noise(args):
    data_qubit_rows(args)
    flat = ["--after_clifford_depolarization", "0.001", "--before_round_data_depolarization", "0.002",
            "--before_measure_flip_probability", "0.003", "--after_reset_flip_probability", "0.004"]
    stim_noise = dict(after_clifford_depolarization=0.001, before_round_data_depolarization=0.002,
                      before_measure_flip_probability=0.003, after_reset_flip_probability=0.004)
    tasks = ["repetition_code:memory", "surface_code:rotated_memory_x", "surface_code:rotated_memory_z",
             "surface_code:unrotated_memory_x", "surface_code:unrotated_memory_z", "color_code:memory_xyz"]
    for task, distance, rounds in itertools.product(tasks, [3, 5], [2, 3, 5]):
        noiseless = generated(task, distance, rounds)
        # A circuit with no repeated block does not say what a round is: its TICKs are counted from one that does.
        # It does not say which qubits hold data either, so they are named, by the rule on the one that does.
        count = []
        if "REPEAT" not in noiseless:
            longer = generated(task, distance, 5)
            block = next(i for i in stim.Circuit(longer) if isinstance(i, stim.CircuitRepeatBlock))
            count = ["--ticks_per_round", sum(1 for i in block.body_copy() if i.name == "TICK"),
                     "--data_qubits", ",".join(map(str, data_by_rule(longer)))]
        ours = noise(args, noiseless, *flat, *count)
        theirs = generated(task, distance, rounds, **stim_noise)
        name = f"flat {task} d{distance} r{rounds}"
        same_circuit(name, ours, theirs)
        if ours and stim.Circuit(ours).detector_error_model() != stim.Circuit(theirs).detector_error_model():
            bad(f"{name}: the error models differ")
    one = generated("repetition_code:memory", 3, 1)
    same_circuit("flat, one round, counted",
                 noise(args, one, *flat, "--ticks_per_round", 3, "--data_qubits", "0,2,4"),
                 generated("repetition_code:memory", 3, 1, **stim_noise))
    noise(args, one, *flat, expect=1)
    print("flat done")

    # A table with a rate for each qubit and round; a line with no round stands for the rest.
    noiseless = generated("surface_code:rotated_memory_x", 3, 4)
    per_round = sum(1 for i in stim.Circuit(noiseless)[[type(i) for i in stim.Circuit(noiseless)].index(
        stim.CircuitRepeatBlock)].body_copy() if i.name == "TICK")
    rng = random.Random(21)
    keys = sorted({(kind, q) for kind, q, _ in places_of(noiseless, per_round)})
    rounds_of = {}
    for kind, q, number in places_of(noiseless, per_round):
        rounds_of.setdefault((kind, q), set()).add(number)
    table, lines = {}, []
    for kind, q in keys:
        for number in sorted(rounds_of[kind, q]):
            if number == 2 and (kind, q) != ("after_reset", (2,)) and rng.random() < 0.5:
                continue
            p = rng.uniform(0.001, 0.05)
            table[kind, q, number] = p
            lines.append(f"{kind},{' '.join(map(str, q))},{number},{p!r}")
        p = rng.uniform(0.001, 0.05)
        table[kind, q, None] = p
        lines.append(f"{kind},{' '.join(map(str, q))},,{p!r}")
    rng.shuffle(lines)
    path = table_file(args, "table.csv", lines)
    ours = noise(args, noiseless, "--table", path)
    want = expected_noisy(noiseless, lambda k, q, r: table.get((k, q, r), table.get((k, q, None))), per_round)
    same_circuit("table by qubit and round", ours, want)
    # Refusals.
    complete = lines
    missing_qubit = [x for x in complete if not x.startswith("after_reset,1,")]
    message = noise(args, noiseless, "--table", table_file(args, "bad.csv", missing_qubit), expect=1)
    if "1" not in message or "after_reset" not in message:
        bad(f"a missing qubit is not named: {message!r}")
    missing_round = [x for x in complete if not x.startswith("after_reset,2,,")
                     and not x.startswith("after_reset,2,3,")]
    message = noise(args, noiseless, "--table", table_file(args, "bad.csv", missing_round), expect=1)
    if "round 3" not in message:
        bad(f"a missing round is not named: {message!r}")
    for label, extra in [("twice", complete[0]), ("unreadable", "after_gate,1"), ("no kind", "after_nothing,1,,0.1"),
                         ("negative", "after_reset,99,,-0.1"), ("over one", "after_reset,99,,1.5"),
                         ("not a number", "after_reset,99,,abc"), ("nan", "after_reset,99,,nan"),
                         ("three qubits", "after_gate,1 2 3,,0.1"), ("round zero", "after_reset,99,0,0.1")]:
        message = noise(args, noiseless, "--table", table_file(args, "bad.csv", complete + [extra]), expect=1)
        if f"line {len(complete) + 2}" not in message:
            bad(f"{label}: the line number is not given: {message!r}")
    noise(args, noiseless, "--table", table_file(args, "bad.csv", complete, header="a,b,c,d"), expect=1)
    noise(args, "X_ERROR(0.1) 0\nM 0\n", *flat, expect=1)
    noise(args, noiseless, "--after_clifford_depolarization", "1.5", expect=1)
    noise(args, noiseless, "--after_clifford_depolarization", "nan", expect=1)
    print("table done")

    # A spread: each place's rate drawn once, within the range, the same in every round.
    spread = ["--after_clifford_depolarization", "1e-4:1e-2", "--before_measure_flip_probability", "0.001:0.1"]
    a = noise(args, noiseless, *spread, "--spread_seed", 5)
    if a != noise(args, noiseless, *spread, "--spread_seed", 5):
        bad("a spread differs from itself")
    if a == noise(args, noiseless, *spread, "--spread_seed", 6):
        bad("two spread seeds give the same circuit")
    drawn = {}
    for inst in stim.Circuit(a).flattened():
        if inst.name.endswith("_ERROR") or inst.name.startswith("DEPOLARIZE"):
            low, high = (1e-4, 1e-2) if inst.name.startswith("DEPOLARIZE") else (0.001, 0.1)
            p = inst.gate_args_copy()[0]
            if not low <= p <= high:
                bad(f"spread rate {p} outside {low}:{high}")
            for g in inst.target_groups():
                drawn.setdefault((inst.name, tuple(t.value for t in g)), set()).add(p)
    if any(len(v) != 1 for v in drawn.values()):
        bad("a spread rate changes between rounds")
    if len({next(iter(v)) for v in drawn.values()}) < len(drawn) * 0.9:
        bad("a spread gives the same rate to many places")
    spread_table = {(("after_gate" if n.startswith("DEPOLARIZE") else "before_measure"), q): next(iter(v))
                    for (n, q), v in drawn.items()}
    same_circuit("spread placement", a, expected_noisy(noiseless, lambda k, q, r: spread_table.get((k, q)), per_round))
    print("spread done")

    # Idle time: one wait of length t is t separate steps.
    for kind, flags in [("depolarize", ["--idle_depolarization", "0.01"]), ("x", ["--idle_x", "0.02"]),
                        ("z", ["--idle_z", "0.03"])]:
        opening, closing = ("R 0 1\nH 0\n", "H 0\n") if kind == "z" else ("R 0 1\n", "")
        opening += "TICK\n"
        times = table_file(args, "times1.csv", ["R,1", "H,1", "M,1", "S,1"], header="operation,duration")
        slow = table_file(args, "times5.csv", ["R,1", "H,1", "M,1", "S,5"], header="operation,duration")
        tail = closing + "M 0 1\nDETECTOR rec[-2]\n"
        # Qubit 0 idles through the layers in which qubit 1 works.
        steps = noise(args, opening + "S 1\nTICK\n" * 5 + tail, *flags, "--times", times)
        wait = noise(args, opening + "S 1\nTICK\n" + tail, *flags, "--times", slow)

        def only_idle(text):
            # The layers at the ends hold no idle noise of qubit 0 in either circuit, so the models compare.
            return stim.Circuit(text).detector_error_model()

        try:
            a, b = only_idle(steps), only_idle(wait)
            if not a.approx_equals(b, atol=1e-12):
                bad(f"idle {kind}: five steps give {a}, one wait of five gives {b}")
            if len(a) == 0:
                bad(f"idle {kind}: no error at all")
        except Exception as error:
            bad(f"idle {kind}: {error}")
    plain_idle = noise(args, "R 0 1\nTICK\nH 1\nTICK\nM 0 1\n", "--idle_x", "0.1")
    same_circuit("idle without times", plain_idle, "R 0 1\nTICK\nH 1\nX_ERROR(0.1) 0\nTICK\nM 0 1\n")
    # A product of one Pauli is flipped like the measurement it is.
    same_circuit("one-qubit products", noise(args, "R 0 1 2\nMPP X0 Z1 X1*X2\n", "--before_measure_flip_probability",
                                             "0.1"),
                 "R 0 1 2\nZ_ERROR(0.1) 0\nMPP X0\nX_ERROR(0.1) 1\nMPP Z1\nMPP(0.1) X1*X2\n")
    message = noise(args, "R 0 1\nTICK\nH 1\nTICK\nM 0 1\n", "--idle_x", "0.1", "--times",
                    table_file(args, "t.csv", ["R,1", "M,1"], header="operation,duration"), expect=1)
    if "H" not in message:
        bad(f"a gate without a time is not named: {message!r}")


# Row "speed".

def timed(command):
    start = time.perf_counter()
    done = subprocess.run(["taskset", "-c", "0", *CAP, *[str(c) for c in command]], stdout=subprocess.DEVNULL)
    if done.returncode != 0:
        raise RuntimeError(f"{command} exited {done.returncode}")
    return time.perf_counter() - start


def row_speed(args):
    shots = 1000000
    print(f"a million shots, one core, medians of 7 (ms); load average {os.getloadavg()}")
    print("case           command     default      fast   default/fast")
    for distance, p in itertools.product([5, 9], [0.01, 0.001, 0.0001]):
        circuit = args.work / f"d{distance}-{p}.stim"
        c = stim.Circuit.generated("surface_code:rotated_memory_x", distance=distance, rounds=distance,
                                   after_clifford_depolarization=p, before_round_data_depolarization=p,
                                   before_measure_flip_probability=p, after_reset_flip_probability=p)
        circuit.write_text(str(c))
        model = args.work / f"d{distance}-{p}.dem"
        model.write_text(str(c.detector_error_model(decompose_errors=True)))
        for command in ["sample_dem", "detect", "sample"]:
            source = model if command == "sample_dem" else circuit
            arguments = [command, "--in", source, "--shots", shots, "--seed", 1, "--out_format", "b8"]
            times = {args.plain: [], args.program256: []}
            for _ in range(7):
                for program in times:
                    times[program].append(timed([program, *arguments]))
            default, fast = (float(np.median(times[x])) for x in [args.plain, args.program256])
            print(f"d{distance} {p:<8}  {command:<10} {1000 * default:8.1f}  {1000 * fast:8.1f}   {default / fast:.2f}")
            if command == "sample_dem" and p == 0.0001 and default / fast < 3:
                bad(f"d{distance} sample_dem at 0.01%: {default / fast:.2f} times, not 3")
            if command != "sample" and p == 0.01 and fast > 1.1 * default:
                bad(f"d{distance} {command} at 1%: {fast / default:.2f} times the default's time")
    print(f"load average {os.getloadavg()}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("row", choices=["draw", "samplers", "bytes", "noise", "speed"])
    parser.add_argument("--quick", action="store_true")
    for name in ["cases", "work", "draw", "plain", "program64", "program128", "program256"]:
        parser.add_argument(f"--{name}", type=pathlib.Path, required=True)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(dir=args.work) as work:
        args.work = pathlib.Path(work)
        {"draw": row_draw, "samplers": row_samplers, "bytes": row_bytes, "noise": row_noise,
         "speed": row_speed}[args.row](args)
    if wrong:
        print(f"{len(wrong)} wrong")
        sys.exit(1)


main()
