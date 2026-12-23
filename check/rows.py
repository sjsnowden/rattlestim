# Part of RattleStim. Apache License 2.0; see LICENSE and NOTICE.
"""Rows 3, 4 and 5 of check.sh: build/rattlestim against Stim 1.16.0 on the stored cases.

The program is run as `rattlestim detect`, with the arguments of `stim detect`. Stim is the reference and is
asked through its Python module.
"""
import argparse
import math
import pathlib
import subprocess
import sys

import numpy as np
import stim

CASE_COUNT = 120

# Row 4: this many faults for each circuit.
FAULTS = 30
FAULT_SHOTS = 64

# Row 3.
NOISELESS_SHOTS = 256

# Row 5. The two samplers have their own seeds, since their random streams differ.
NOISY_SHOTS = 100_000
RATTLE_SEED = 20261222
STIM_SEED = 1160
# A detector (or observable) that fired k_r times in ours and k_s times in Stim's, out of NOISY_SHOTS each,
# passes when |k_r - k_s| <= SIGMAS * sqrt(2 * NOISY_SHOTS * p * (1 - p)) + SLACK, with p = (k_r + k_s) / (2 * NOISY_SHOTS).
SIGMAS = 6.0
SLACK = 3


def run_program(args, text_path, shots, seed, out_format, width):
    """Runs `rattlestim detect` and returns a bool array of shape (shots, width)."""
    command = [
        "prlimit", "--as=8000000000", "timeout", "600", str(args.program), "detect",
        "--shots", str(shots), "--seed", str(seed), "--append_observables",
        "--out_format", out_format, "--in", str(text_path),
    ]
    done = subprocess.run(command, capture_output=True)
    if done.returncode != 0:
        raise RuntimeError(f"exit {done.returncode}: {done.stderr.decode(errors='replace')[:400]}")
    data = done.stdout
    if out_format == "01":
        lines = data.split(b"\n")
        if len(lines) != shots + 1 or lines[-1] != b"" or any(len(line) != width for line in lines[:-1]):
            raise RuntimeError(f"expected {shots} lines of {width} bits")
        raw = np.frombuffer(b"".join(lines[:-1]), dtype=np.uint8).reshape(shots, width)
        if ((raw != ord("0")) & (raw != ord("1"))).any():
            raise RuntimeError("output holds something other than 0 and 1")
        return raw == ord("1")
    step = (width + 7) // 8
    if len(data) != shots * step:
        raise RuntimeError(f"expected {shots * step} bytes of b8, got {len(data)}")
    raw = np.frombuffer(data, dtype=np.uint8).reshape(shots, step)
    return np.unpackbits(raw, axis=1, count=width, bitorder="little").astype(bool)


def stim_sample(circuit, shots, seed):
    return circuit.compile_detector_sampler(seed=seed).sample(shots, append_observables=True)


def noiseless(args, name, circuit, path):
    """Row 3."""
    quiet = circuit.without_noise()
    text = args.work / "circuit.stim"
    text.write_text(str(quiet) + "\n")
    width = quiet.num_detectors + quiet.num_observables
    ours = run_program(args, text, NOISELESS_SHOTS, RATTLE_SEED, "01", width)
    theirs = stim_sample(quiet, NOISELESS_SHOTS, STIM_SEED)
    if ours[:, : quiet.num_detectors].any():
        return f"{int(ours[:, : quiet.num_detectors].sum())} detection events without noise"
    if (ours != theirs).any():
        return "observables disagree with Stim's"
    return None


def fault_list(flat):
    """The stated list: for k in 0..FAULTS-1, the Pauli XYZ[k % 3] with probability 1, before the instruction at
    position floor((k + 1/2) * n / FAULTS) of the flattened noiseless circuit's n instructions, on the qubit at
    index 7k (mod the count) of the sorted qubits that any instruction but QUBIT_COORDS acts on."""
    lines = str(flat).splitlines()
    qubits = sorted({
        t.value
        for ins in flat
        if ins.name not in ("QUBIT_COORDS", "DETECTOR", "OBSERVABLE_INCLUDE", "TICK", "SHIFT_COORDS")
        for t in ins.targets_copy()
    })
    for k in range(FAULTS):
        position = int((k + 0.5) * len(lines) / FAULTS)
        fault = f"{'XYZ'[k % 3]}_ERROR(1) {qubits[(7 * k) % len(qubits)]}"
        yield f"{fault} before line {position}", "\n".join(lines[:position] + [fault] + lines[position:]) + "\n"


def faults(args, name, circuit, path):
    """Row 4."""
    flat = circuit.without_noise().flattened()
    width = flat.num_detectors + flat.num_observables
    text = args.work / "circuit.stim"
    for label, source in fault_list(flat):
        text.write_text(source)
        theirs = stim_sample(stim.Circuit(source), FAULT_SHOTS, STIM_SEED)
        if (theirs != theirs[0]).any():
            raise RuntimeError(f"{label}: Stim's own flips vary from shot to shot")
        ours = run_program(args, text, FAULT_SHOTS, RATTLE_SEED, "01", width)
        args.flipping += bool(theirs[0].any())
        args.total_faults += 1
        if (ours != theirs).any():
            bad = np.flatnonzero((ours != theirs).any(axis=0))
            return f"{label}: flips differ from Stim's at bits {bad[:8].tolist()}"
    return None


def noisy(args, name, circuit, path):
    """Row 5, on the case's file as it is."""
    width = circuit.num_detectors + circuit.num_observables
    ours = run_program(args, path, NOISY_SHOTS, RATTLE_SEED, "b8", width).sum(axis=0)
    theirs = stim_sample(circuit, NOISY_SHOTS, STIM_SEED).sum(axis=0)
    pooled = (ours + theirs) / (2 * NOISY_SHOTS)
    bound = SIGMAS * np.sqrt(2 * NOISY_SHOTS * pooled * (1 - pooled)) + SLACK
    gap = np.abs(ours.astype(np.int64) - theirs.astype(np.int64))
    args.compared += width
    sigma = np.sqrt(2 * NOISY_SHOTS * pooled * (1 - pooled))
    args.worst = max(args.worst, float(np.max(gap / np.maximum(sigma, 1.0))))
    bad = np.flatnonzero(gap > bound)
    if bad.size:
        i = int(bad[0])
        return f"{bad.size} bits out of bounds; bit {i}: ours {int(ours[i])}, Stim's {int(theirs[i])}"
    return None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("row", choices=["noiseless", "faults", "noisy"])
    parser.add_argument("--cases", type=pathlib.Path, required=True)
    parser.add_argument("--program", type=pathlib.Path, required=True)
    parser.add_argument("--work", type=pathlib.Path, required=True)
    args = parser.parse_args()
    args.work.mkdir(parents=True, exist_ok=True)
    args.flipping = args.total_faults = args.compared = 0
    args.worst = 0.0

    if stim.__version__ != "1.16.0":
        sys.exit(f"the reference is Stim 1.16.0, not {stim.__version__}")
    if not args.program.exists():
        sys.exit(f"{args.program} is not built")
    paths = sorted(args.cases.glob("*/circuit.stim"))
    if len(paths) != CASE_COUNT:
        sys.exit(f"expected {CASE_COUNT} cases, found {len(paths)}")

    check = {"noiseless": noiseless, "faults": faults, "noisy": noisy}[args.row]
    failures = []
    for path in paths:
        name = path.parent.name
        try:
            problem = check(args, name, stim.Circuit(path.read_text()), path)
        except Exception as error:
            problem = str(error)
        if problem is not None:
            failures.append(f"{name}: {problem}")
            if len(failures) >= 10:
                break
    for line in failures:
        print(line)
    if args.row == "faults":
        print(f"{args.total_faults} faults tried, {args.flipping} of them flip something")
    if args.row == "noisy":
        print(f"{args.compared} rates compared, the largest gap {args.worst:.2f} sigma, the bound {SIGMAS}")
    if failures:
        print(f"{len(failures)} circuits failed" + (" (stopped at 10)" if len(failures) >= 10 else ""))
        return 1
    print(f"{len(paths)} circuits agree")
    return 0


if __name__ == "__main__":
    sys.exit(main())
