# Part of RattleStim. Apache License 2.0; see LICENSE and NOTICE.
"""Row 2 of check_search.sh. Runs the unit tests of the search part ports and holds their names against Stim's own
test files: every TEST of the files below must have run, and every test of error_analyzer.test.cc that asks for
errors to be split, or calls what splits them. A test of error_analyzer has run if a name is its name, or its
name and the number of one of its cases."""
import argparse
import pathlib
import re
import subprocess
import sys

FILES = [
    "search/graphlike/algo.test.cc",
    "search/graphlike/edge.test.cc",
    "search/graphlike/graph.test.cc",
    "search/graphlike/node.test.cc",
    "search/graphlike/search_state.test.cc",
    "search/hyper/algo.test.cc",
    "search/hyper/edge.test.cc",
    "search/hyper/graph.test.cc",
    "search/hyper/node.test.cc",
    "search/hyper/search_state.test.cc",
    "search/sat/wcnf.test.cc",
    "util_bot/error_decomp.test.cc",
]

# A call that splits: `.decompose_errors = true`, the helpers, or `true` as the first argument after the circuit.
SPLITS = re.compile(r"decompose_errors = true|brute_force_decomposition|is_graphlike"
                    r"|circuit_to_detector_error_model\(\s*(?:Circuit\(\s*\x00\s*\)|[\w.]+),\s*true\b")


def names(path):
    """(name, body) for each test. Raw strings are blanked first, so that no circuit's text is read as code."""
    text = re.sub(r'R"([A-Za-z]*)\((.*?)\)\1"', "\x00", path.read_text(), flags=re.S)
    text = re.sub(r"//[^\n]*", "", text)
    found = list(re.finditer(r"^TEST(?:_EACH_WORD_SIZE_W)?\(\s*(\w+),\s*(\w+)", text, re.MULTILINE))
    for k, m in enumerate(found):
        end = found[k + 1].start() if k + 1 < len(found) else len(text)
        yield f"{m.group(1)}.{m.group(2)}", text[m.end():end]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--stim", type=pathlib.Path, required=True)
    parser.add_argument("--program", type=pathlib.Path, required=True)
    parser.add_argument("--log", type=pathlib.Path, required=True)
    args = parser.parse_args()
    if not args.program.exists():
        sys.exit(f"{args.program} is not built")

    wanted = [name for file in FILES for name, _ in names(args.stim / "src/stim" / file)]
    splitting = [name for name, body in names(args.stim / "src/stim/simulators/error_analyzer.test.cc")
                 if SPLITS.search(body)]

    done = subprocess.run([str(args.program)], capture_output=True, text=True)
    args.log.write_text(done.stdout + done.stderr)
    ran = {line.strip() for line in done.stdout.splitlines() if line.startswith("  ")}
    if done.returncode != 0:
        print(done.stdout[-600:] + done.stderr[-600:])
        sys.exit(f"the unit tests exit {done.returncode}")
    cases = {re.sub(r" \d+$", "", name) for name in ran}
    missing = [test for test in wanted if test not in ran] + [test for test in splitting if test not in cases]
    if missing:
        sys.exit(f"{len(missing)} of {len(wanted) + len(splitting)} tests did not run, the first: {missing[:8]}")
    print(f"{len(ran)} tests passed, among them all {len(wanted)} of the ported files and the {len(splitting)} of "
          f"error_analyzer that split errors")


main()
