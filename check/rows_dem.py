# Part of RattleStim. Apache License 2.0; see LICENSE and NOTICE.
"""Rows 7, 8 and 9 of check.sh: build/rattlestim against Stim 1.16.0 on the stored cases.

Row 7 runs `rattlestim dem --in model.dem`, which reads a detector error model and writes it back.
Rows 8 and 9 run `rattlestim analyze_errors --fold_loops --in circuit.stim`, with the arguments of
`stim analyze_errors`. Loops are folded because the stored models were made with
`stim.Circuit.detector_error_model`, which folds them.
"""
import argparse
import collections
import pathlib
import subprocess
import sys

import stim

CASE_COUNT = 120


def run_program(args, arguments, path):
    command = ["prlimit", "--as=8000000000", "timeout", "600", str(args.program), *arguments, "--in", str(path)]
    return subprocess.run(command, capture_output=True)


def output_of(args, arguments, path):
    done = run_program(args, arguments, path)
    if done.returncode != 0:
        raise RuntimeError(f"exit {done.returncode}: {done.stderr.decode(errors='replace')[:400]}")
    return done.stdout.decode()


def roundtrip(args, case):
    """Row 7."""
    original = stim.DetectorErrorModel((case / "model.dem").read_text())
    ours = stim.DetectorErrorModel(output_of(args, ["dem"], case / "model.dem"))
    if ours != original:
        return "the model read back differs from the original"
    return None


def mechanisms(model):
    """Every `error` of the flattened model: its set of targets and its probability, counted with repeats."""
    found = collections.Counter()
    for instruction in model.flattened():
        if instruction.type == "error":
            targets = instruction.targets_copy()
            if any(t.is_separator() for t in targets):
                raise RuntimeError("a decomposed error")
            names = sorted(str(t) for t in targets)
            if len(set(names)) != len(names):
                raise RuntimeError("a target is named twice")
            found[(tuple(names), instruction.args_copy()[0])] += 1
    return found


def analyze(args, case):
    """Row 8."""
    stored_text = (case / "model.dem").read_text()
    text = output_of(args, ["analyze_errors", "--fold_loops"], case / "circuit.stim")
    theirs = mechanisms(stim.DetectorErrorModel(stored_text))
    ours = mechanisms(stim.DetectorErrorModel(text))
    args.compared += sum(theirs.values())
    args.same_model += stim.DetectorErrorModel(text) == stim.DetectorErrorModel(stored_text)
    if ours == theirs:
        return None
    missing, extra = theirs - ours, ours - theirs
    probabilities = {key: p for key, p in extra}
    gaps = [abs(p - probabilities[key]) for key, p in missing if key in probabilities]
    return (f"{sum(missing.values())} of Stim's mechanisms are not ours and {sum(extra.values())} of ours are not "
            f"Stim's; the largest difference in probability between mechanisms on the same targets "
            f"{max(gaps, default=0.0)!r}")


# Row 9: circuits that Stim 1.16.0 refuses to analyse with its default options.
REFUSALS = {
    "gauge detector": "R 0\nH 0\nM 0\nDETECTOR rec[-1]",
    "gauge observable": "R 0\nH 0\nM 0\nOBSERVABLE_INCLUDE(0) rec[-1]",
    "gauge at the start": "MX 0\nDETECTOR rec[-1]",
    "gauge at a reset": "H 0\nR 0\nM 0\nDETECTOR rec[-1]\nH 1\nCX 1 0\nM 0 1\nDETECTOR rec[-1]",
    "gauge in a loop": "R 0\nREPEAT 100 {\n    H 0\n    M 0\n    DETECTOR rec[-1]\n}",
    "gauge of a product": "MPP X0\nMPP Z0\nMPP X0\nDETECTOR rec[-1] rec[-3]",
    "anti-Hermitian product": "MPP X0*Z0",
    "over-mixing DEPOLARIZE1": "DEPOLARIZE1(0.8) 0\nM 0\nDETECTOR rec[-1]",
    "over-mixing DEPOLARIZE2": "DEPOLARIZE2(0.95) 0 1\nM 0 1\nDETECTOR rec[-1]",
    "PAULI_CHANNEL_1 with no independent form": "PAULI_CHANNEL_1(0.3, 0.3, 0) 0\nM 0\nDETECTOR rec[-1]",
    "PAULI_CHANNEL_2": "PAULI_CHANNEL_2(0.01,0.02,0,0,0,0,0,0,0,0,0,0,0,0,0) 0 1\nM 0\nDETECTOR rec[-1]",
    "ELSE_CORRELATED_ERROR": "E(0.1) X0\nELSE_CORRELATED_ERROR(0.1) X1\nM 0 1\nDETECTOR rec[-1]",
    "ELSE_CORRELATED_ERROR alone": "ELSE_CORRELATED_ERROR(0.1) X0\nM 0\nDETECTOR rec[-1]",
    "HERALDED_ERASE": "HERALDED_ERASE(0.1) 0\nDETECTOR rec[-1]",
    "HERALDED_PAULI_CHANNEL_1": "HERALDED_PAULI_CHANNEL_1(0.1, 0.1, 0, 0) 0\nDETECTOR rec[-1]",
    "detector before any measurement": "DETECTOR rec[-1]",
    "observable before any measurement": "M 0\nOBSERVABLE_INCLUDE(0) rec[-2]",
    "not a circuit": "NOT_A_GATE 0",
}


def refusal(args, label, source):
    """Row 9. A refusal is exit status 1 with a message and no model."""
    try:
        stim.Circuit(source).detector_error_model()
    except (ValueError, IndexError):
        pass
    else:
        raise RuntimeError("Stim does not refuse this circuit")
    path = args.work / "refused.stim"
    path.write_text(source + "\n")
    done = run_program(args, ["analyze_errors", "--fold_loops"], path)
    if done.returncode != 1:
        return f"exit {done.returncode}, not a refusal: {done.stderr.decode(errors='replace')[:200]!r}"
    if not done.stderr.strip() or done.stdout:
        return "no message, or a model was written"
    return None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("row", choices=["roundtrip", "analyze", "refusals"])
    parser.add_argument("--cases", type=pathlib.Path, required=True)
    parser.add_argument("--program", type=pathlib.Path, required=True)
    parser.add_argument("--work", type=pathlib.Path, required=True)
    args = parser.parse_args()
    args.work.mkdir(parents=True, exist_ok=True)
    args.compared = args.same_model = 0

    if stim.__version__ != "1.16.0":
        sys.exit(f"the reference is Stim 1.16.0, not {stim.__version__}")
    if not args.program.exists():
        sys.exit(f"{args.program} is not built")

    if args.row == "refusals":
        # Without this, a program that refuses everything would pass.
        control = args.work / "control.stim"
        control.write_text("X_ERROR(0.25) 0\nM 0\nDETECTOR rec[-1]\n")
        done = run_program(args, ["analyze_errors", "--fold_loops"], control)
        if done.returncode != 0 or stim.DetectorErrorModel(done.stdout.decode()) != stim.DetectorErrorModel("error(0.25) D0"):
            print("the program does not analyse the control circuit")
            return 1
        items = list(REFUSALS.items())
        check = lambda item: (item[0], refusal(args, *item))
    else:
        cases = sorted(path.parent for path in args.cases.glob("*/circuit.stim"))
        if len(cases) != CASE_COUNT:
            sys.exit(f"expected {CASE_COUNT} cases, found {len(cases)}")
        items = cases
        one = {"roundtrip": roundtrip, "analyze": analyze}[args.row]
        check = lambda case: (case.name, one(args, case))

    failures = []
    for item in items:
        try:
            name, problem = check(item)
        except Exception as error:
            name, problem = getattr(item, "name", None) or item[0], str(error)
        if problem is not None:
            failures.append(f"{name}: {problem}")
    for line in failures[:10]:
        print(line)
    if args.row == "analyze":
        print(f"{args.compared} mechanisms compared; {args.same_model} models equal Stim's in every instruction")
    if failures:
        print(f"{len(failures)} of {len(items)} failed")
        return 1
    print(f"all {len(items)} agree" if args.row != "refusals" else f"all {len(items)} refused")
    return 0


if __name__ == "__main__":
    sys.exit(main())
