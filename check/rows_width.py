# Part of RattleStim. Apache License 2.0; see LICENSE and NOTICE.
"""Row 10 of check.sh: the same bytes at every width (docs/DESIGN.md, D1).

The program is built at 64, 128 and 256 bits. `rattlestim width` must say which each build is, so that three
builds of one width cannot pass. For each of the 120 circuits at a fixed seed and each number of shots, the output
of `detect` must be identical byte for byte at the three widths, and so must the output of `analyze_errors`.

The circuits of EXTRA are checked the same way, `detect` only. The 120 cases use few gates and no probability of
0.02 or more in a measurement, so they do not reach every place that draws random numbers.
"""
import argparse
import pathlib
import subprocess
import sys

CASE_COUNT = 120
WIDTHS = (64, 128, 256)
SEED = 99
SHOTS = (1, 63, 64, 65, 1000, 1024, 1025, 100000)
# The 01 format writes through other code than b8. It is compared too at the shot counts up to this.
SHOTS_01 = 1025

# 300 qubits and 300 detectors, so that rows of the tables are padded differently at each width.
_MANY = " ".join(str(q) for q in range(300))
_DETECTORS = "".join(f"DETECTOR rec[-{k}]\n" for k in range(1, 301))

EXTRA = {
    "many qubits, noisy measurement": f"R {_MANY}\nH {_MANY}\nM(0.001) {_MANY}\n{_DETECTORS}",
    "many qubits, one reset each": f"RX {_MANY}\nM {_MANY}\n{_DETECTORS}MY {_MANY}\n{_DETECTORS}",
    "measurement noise by coin flips": "R 0 1 2\nM(0.1) 0 1 2\nM(0.3) 0 1\nMX(0.02) 2\nDETECTOR rec[-1]\n"
    "DETECTOR rec[-2]\nDETECTOR rec[-3]\nDETECTOR rec[-4]\nDETECTOR rec[-5]\nDETECTOR rec[-6]",
    "measurement noise of a half and more": "M(0.5) 0 1 2\nM(0.7) 0 1\nM(1) 2\nDETECTOR rec[-1]\nDETECTOR rec[-2]\n"
    "DETECTOR rec[-3]\nDETECTOR rec[-4]\nDETECTOR rec[-5]\nDETECTOR rec[-6]",
    "correlated errors": "E(0.2) X0 X1\nELSE_CORRELATED_ERROR(0.6) Y2\nELSE_CORRELATED_ERROR(0.01) Z0 X2\n"
    "E(0.001) X3\nH 0\nM 0 1 2 3\nDETECTOR rec[-1]\nDETECTOR rec[-2]\nDETECTOR rec[-3]\nDETECTOR rec[-4]",
    "Pauli channels": "PAULI_CHANNEL_1(0.1,0.2,0.05) 0 1\nPAULI_CHANNEL_2(0.01,0.02,0,0.3,0,0,0,0,0,0,0,0,0,0,0.001) 0 1 2 3\n"
    "M 0 1 2 3\nDETECTOR rec[-1]\nDETECTOR rec[-2]\nDETECTOR rec[-3]\nDETECTOR rec[-4]",
    "heralded": "HERALDED_ERASE(0.3) 0 1 2\nHERALDED_PAULI_CHANNEL_1(0.1,0.1,0.1,0.1) 0 1\nM 0 1 2\n"
    + "".join(f"DETECTOR rec[-{k}]\n" for k in range(1, 9)),
    "depolarizing, products, loops and feedback": "R 0 1 2 3\nREPEAT 30 {\n    DEPOLARIZE1(0.3) 0 1\n"
    "    DEPOLARIZE2(0.2) 0 1 2 3\n    Y_ERROR(0.6) 2\n    MPP(0.05) X0*X1 Z2*Z3\n    SPP X1*Y2\n    MXX(0.5) 0 2\n"
    "    MR 3\n    CX rec[-1] 0\n    CZ rec[-2] 1\n    MPAD(0.1) 0 1\n    DETECTOR rec[-1] rec[-3]\n"
    "    DETECTOR rec[-4]\n    OBSERVABLE_INCLUDE(1) rec[-5]\n}",
}


def run(program, arguments, path):
    command = ["prlimit", "--as=8000000000", "timeout", "600", str(program), *arguments, "--in", str(path)]
    done = subprocess.run(command, capture_output=True)
    if done.returncode != 0:
        raise RuntimeError(f"exit {done.returncode}: {done.stderr.decode(errors='replace')[:400]}")
    return done.stdout


def compare(programs, arguments, path):
    """The number of bytes, or an error naming the width whose output differs from 256's."""
    outputs = {width: run(program, arguments, path) for width, program in programs.items()}
    for width in WIDTHS:
        if outputs[width] != outputs[256]:
            raise RuntimeError(f"{' '.join(arguments)}: the output at {width} bits differs from that at 256")
    return len(outputs[256])


def detect_calls(shots):
    for fmt in ("b8", "01") if shots <= SHOTS_01 else ("b8",):
        yield ["detect", "--shots", str(shots), "--seed", str(SEED), "--append_observables", "--out_format", fmt]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cases", type=pathlib.Path, required=True)
    parser.add_argument("--work", type=pathlib.Path, required=True)
    for width in WIDTHS:
        parser.add_argument(f"--program{width}", type=pathlib.Path, required=True)
    args = parser.parse_args()
    args.work.mkdir(parents=True, exist_ok=True)
    programs = {width: getattr(args, f"program{width}") for width in WIDTHS}

    for width, program in programs.items():
        if not program.exists():
            sys.exit(f"{program} is not built")
        done = subprocess.run(["prlimit", "--as=8000000000", "timeout", "600", str(program), "width"], capture_output=True)
        if done.returncode != 0 or done.stdout != f"{width}\n".encode():
            sys.exit(f"{program.name} does not say it is built at {width} bits")

    cases = sorted(p for p in args.cases.iterdir() if (p / "circuit.stim").is_file())
    if len(cases) != CASE_COUNT:
        sys.exit(f"expected {CASE_COUNT} cases, found {len(cases)}")
    items = [(case.name, case / "circuit.stim", True) for case in cases]
    for k, (name, text) in enumerate(EXTRA.items()):
        path = args.work / f"extra{k}.stim"
        path.write_text(text + "\n")
        items.append((name, path, False))

    failures = []
    compared = 0
    for name, path, analyze in items:
        try:
            for shots in SHOTS:
                for arguments in detect_calls(shots):
                    if compare(programs, arguments, path) == 0:
                        raise RuntimeError(f"{' '.join(arguments)}: no output at all")
                    compared += 1
            if analyze:
                compare(programs, ["analyze_errors", "--fold_loops"], path)
                compared += 1
        except RuntimeError as error:
            failures.append(f"{name}: {error}")
            if len(failures) >= 10:
                break
    for line in failures:
        print(line)
    if failures:
        print(f"{len(failures)} circuits failed" + (" (stopped at 10)" if len(failures) >= 10 else ""))
        return 1
    print(f"{compared} outputs are the same bytes at 64, 128 and 256 bits")
    return 0


if __name__ == "__main__":
    sys.exit(main())
