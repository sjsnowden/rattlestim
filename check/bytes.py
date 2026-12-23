# Part of RattleStim. Apache License 2.0; see LICENSE and NOTICE.
"""The bytes rattlestim writes for the 120 cases at a fixed seed, against stored hashes.

    python3 -I check/bytes.py --program build/rattlestim            # compare
    python3 -I check/bytes.py --program build/rattlestim --write    # regenerate check/bytes.sha256

Regenerate only when a change is meant to alter the random stream, in a commit of its own that says so.
"""
import argparse
import hashlib
import pathlib
import subprocess
import sys

SEED = 99
SHOTS = (700, 2000)  # one batch of 700, and batches of 1024 and 976

args = argparse.ArgumentParser()
args.add_argument("--program", required=True)
args.add_argument("--cases", default=str(pathlib.Path(__file__).resolve().parent / "cases"))
args.add_argument("--write", action="store_true")
args = args.parse_args()

cases = sorted(p for p in pathlib.Path(args.cases).iterdir() if (p / "circuit.stim").is_file())
if len(cases) != 120:
    sys.exit(f"expected 120 cases, found {len(cases)}")
lines = []
for case in cases:
    for shots in SHOTS:
        run = subprocess.run(
            [args.program, "detect", "--shots", str(shots), "--seed", str(SEED), "--append_observables",
             "--out_format", "b8", "--in", str(case / "circuit.stim")], capture_output=True)
        if run.returncode != 0:
            sys.exit(f"{case.name}: exit {run.returncode}: {run.stderr.decode()}")
        lines.append(f"{hashlib.sha256(run.stdout).hexdigest()} {shots} {case.name}")

stored = pathlib.Path(__file__).with_name("bytes.sha256")
if args.write:
    stored.write_text("\n".join(lines) + "\n")
    print(f"wrote {len(lines)} hashes")
    sys.exit(0)
want = stored.read_text().split("\n")[:-1]
differ = sorted(set(want) ^ set(lines))
if differ:
    sys.exit(f"FAIL: {len(set(lines) - set(want))} of {len(lines)} outputs differ, e.g. {differ[0][65:]}")
print(f"PASS: {len(lines)} outputs have the stored bytes")
