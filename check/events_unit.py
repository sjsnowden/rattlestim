# Part of RattleStim. Apache License 2.0; see LICENSE and NOTICE.
"""Row 2 of check_events.sh. Runs the unit tests of this part of the port ports and holds their names against Stim's own test
files: every TEST_EACH_WORD_SIZE_W of the files below must have run at 64, 128 and 256 bits, under the same name,
and every plain TEST must have run once.

`transform_without_feedback.test.cc` and `frame_simulator_util.test.cc` are listed with their neighbours:
`m2d --ran_without_feedback` needs the first, and the whole `detect` command the second."""
import argparse
import pathlib
import re
import subprocess
import sys

FILES = [
    "io/measure_record_reader.test.cc",
    "io/sparse_shot.test.cc",
    "simulators/measurements_to_detection_events.test.cc",
    "simulators/dem_sampler.test.cc",
    "simulators/frame_simulator_util.test.cc",
    "util_top/transform_without_feedback.test.cc",
    "cmd/command_m2d.test.cc",
    "cmd/command_convert.test.cc",
    "cmd/command_sample_dem.test.cc",
    "cmd/command_detect.test.cc",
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
