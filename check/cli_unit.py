# Part of RattleStim. Apache License 2.0; see LICENSE and NOTICE.
"""Row 1 of check_cli.sh. Runs every unit test program of ours and holds their names against Stim's own test files:
every test of every `*.test.cc` outside `diagram` must have run and passed under Stim's name, a
TEST_EACH_WORD_SIZE_W at 64, 128 and 256 bits. The files are found by looking. A test is left out only by name, in
the table below, with the reason."""
import argparse
import pathlib
import re
import subprocess
import sys

# Stim's tests that the port does not run: name -> why. Nothing else may be missing.
LEFT_OUT = {
    # cmd/command_diagram.test.cc: the diagram command. `diagram` is not ported; the command refuses it.
    **{f"command_diagram.{n}": "`diagram` is not ported to RattleStim" for n in (
        "run_captured_stim_main", "run_captured_stim_main_detector_slice", "run_captured_stim_main_timeline_ticking",
        "run_captured_stim_main_works_various_arguments", "warn_about_noiseless_match_graphs")},
    # mem/fixed_cap_vector.test.cc and mem/monotonic_buffer.test.cc: C++ containers the port does not have.
    **{f"FixedCapVector.{n}": "the port has no FixedCapVector; it uses Vec" for n in (
        "basic_usage", "push_pop", "ordering", "str")},
    **{n: "the port has no MonotonicBuffer or PointerRange; it uses Vec and slices" for n in (
        "pointer_range.equality", "monotonic_buffer.append_tail", "monotonic_buffer.ensure_available")},
}


def stim_tests(stim):
    """Stim's tests outside `diagram`: (name, has a width, file)."""
    root = stim / "src/stim"
    for path in sorted(root.rglob("*.test.cc")):
        file = path.relative_to(root).as_posix()
        if file.startswith("diagram/"):
            continue
        for match in re.finditer(r"^\s*TEST(_EACH_WORD_SIZE_W)?\(\s*(\w+),\s*(\w+)", path.read_text(), re.MULTILINE):
            yield f"{match.group(2)}.{match.group(3)}", bool(match.group(1)), file


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--stim", type=pathlib.Path, required=True)
    parser.add_argument("--program", action="append", required=True, help="NAME=PATH")
    parser.add_argument("--log", type=pathlib.Path, required=True)
    args = parser.parse_args()

    ran, log, failures = set(), "", []
    for item in args.program:
        name, path = item.split("=", 1)
        if not pathlib.Path(path).exists():
            sys.exit(f"{path} is not built")
        done = subprocess.run([path], capture_output=True, text=True)
        log += f"== {name}\n" + done.stdout + done.stderr
        args.log.write_text(log)
        names = [line.strip() for line in done.stdout.splitlines() if line.startswith("  ")]
        if done.returncode != 0:
            print(done.stdout[-600:] + done.stderr[-600:])
            failures.append(f"the unit tests of {name} exit {done.returncode}")
            names = names[:-1]  # the last one printed is the one that failed
        ran.update(names)

    wanted, missing, files, seen = 0, [], {}, set()
    for test, wide, file in stim_tests(args.stim):
        seen.add(test)
        if test in LEFT_OUT:
            continue
        wanted += 1
        names = [f"{test}<{w}>" for w in (64, 128, 256)] if wide else [test]
        if not all(n in ran for n in names):
            missing.append(test)
            files[file] = files.get(file, 0) + 1

    failures += [f"left out by name but not a test of Stim: {t}" for t in LEFT_OUT if t not in seen]
    failures += [f"left out by name but it ran: {t}" for t in LEFT_OUT
                 if t in ran or any(f"{t}<{w}>" in ran for w in (64, 128, 256))]
    if missing:
        for file, count in sorted(files.items()):
            print(f"  {count:4} missing in {file}")
        args.log.write_text(log + "== missing\n" + "".join(f"{t}\n" for t in missing))
        failures.append(f"{len(missing)} of {wanted} tests of Stim did not run, the first: {missing[:8]}")
    if failures:
        sys.exit("\n".join(failures))
    print(f"all {wanted} wanted tests of Stim ran and passed; {len(LEFT_OUT)} left out by name")


main()
