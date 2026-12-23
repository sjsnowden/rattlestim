# Part of RattleStim. Apache License 2.0; see LICENSE and NOTICE.
"""Row 2 of check_sample.sh. Runs the unit tests of the sampling part of the port ports and holds their names against Stim's own test
files: every TEST_EACH_WORD_SIZE_W of the files below must have run at 64, 128 and 256 bits, under the same name,
and every plain TEST must have run once.

`frame_simulator_util.test.cc` is not listed: all its tests sample detection events, which check_events.sh
covers. `measure_record_batch.test.cc` is listed because the writing methods it tests are used here."""
import argparse
import pathlib
import re
import subprocess
import sys

FILES = [
    "simulators/tableau_simulator.test.cc",
    "simulators/vector_simulator.test.cc",
    "util_top/reference_sample_tree.test.cc",
    "io/measure_record.test.cc",
    "io/measure_record_writer.test.cc",
    "io/measure_record_batch.test.cc",
    "io/measure_record_batch_writer.test.cc",
    "cmd/command_sample.test.cc",
]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--stim", type=pathlib.Path, required=True)
    parser.add_argument("--program", type=pathlib.Path, required=True)
    parser.add_argument("--log", type=pathlib.Path, required=True)
    args = parser.parse_args()
    if not args.program.exists():
        sys.exit(f"{args.program} is not built")

    wanted = []
    for name in FILES:
        text = (args.stim / "src/stim" / name).read_text()
        for match in re.finditer(r"^TEST(_EACH_WORD_SIZE_W)?\((\w+),\s*(\w+)", text, re.MULTILINE):
            test = f"{match.group(2)}.{match.group(3)}"
            if match.group(1):
                wanted += [f"{test}<{w}>" for w in (64, 128, 256)]
            else:
                wanted.append(test)

    done = subprocess.run([str(args.program)], capture_output=True, text=True)
    args.log.write_text(done.stdout + done.stderr)
    ran = {line.strip() for line in done.stdout.splitlines() if line.startswith("  ")}
    if done.returncode != 0:
        print(done.stdout[-600:] + done.stderr[-600:])
        sys.exit(f"the unit tests exit {done.returncode}")
    missing = [test for test in wanted if test not in ran]
    if missing:
        sys.exit(f"{len(missing)} of {len(wanted)} tests did not run, the first: {missing[:8]}")
    print(f"{len(ran)} tests passed, among them all {len(wanted)} from Stim's {len(FILES)} test files")


main()
