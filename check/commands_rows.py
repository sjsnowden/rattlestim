# Part of RattleStim. Apache License 2.0; see LICENSE and NOTICE.
"""The rows of check_commands.sh: the commands for what Stim offers only through Python. The expected answers are
Stim 1.16.0's Python functions, with the corrections for Stim's faults that the other checks make, imported from them.

    text       every command, at least 100 circuits or models each from the 120 cases and a seeded script, every flag
    refusals   command lines and inputs that must be refused: exit status 1, a message, nothing on standard output
    help       the list in `help`, and the example of every command's help, run by the shell
    widths     every command line of the rows above gives the same bytes at 64, 128 and 256 bits

A program given as the word STIM is not possible here: the rows compare with functions, not with a command.
"""
import argparse
import collections
import os
import pathlib
import random
import re
import subprocess
import sys
import types

import numpy as np
import stim

HERE = pathlib.Path(__file__).resolve().parent
SEED = 20261226
MINIMUM = 100
TOLERANCE = 1e-5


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
search = load("search_rows")
gen = load("gen_rows")
events = load("events_rows")

REFUSED = (ValueError, IndexError, TypeError, KeyError, RuntimeError, OverflowError)


def stim_says(f):
    try:
        return f()
    except REFUSED:
        return None


class Line:
    """One command line. `want` is the exact text of standard output, None for a refusal, or a function of the
    answer (status, out, files)."""

    def __init__(self, argv, stdin, want, files=None, reads=(), name=""):
        self.argv = [str(a) for a in argv]
        self.stdin = stdin
        self.want = want
        self.files = files or {}
        self.reads = reads
        self.name = name


LINES = []
MADE = collections.Counter()
LEFT = collections.Counter()


def add(command, flags, stdin, want, **kwargs):
    LINES.append(Line([command, *flags], stdin, want, **kwargs))
    MADE[command] += 1


def text_of(value):
    """What Python's print writes of a circuit, a model or a tableau."""
    return None if value is None else str(value) + "\n"


def each_line(values):
    return "".join(f"{v}\n" for v in values)


# Inputs.

def all_120(args):
    return [(name, str(c)) for name, c in base.cases_120(args.cases)]


def mixed(rng, **kwargs):
    return flows.random_circuit(rng, **kwargs)


def noisy(rng):
    while True:
        c = gen.noisy_circuit(rng)
        if not gen.keep(c):
            return str(stim.Circuit(c))


def unitary(rng, small=False):
    n = rng.choice([1, 2, 3, 4, 5]) if small else base.size(rng)
    return str(stim.Circuit(base.unitary_circuit(rng, n)))


# Changing a circuit.

def change_lines(args, rng):
    real = all_120(args)
    circuits = [c for _, c in real] + [str(stim.Circuit(mixed(rng, noisy_measure=rng.random() < 0.3,
                                                             mpad=rng.random() < 0.2)))
                                       for _ in range(130)]
    for c in circuits:
        original = stim.Circuit(c)
        add("remove_noise", [], c, text_of(stim_says(original.without_noise)))
        add("flatten", [], c, text_of(stim_says(original.flattened)))
        add("remove_tags", [], c, text_of(stim_says(original.without_tags)))
        rewritten = stim.Circuit(events.without_xcz_feedback(c))
        add("inline_feedback", [], c, text_of(stim_says(rewritten.with_inlined_feedback)))
    for _ in range(110):
        c = unitary(rng)
        add("inverse", [], c, text_of(stim_says(stim.Circuit(c).inverse)))
    for _, c in real[:20]:
        add("inverse", [], c, text_of(stim_says(stim.Circuit(c).inverse)))
    for _, c in real:
        simplify_line(c)
    for _ in range(100):
        simplify_line(str(stim.Circuit(base.Mixed(rng, base.size(rng), mpp_repeat=rng.random() < 0.2,
                                                  noisy_measure=rng.random() < 0.2,
                                                  classical_cz=rng.random() < 0.2).text())))
    for c, m in models(args, rng, 110):
        add("flatten", ["--dem"], m, text_of(stim_says(stim.DetectorErrorModel(m).flattened)))
        add("remove_tags", ["--dem"], m, text_of(stim_says(stim.DetectorErrorModel(m).without_tags)))


def simplify_line(c):
    """Stim's decomposed(), and where it is wrong, the circuit ours must behave like."""
    original = stim.Circuit(c)
    want = stim_says(original.decomposed)
    case = base.Case("simp", [c], "error" if want is None else str(want))
    why = base.keep(case)
    if why is None:
        add("simplify", [], c, text_of(want))
        return

    def behaves(status, out, files):
        if status != 0:
            return False
        ours = stim.Circuit(out)
        return base.same_behaviour(original.without_noise(), ours.without_noise()) and \
            base.flip_probabilities(ours) == base.flip_probabilities(original)
    add("simplify", [], c, behaves, name=why)


def models(args, rng, count):
    """(name, model) pairs: of the 120 circuits, and written directly."""
    out = []
    for name, c in all_120(args):
        out.append((name, str(stim.Circuit(c).detector_error_model())))
    for k in range(count):
        out.append((f"model-{k}", search.random_model(rng)))
    return out


# Flows.

def flow_args(k, text):
    """The flows as --flow, or through a file where they are long or every other time."""
    if k % 2 and len(text) < 50000 and text:
        return ["--flow=" + text.replace("\n", ",")], {}
    return ["--flow_file", "flows.txt"], {"flows.txt": text + "\n"}


def reverse_line(k, c, asked, keep):
    if flows.reset_repeated(c):
        LEFT["reset-repeated-qubit"] += 1
        return
    want = flows.t_trev(c, asked, keep)
    flags, files = flow_args(k, asked)
    if not asked:
        flags, files = [], {}
    flags = [*flags, "--flows_out", "reversed.txt"]
    if keep:
        flags.append("--dont_turn_measurements_into_resets")
    if want == "error":
        add("time_reverse", flags, c, None, files=files, reads=("reversed.txt",))
        return
    shifted = flows.coords_after_shift(c)
    case = base.Case("trev", [keep, c, asked], want)

    def check(status, out, got):
        if status != 0 or "reversed.txt" not in got:
            return False
        answer = out.rstrip("\n") + "\n#FLOWS#\n" + got["reversed.txt"].rstrip("\n")
        if shifted:
            return flows.coords_right(case, answer.replace("\n", ";"))
        return answer == want
    add("time_reverse", flags, c, check, files=files, reads=("reversed.txt",))


def flow_lines(args, rng):
    real = all_120(args)
    circuits = [c for _, c in real] + [mixed(rng, noise=rng.random() < 0.3, mpp_repeat=rng.random() < 0.2,
                                             mpad=rng.random() < 0.2) for _ in range(140)]
    for k, c in enumerate(circuits):
        if flows.mr_repeated(c):
            LEFT["mr-repeated-qubit"] += 1
            continue
        add("flows", [], c, text_of_flows(c))

    for k, c in enumerate(circuits):
        gens = flows.generators(c)
        asked = []
        for _ in range(3):
            f = flows.product_of(rng, gens) if gens else None
            if f is not None:
                asked.append(str(f) if rng.random() < 0.6 else flows.spoil(rng, f, stim.Circuit(c).num_measurements))
        if not asked:
            asked = ["Z -> Z"]
        unsigned = rng.random() < 0.4
        circuit = stim.Circuit(c)
        want = stim_says(lambda: each_line("true" if circuit.has_flow(f, unsigned=unsigned) else "false"
                                           for f in flows.flows_of("\n".join(asked))))
        flags, files = flow_args(k, "\n".join(asked))
        add("has_flow", flags + (["--unsigned"] if unsigned else []), c, want, files=files)

    for k, (name, c) in enumerate(real):
        reverse_line(k, c, "", k % 2)
    for k in range(200):
        c = flows.checked_circuit(rng, feedback=False, reset=rng.random() < 0.6) if rng.random() < 0.75 \
            else unitary(rng)
        reverse_line(k, c, flows.reversal_flows(rng, c), int(rng.random() < 0.3))

    checked = [c for _, c in real]
    for k in range(150):
        c = flows.checked_circuit(rng, noise=rng.random() < 0.3)
        checked.append("\n".join(l for l in c.split("\n")
                                 if not l.strip().startswith("DETECTOR") or rng.random() < 0.5))
    for k, c in enumerate(checked):
        if flows.mr_repeated(c):
            LEFT["mr-repeated-qubit"] += 1
            continue
        unknown = k % 2
        want = flows.t_missing(c, unknown)
        add("missing_detectors", ["--unknown_input"] if unknown else [], c,
            None if want == "error" else want + "\n")


def several_pads(circuit):
    return any(several_pads(op.body_copy()) if isinstance(op, stim.CircuitRepeatBlock)
               else op.name == "MPAD" and len(op.targets_copy()) > 1 for op in circuit)


def text_of_flows(c):
    # Stim's generators of a multi-target MPAD are in reverse order (flows-mpad-order): it is given the targets one
    # at a time, by the older check's one_at_a_time.
    if several_pads(stim.Circuit(c)):
        LEFT["mpad-given-one-at-a-time"] += 1
        c = str(base.one_at_a_time(stim.Circuit(c)))
    want = flows.t_flowgen(c)
    if want == "error":
        return None
    return want + "\n" if want else ""


# Understanding a circuit.

def regions_want(c, ignore, targets, ticks):
    def run():
        found = stim.Circuit(c).detecting_regions(targets=targets, ticks=ticks,
                                                  ignore_anticommutation_errors=ignore)
        rows = []
        for target, by_tick in sorted(found.items(), key=lambda kv: (kv[0].is_logical_observable_id(), kv[0].val)):
            for tick, pauli in sorted(by_tick.items()):
                rows.append(f"{target} {tick} {pauli}\n")
        return "".join(rows)
    return stim_says(run)


def regions_line(rng, c):
    circuit = stim.Circuit(c)
    ignore = rng.random() < 0.3
    flags = ["--ignore_anticommutation_errors"] if ignore else []
    targets = ticks = None
    if rng.random() < 0.5:
        picks = ["D", "L"] + [f"D{k}" for k in range(min(circuit.num_detectors, 6))] + \
            [f"L{k}" for k in range(circuit.num_observables)]
        targets = rng.sample(picks, min(len(picks), rng.randrange(1, 4)))
        words = list(targets)
        if rng.random() < 0.4 and circuit.num_detectors:
            at = circuit.get_detector_coordinates()[rng.randrange(circuit.num_detectors)]
            if at:
                prefix = at[:rng.randrange(1, len(at) + 1)]
                targets.append(prefix)
                words.append("(" + ",".join(f"{v!r}" for v in prefix) + ")")
        flags += ["--targets", ",".join(words)]
    if rng.random() < 0.4:
        ticks = [rng.randrange(circuit.num_ticks + 2) for _ in range(rng.randrange(1, 4))]
        flags += ["--ticks", ",".join(map(str, ticks))]
    add("detecting_regions", flags, c, regions_want(c, ignore, targets, ticks))


def numbers(text):
    """The lines of `coordinates`, numbers read."""
    out = []
    for line in text.splitlines():
        head, _, rest = line.partition(":")
        out.append((head, [float(x) for x in rest.strip().split(",") if x]))
    return out


def coordinates_line(rng, c, is_model):
    flags = ["--dem"] if is_model else []
    source = stim.DetectorErrorModel(c) if is_model else stim.Circuit(c)
    only = None
    if rng.random() < 0.4:
        n = source.num_detectors
        only = sorted({rng.randrange(n + (rng.random() < 0.05)) for _ in range(rng.randrange(1, 4))} if n else {0})
        flags += ["--only", ",".join(("D" if rng.random() < 0.3 else "") + str(k) for k in only)]

    def run():
        rows = []
        if not is_model and only is None:
            rows += [(f"qubit {q}", list(at)) for q, at in sorted(source.get_final_qubit_coordinates().items())]
        found = source.get_detector_coordinates(only=only)
        rows += [(f"detector {d}", list(at)) for d, at in sorted(found.items())]
        return rows
    want = stim_says(run)
    if want is None:
        add("coordinates", flags, c, None)
        return

    def check(status, out, files):
        got = numbers(out)
        return status == 0 and len(got) == len(want) and all(
            a == b and len(x) == len(y) and bool(np.allclose(x, y, rtol=1e-12, atol=0))
            for (a, x), (b, y) in zip(got, want))
    add("coordinates", flags, c, check)


def understand_lines(args, rng):
    real = all_120(args)
    circuits = [c for _, c in real] + [str(stim.Circuit(mixed(rng, ticks=0.2, noise=rng.random() < 0.4)))
                                       for _ in range(120)]
    for c in circuits:
        s = stim.Circuit(c)
        add("stats", [], c, "".join(f"{k} {getattr(s, k)}\n" for k in
                                    ["num_qubits", "num_measurements", "num_detectors", "num_observables",
                                     "num_ticks", "num_sweep_bits"]))
    for name, m in models(args, rng, 100):
        d = stim.DetectorErrorModel(m)
        add("stats", ["--dem"], m, f"num_detectors {d.num_detectors}\nnum_errors {d.num_errors}\n"
                                   f"num_observables {d.num_observables}\n")
        coordinates_line(rng, m, True)

    for c in circuits:
        if gen.keep(c) == "qubit-coords-twice":
            LEFT["qubit-coords-twice"] += 1
            continue
        coordinates_line(rng, c, False)

    for name, c in real:
        regions_line(rng, c)
    for _ in range(150):
        c = flows.checked_circuit(rng, noise=rng.random() < 0.3, ticks=0.25, reset=rng.random() < 0.7) \
            if rng.random() < 0.7 else str(stim.Circuit(mixed(rng, ticks=0.25, noise=False)))
        regions_line(rng, c)

    counted = [c for _, c in real] + [base.Mixed(rng, base.size(rng), noisy_measure=rng.random() < 0.3,
                                                 mpad=rng.random() < 0.1, heralded=rng.random() < 0.1,
                                                 sweep=rng.random() < 0.2).text(20) for _ in range(130)]
    for k, c in enumerate(counted):
        if base.has_repeated_qubit_product(c):
            LEFT["mpp-repeated-qubit"] += 1
            continue
        unknown = k % 2
        want = base.t_count(c, unknown)
        add("count_determined", ["--unknown_input"] if unknown else [], c,
            None if want == "error" else want + "\n")


# Weak spots.

def weak_lines(args, rng):
    circuits = [(name, c) for name, c in all_120(args) if not gen.keep(c)]
    for k in range(130):
        c = noisy(rng) if k % 2 else search.basis_circuit(rng)
        if not gen.keep(c):
            circuits.append((f"random-{k}", c))
    for k, (name, c) in enumerate(circuits):
        circuit = stim.Circuit(c)
        ignore = k % 3 != 0
        one = k % 2 == 0
        flags = [] if ignore else ["--ignore_ungraphlike_errors", "false"]
        if ignore and k % 5 == 0:
            flags = ["--ignore_ungraphlike_errors=true"]
        if one:
            flags.append("--canonicalize_circuit_errors")
        want = stim_says(lambda: each_line(circuit.shortest_graphlike_error(
            ignore_ungraphlike_errors=ignore, canonicalize_circuit_errors=one)))
        add("shortest_error", flags, c, want)

        size, degree, increasing = rng.choice([2, 3, 4]), rng.choice([2, 3, 4]), rng.random() < 0.3
        one = k % 2 == 1
        flags = ["--dont_explore_detection_event_sets_with_size_above", size,
                 "--dont_explore_edges_with_degree_above", degree]
        if increasing:
            flags.append("--dont_explore_edges_increasing_symptom_degree")
        if one:
            flags.append("--canonicalize_circuit_errors")
        want = stim_says(lambda: each_line(circuit.search_for_undetectable_logical_errors(
            dont_explore_detection_event_sets_with_size_above=size, dont_explore_edges_with_degree_above=degree,
            dont_explore_edges_increasing_symptom_degree=increasing, canonicalize_circuit_errors=one)))
        add("undetectable_errors", flags, c, want)

        want = search.sat_put_right(search.stim_answer(circuit.shortest_error_sat_problem))
        add("sat_problem", ["--format", "WDIMACS"] if k % 4 == 0 else [], c, None if want == "error" else want)
        model = stim_says(lambda: circuit.detector_error_model(
            flatten_loops=False, approximate_disjoint_errors=True))
        if model is not None and search.certain(str(model)):
            LEFT["certain-error"] += 1
            continue
        quantization = rng.choice([None, 1, 7, 1000])
        want = search.sat_put_right(search.stim_answer(lambda: circuit.likeliest_error_sat_problem(
            quantization=100 if quantization is None else quantization)))
        flags = ["--likeliest"] + ([] if quantization is None else ["--quantization", quantization])
        add("sat_problem", flags, c, None if want == "error" else want)

    for name, m in models(args, rng, 130):
        ignore = rng.random() < 0.7
        want = search.t_graphlike(m, ignore)
        add("shortest_error", ["--dem"] + ([] if ignore else ["--ignore_ungraphlike_errors=false"]), m,
            None if want == "error" else want + "\n")


# Export.

def export_lines(args, rng):
    real = [c for _, c in all_120(args)]
    for k, c in enumerate(real):
        version, skip = flows.QASM_OPTIONS[k % 4]
        qasm_line(str(stim.Circuit(c).without_noise()) if k % 2 else c, version, skip)
        quirk_line(c)
    for version, skip in flows.QASM_OPTIONS:
        for _ in range(40):
            c = mixed(rng, noise=rng.random() < 0.05, noisy_measure=False, mpad=rng.random() < 0.3,
                      feedback=version == 3 or rng.random() < 0.05, mpp_repeat=rng.random() < 0.2,
                      pauli_obs=rng.random() < 0.4)
            if version == 2 and not skip and rng.random() < 0.9:
                c = "\n".join(l for l in c.split("\n") if not l.startswith(("DETECTOR", "OBSERVABLE")))
            qasm_line(c, version, skip)
    for _ in range(120):
        quirk_line(mixed(rng, mpp_repeat=rng.random() < 0.2))

    for k, (name, c, dem, why) in enumerate(gen.explained_circuits(args)):
        if k >= 260:
            break
        circuit = stim.Circuit(c)
        skip = k % 2
        flags = ["--to", "crumble"] + (["--skip_detectors"] if skip else [])
        files, specs = {}, []
        if not why and k % 3 == 0:
            words = []
            for i, number in enumerate(rng.sample(range(4), rng.choice([1, 1, 2]))):
                model = gen.filter_of(rng, c)
                specs.append((number, False, model))
                files[f"mark{i}.dem"] = model + "\n"
                words.append(f"{number}=mark{i}.dem")
            if k % 9 == 0:
                specs, files, words = [(1, False, dem)], {"mark0.dem": dem + "\n"}, ["mark0.dem"]
            flags += ["--mark", ",".join(words)]
        want = stim_says(lambda: gen.crumble_want(circuit, bool(skip), specs)[0] + "\n")
        add("export", flags, c, want, files=files)


def qasm_line(c, version, skip):
    want = flows.t_qasm(c, version, skip)
    flags = ["--to", "qasm", "--open_qasm_version", version] + (["--skip_dets_and_obs"] if skip else [])
    if want != "error" and not want.endswith("\n"):
        want += "\n"
    add("export", flags, c, None if want == "error" else want)


def quirk_line(c):
    if flows.repeats_a_qubit_in_a_product(stim.Circuit(c)):
        LEFT["quirk-repeated-qubit-product"] += 1
        return
    want = flows.t_quirk(c)
    add("export", ["--to", "quirk"], c, None if want == "error" else want + "\n")


# Converting.

def complex_rows(text):
    return [[complex(*map(float, word.split(","))) for word in line.split()] for line in text.splitlines()]


def close(want):
    want = np.array(want)

    def check(status, out, files):
        if status != 0:
            return False
        got = np.array([x for row in complex_rows(out) for x in row]).reshape(-1)
        return got.size == want.size and bool(np.all(np.abs(got - want.reshape(-1)) <= TOLERANCE))
    return check


def amplitude_lines(values):
    return "".join(f"{float(v.real)!r},{float(v.imag)!r}\n" for v in values)


def convert_lines(args, rng):
    real = [c for _, c in all_120(args)]
    for k, c in enumerate(real[::4] + [str(stim.Circuit(mixed(rng, noise=rng.random() < 0.5))) for _ in range(120)]
                          + [unitary(rng) for _ in range(60)]):
        bits = [rng.random() < 0.6 for _ in range(3)]
        flags = [name for name, on in zip(["--ignore_noise", "--ignore_measurement", "--ignore_reset"], bits) if on]
        want = stim_says(lambda: stim.Circuit(c).to_tableau(
            ignore_noise=bits[0], ignore_measurement=bits[1], ignore_reset=bits[2]))
        add("tableau", flags, c, text_of(want))
        canonical = k % 2 == 0
        add("stabilizers", flags + (["--canonicalize"] if canonical else []), c,
            None if want is None else each_line(want.to_stabilizers(canonicalize=canonical)))

    for k in range(130):
        t = base.random_tableau(rng, rng.choice([1, 2, 3, 4, 5, 6, 8]) if k % 25 else rng.choice([64, 65]))
        method = base.METHODS[k % 4]
        add("tableau", ["--from", "tableau", "--to", "circuit", "--method", method], str(t) + "\n",
            text_of(stim_says(lambda: t.to_circuit(method))))
        add("tableau", ["--from=tableau"], str(t) + "\n", str(t) + "\n")
        canonical = k % 2 == 0
        add("stabilizers", ["--from", "tableau"] + (["--canonicalize"] if canonical else []), str(t) + "\n",
            each_line(t.to_stabilizers(canonicalize=canonical)))

    for k in range(130):
        text, bits = base.stabilizer_set(rng)
        flags = [name for name, on in zip(["--allow_redundant", "--allow_underconstrained"], bits) if on == "1"]
        want = stim_says(lambda: stim.Tableau.from_stabilizers(
            base.stabilizers_of(text), allow_redundant=bits[0] == "1", allow_underconstrained=bits[1] == "1"))
        to_circuit = k % 3 == 0
        if to_circuit and want is not None:
            want = want.to_circuit()
        add("tableau", ["--from", "stabilizers", *flags] + (["--to", "circuit"] if to_circuit else []),
            text.replace(",", "\n") + "\n", text_of(want))

    for k in range(130):
        n = rng.choice([1, 2, 3, 4, 5, 6])
        endian = "little" if k % 2 else "big"
        flags = ["--endian", endian]
        c = unitary(rng, small=True)
        t = stim.Circuit(c).to_tableau()
        add("state_vector", flags if endian == "big" or k % 4 else [], c,
            close(t.to_state_vector(endian=endian)))
        add("tableau", ["--to", "unitary_matrix", *flags], c, close(t.to_unitary_matrix(endian=endian)))

        v = np.array(base.random_tableau(rng, n).to_state_vector(endian=endian), dtype=np.complex64)
        if k % 7 == 0:
            v[rng.randrange(len(v))] += 0.5
        want = stim_says(lambda: stim.Tableau.from_state_vector(v, endian=endian))
        add("tableau", ["--from", "state_vector", *flags], amplitude_lines(v), text_of(want))
        u = np.array(base.random_tableau(rng, rng.choice([1, 2, 3])).to_unitary_matrix(endian=endian),
                     dtype=np.complex64)
        if k % 7 == 0:
            u[:, 0] *= 0.5
        want = stim_says(lambda: stim.Tableau.from_unitary_matrix(u, endian=endian))
        matrix = "".join(" ".join(f"{float(x.real)!r},{float(x.imag)!r}" for x in row) + "\n" for row in u)
        add("tableau", ["--from", "unitary_matrix", *flags], matrix, text_of(want))
    for c in real[:30]:
        want = stim_says(lambda: stim.Circuit(c).to_tableau().to_state_vector(endian="little"))
        add("state_vector", [], c, None if want is None else close(want))

    for k, c in enumerate(real[::3] + [str(stim.Circuit(mixed(rng, noise=False))) for _ in range(60)]
                          + [unitary(rng) for _ in range(90)]):
        circuit = stim.Circuit(c)
        n = max(1, min(circuit.num_qubits, 8))
        strings = ["".join(rng.choice("_XYZ") for _ in range(rng.randrange(1, n + 2)))
                   for _ in range(rng.randrange(1, 4))]
        strings = [rng.choice(["", "", "-", "+", "i", "-i"]) + s for s in strings]
        before = k % 2 == 0
        want = stim_says(lambda: each_line(
            (stim.PauliString(s).before(circuit) if before else stim.PauliString(s).after(circuit))
            for s in strings))
        add("propagate", ["--pauli=" + ",".join(strings)] + (["--before"] if before else []), c, want)


# Refusals, and the handling of flags and files that every command shares.

def refusal_lines():
    c = "H 0\n"
    commands = ["simplify", "inverse", "remove_noise", "inline_feedback", "flatten", "remove_tags", "time_reverse",
                "stats", "flows", "has_flow", "missing_detectors", "detecting_regions", "count_determined",
                "coordinates", "shortest_error", "undetectable_errors", "sat_problem", "export", "tableau",
                "stabilizers", "state_vector", "propagate"]
    for command in commands:
        for flags in (["--nothing"], ["extra"], ["--in"], ["--out"], ["--in", "missing"], ["--in="]):
            add(command, flags, c, None)
        add(command, [], "NOT_A_GATE 0\n", None)
    for command, flags, stdin in [
        ("flatten", ["--dem=1"], c), ("flatten", ["--dem"], c), ("time_reverse", ["--flow", "Z -> Z"], "H 0\n"),
        ("time_reverse", ["--flow", "nonsense"], c), ("time_reverse", ["--flow_file", "missing"], c),
        ("has_flow", [], c), ("has_flow", ["--flow", "Z => Z"], c), ("has_flow", ["--flow", "1 -> rec[-1]"], c),
        ("detecting_regions", ["--targets", "Q"], c), ("detecting_regions", ["--targets", "(a)"], c),
        ("detecting_regions", ["--ticks", "-1"], c), ("coordinates", ["--only", "x"], c),
        ("coordinates", ["--only", "5"], c), ("shortest_error", ["--ignore_ungraphlike_errors", "maybe"], c),
        ("shortest_error", ["--dem", "--canonicalize_circuit_errors"], "error(0.1) L0\n"),
        ("shortest_error", [], c), ("undetectable_errors", [], c),
        ("undetectable_errors", ["--dont_explore_detection_event_sets_with_size_above", "-1",
                                 "--dont_explore_edges_with_degree_above", "2"], c),
        ("sat_problem", ["--quantization", "5"], c), ("sat_problem", ["--format", "other"], c),
        ("export", [], c), ("export", ["--to"], c), ("export", ["--to", "svg"], c), ("export", ["--to", "qasm"], c),
        ("export", ["--to", "qasm", "--open_qasm_version", "1"], c),
        ("export", ["--to", "crumble", "--mark", "missing"], c),
        ("tableau", ["--from", "other"], c), ("tableau", ["--to", "other"], c),
        ("tableau", ["--to", "circuit", "--method", "other"], c), ("tableau", ["--from", "tableau"], c),
        ("tableau", ["--from", "tableau"], "+-xz-\n| ++\n| XX\n"),
        ("tableau", ["--from", "state_vector"], "1,0 0,0 0,0\n"), ("tableau", ["--from", "state_vector"], "a b\n"),
        ("tableau", ["--from", "stabilizers"], "XX\nZI\n"), ("tableau", ["--from", "unitary_matrix"], "1 0\n0\n"),
        ("stabilizers", ["--from", "stabilizers"], "Z\n"), ("state_vector", ["--endian", "middle"], c),
        ("state_vector", [], "M 0\n"), ("propagate", [], c), ("propagate", ["--pauli", "Q"], c),
        ("propagate", ["--pauli", ""], c), ("propagate", ["--pauli", "X"], "M 0\n"),
    ]:
        add(command, flags, stdin, None)
    # The first of a repeated flag is the one taken, as in Stim's commands.
    add("export", ["--to", "quirk", "--to", "crumble"], c, stim.Circuit(c).to_quirk_url() + "\n")
    add("stats", ["--in", "a", "--in", "b"], "",
        "num_qubits 1\nnum_measurements 0\nnum_detectors 0\nnum_observables 0\nnum_ticks 0\nnum_sweep_bits 0\n",
        files={"a": "H 0\n", "b": "H 1\n"})
    add("remove_noise", ["--in", "c.stim", "--out", "o.stim"], "",
        lambda status, out, files: status == 0 and out == "" and files.get("o.stim") == "H 0\n",
        files={"c.stim": "H 0\n"}, reads=("o.stim",))
    add("remove_noise", ["--in=c.stim", "--out=c.stim"], "",
        lambda status, out, files: status == 0 and files.get("c.stim") == "H 0\n",
        files={"c.stim": "X_ERROR(0.1) 0\nH 0\n"}, reads=("c.stim",))


# Running.

def run(program, line, work):
    for name, data in line.files.items():
        (work / name).write_text(data)
    for name in line.reads:
        if name not in line.files:
            (work / name).unlink(missing_ok=True)
    try:
        done = subprocess.run([str(program), *line.argv], input=line.stdin.encode(), capture_output=True, cwd=work,
                              timeout=120)
    except subprocess.TimeoutExpired:
        return "timeout", "", "", {}
    files = {name: (work / name).read_text() for name in line.reads if (work / name).is_file()}
    return done.returncode, done.stdout.decode("utf-8", "replace"), done.stderr.decode("utf-8", "replace"), files


def wrong_with(line, answer):
    status, out, err, files = answer
    if line.want is None:
        if status != 1 or out or not err:
            return f"not refused: status {status}, out {out[:120]!r}, err {err[:200]!r}"
        return None
    if callable(line.want):
        try:
            good = line.want(status, out, files)
        except (ValueError, KeyError) as e:
            return f"unreadable answer ({e}): {out[:200]!r}"
        return None if good else f"status {status}, out {out[:300]!r}, err {err[:200]!r}"
    if status != 0 or out != line.want:
        k = 0
        while k < min(len(out), len(line.want)) and out[k] == line.want[k]:
            k += 1
        return f"status {status}, at byte {k}: {out[max(0, k - 80):k + 80]!r} for " \
               f"{line.want[max(0, k - 80):k + 80]!r}; err {err[:200]!r}"
    return None


def build_lines(args):
    rng = random.Random(SEED)
    for make in (change_lines, flow_lines, understand_lines, weak_lines, export_lines, convert_lines):
        make(args, random.Random(SEED + rng.randrange(1000)))
    return len(LINES)


def text_row(args, programs):
    """Runs every line at 256 bits and judges it; then at the other widths, against the bytes of the first."""
    compared = build_lines(args)
    refusal_lines()
    work = args.work
    wrong = collections.Counter()
    shown = 0
    differ = 0
    for k, line in enumerate(LINES):
        answer = run(programs[256], line, work)
        why = wrong_with(line, answer)
        if why:
            wrong[line.argv[0]] += 1
            if wrong[line.argv[0]] <= 2 and shown < 30:
                shown += 1
                print(f"  WRONG {line.argv} stdin {line.stdin[:300]!r}\n      {why}")
        for width in (64, 128):
            other = run(programs[width], line, work)
            if (other[0], other[1], other[3]) != (answer[0], answer[1], answer[3]):
                differ += 1
                if differ <= 3:
                    print(f"  width {width} differs: {line.argv} stdin {line.stdin[:200]!r}")
    refused = sum(1 for line in LINES if line.want is None)
    print(f"  {len(LINES)} command lines ({compared} compared with Stim's answers, the rest refusals and files), "
          f"{refused} to be refused")
    print("  each command: " + ", ".join(f"{k} {v}" for k, v in sorted(MADE.items())))
    print("  left out by name: " + ", ".join(f"{k} {v}" for k, v in sorted(LEFT.items())))
    few = [k for k, v in MADE.items() if v < MINIMUM]
    if few or len(MADE) != 22:
        print(f"  too few lines for {few}; {len(MADE)} commands of 22")
    if wrong:
        print("  wrong: " + ", ".join(f"{k} {v}" for k, v in sorted(wrong.items())))
    print(f"  {sum(wrong.values())} wrong, {differ} differing between widths")
    return not wrong and not differ and not few and len(MADE) == 22


def help_row(args, programs):
    program = programs[256]
    work = args.work
    link = work / "rattlestim"
    link.unlink(missing_ok=True)
    link.symlink_to(pathlib.Path(program).resolve())

    def out(*argv):
        done = subprocess.run([str(program), *argv], capture_output=True, text=True, cwd=work, timeout=60)
        return done.returncode, done.stdout

    stims = stim_help()
    status, ours = out("help")
    good = status == 0 and ours.startswith(stims)
    added = ours[len(stims):]
    good &= out("--help") == (0, ours) and added == args.added.read_text()
    names = re.findall(r"(?m)^    rattlestim (\w+) +# ", added)
    good &= len(names) == 26 and len(set(names)) == 26
    if not good:
        print(f"  the list is wrong: status {status}, {len(names)} names, added {added[:200]!r}")
    examples = 0
    for name in names:
        status, text = out("help", name)
        if status != 0 or out("--help", name) != (status, text) or out(name, "--help") != (status, text) \
                or out("help", name.upper()) != (status, text) or not text.startswith(f"NAME\n    rattlestim {name}\n"):
            print(f"  help {name}: status {status}")
            good = False
            continue
        block = text.partition("\nEXAMPLE\n")[2].splitlines()
        lines = [l[4:] for l in block]
        if not lines or not lines[0].startswith("$ "):
            print(f"  help {name}: no example")
            good = False
            continue
        done = subprocess.run(["sh", "-c", lines[0][2:]], capture_output=True, text=True, cwd=work, timeout=60,
                              env={**os.environ, "PATH": f"{work.resolve()}:{os.environ['PATH']}"})
        want = "".join(l + "\n" for l in lines[1:])
        examples += 1
        if done.returncode != 0 or done.stdout != want:
            print(f"  the example of {name}: status {done.returncode}, {done.stdout!r} for {want!r}; {done.stderr!r}")
            good = False
    good &= said(program, work)
    print(f"  {len(names)} commands in the list, {examples} examples run")
    return good


def said(program, work):
    """What a user is told who gives a directory, an error model for a circuit, noise to `tableau`, or a flag that is not
    there; and that a blank line in a table of rates is no fault."""
    table = work / "blank.csv"
    table.write_text("kind,qubits,round,rate\n\nbefore_measure,0,,0.25\n\n")
    good = True
    for argv, stdin, status, text in [
        (["stats", "--in", "/"], "", 1, "is a directory"),
        (["flatten"], "error(0.1) D0\n", 1, "Give --dem"),
        (["simplify"], "error(0.1) D0\n", 1, "reads a circuit"),
        (["tableau"], "X_ERROR(0.1) 0\n", 1, "give --ignore_noise"),
        (["noise", "--depol", "0.1"], "M 0\n", 1, "help noise"),
        (["noise", "--table", str(table.resolve()), "--data_qubits", "0"], "M 0\n", 0, "X_ERROR(0.25) 0"),
    ]:
        done = subprocess.run([str(program), *argv], input=stdin, capture_output=True, text=True, cwd=work, timeout=60)
        if done.returncode != status or text not in done.stdout + done.stderr:
            print(f"  {argv}: status {done.returncode}, {done.stdout!r}, {done.stderr!r}")
            good = False
    return good


def stim_help():
    """Stim's own `help`, taken from a process of its own."""
    done = subprocess.run([sys.executable, "-I", "-c", "import stim; stim.main(command_line_args=['help'])"],
                          capture_output=True, text=True, check=True)
    return done.stdout


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("set", choices=["text", "help"])
    parser.add_argument("--cases", type=pathlib.Path, required=True)
    parser.add_argument("--work", type=pathlib.Path, required=True)
    parser.add_argument("--added", type=pathlib.Path, default=HERE / "commands_help_list.txt")
    for width in (64, 128, 256):
        parser.add_argument(f"--program{width}", required=True)
    args = parser.parse_args()
    assert stim.__version__ == "1.16.0", stim.__version__
    programs = {w: pathlib.Path(getattr(args, f"program{w}")).resolve() for w in (64, 128, 256)}
    args.work.mkdir(parents=True, exist_ok=True)
    good = (text_row if args.set == "text" else help_row)(args, programs)
    sys.exit(0 if good else 1)


main()
