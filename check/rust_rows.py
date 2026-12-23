# Part of RattleStim. Apache License 2.0; see LICENSE and NOTICE.
"""Holds the ordinary Rust build to the Rattle build: the same output and exit status for the same command line."""
import argparse
import collections
import pathlib
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

SHAPES = [("surface_code", "rotated_memory_x"), ("repetition_code", "memory"), ("color_code", "memory_xyz")]
CAP = ["prlimit", "--as=8000000000", "timeout", "120"]


def command_lines(cases):
    """Each command on each case, whole help texts, generated circuits, and command lines that are refused."""
    for case in sorted(cases.glob("*/circuit.stim")):
        model = case.with_name("model.dem")
        for n, shots in enumerate(("1", "1000", "1025")):
            yield ["sample", "--shots", shots, "--seed", str(n), "--out_format", ("01", "b8", "hits")[n], "--in", case]
            yield ["detect", "--shots", shots, "--seed", str(n), "--out_format", ("dets", "b8", "r8")[n],
                   "--append_observables", "--in", case]
            yield ["sample_dem", "--shots", shots, "--seed", str(n), "--out_format", ("01", "b8", "dets")[n], "--in", model]
        yield ["analyze_errors", "--in", case]
        yield ["analyze_errors", "--fold_loops", "--in", case]
        yield ["explain_errors", "--single", "--in", case]
    for topic in ("", "gates", "formats", "commands", "CX", "sample", "b8"):
        yield ["help"] + [topic] * bool(topic)
    for code, task in SHAPES:
        for distance in ("3", "5", "4", "0"):
            yield ["gen", "--code", code, "--task", task, "--distance", distance, "--rounds", "3"]
    yield ["sample", "--shots", "-1"]
    yield ["detect", "--in", "no/such/file"]
    yield ["nothing"]


def run(program, line):
    done = subprocess.run([*CAP, str(program), *map(str, line)], capture_output=True, stdin=subprocess.DEVNULL)
    return done.returncode, done.stdout, done.stderr


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--rattle", type=pathlib.Path, required=True)
    parser.add_argument("--rust", type=pathlib.Path, required=True)
    parser.add_argument("--cases", type=pathlib.Path, required=True)
    args = parser.parse_args()
    lines = list(command_lines(args.cases))
    if len(lines) < 1000:
        sys.exit(f"only {len(lines)} command lines: are the cases in {args.cases}?")
    with ThreadPoolExecutor(4) as pool:
        differ = [line for line, same in zip(lines, pool.map(lambda l: run(args.rattle, l) == run(args.rust, l), lines))
                  if not same]
    for line in differ[:5]:
        print("  differs:", *line)
    print(f"{len(lines)} command lines, {len(differ)} differ:", dict(collections.Counter(l[0] for l in lines)))
    sys.exit(bool(differ))


main()
