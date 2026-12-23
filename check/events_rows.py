# Part of RattleStim. Apache License 2.0; see LICENSE and NOTICE.
"""Rows 3 to 11 of check_events.sh. The expected answers are Stim 1.16.0's.

    readers   files Stim wrote are read to the same bits, and damaged ones are refused where Stim refuses them
    convert   between every pair of formats, with every way of saying what the bits are
    m2d       detection events of the 120 circuits and RANDOM_M2D random ones, with every option
    replay    `sample_dem --replay_err_in` on the 120 models and random ones
    random    `sample_dem` has Stim's law, and `--err_out` replayed gives what was written beside it
    detect    every option of `detect`: Stim's bytes where results are certain, its law where they are not
    widths    `sample_dem` and `detect` give the same bytes at 64, 128 and 256 bits (rule D1)
    seeded    `sample_dem` gives Stim's bytes for a seed
    d1        the build that draws as rule D1 says instead (feature `d1_dem_draw`)

A program given as the word STIM is Stim itself, which is how each row's generator is tried before there is
anything to compare it with.
"""
import argparse
import atexit
import collections
import json
import pathlib
import random
import re
import subprocess
import sys
import types

import numpy as np
import stim



def circuit_generators():
    """The definitions of sample_rows.py. That file runs itself when imported and does not change, so it is read
    without its last line."""
    path = pathlib.Path(__file__).resolve().parent / "sample_rows.py"
    source, last = path.read_text().rstrip().rsplit("\n", 1)
    assert last == "main()"
    module = types.ModuleType("sample_rows")
    exec(compile(source, str(path), "exec"), module.__dict__)
    return module


sample_rows = circuit_generators()

WIDTHS = (64, 128, 256)
SEED = 20261222
CASE_COUNT = 120
FORMATS = ["01", "b8", "r8", "ptb64", "hits", "dets"]

RANDOM_M2D = 300
RANDOM_MODELS = 150
SMALL_MODELS = 100
CERTAIN_DETERMINED = 100

# Random rows. Each model or circuit is sampled LAW_SHOTS times by each program. The first FIRST shots and the rest
# are compared apart, and a rate passes if the two programs differ by at most SIGMAS standard deviations of the
# difference of two such rates (at the pooled rate), plus SLACK shots.
LAW_SHOTS = 100000
FIRST = 1024
SIGMAS = 6.0
SLACK = 3

WIDTH_SHOTS = (1, 63, 64, 65, 1000, 1024, 1025, 1088, 100000)
WIDTH_SEED = 99


# Running the two programs.

WORKER = """
import json, os, sys, stim
reply = os.fdopen(os.dup(1), "w")
os.dup2(os.open(os.devnull, os.O_WRONLY), 1)
os.dup2(1, 2)
for line in sys.stdin:
    try:
        code = stim.main(command_line_args=json.loads(line))
    except Exception:
        code = 1
    print(code, file=reply, flush=True)
"""


class Stim:
    """Stim's command line in a process of its own, so that a crash in it ends neither the check nor our side."""

    def __init__(self):
        self.process = None

    def __call__(self, arguments):
        if self.process is None or self.process.poll() is not None:
            self.process = subprocess.Popen(
                ["prlimit", "--as=8000000000", sys.executable, "-I", "-c", WORKER],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        self.process.stdin.write(json.dumps([str(a) for a in arguments]) + "\n")
        self.process.stdin.flush()
        answer = self.process.stdout.readline()
        return int(answer) if answer else -1

    def close(self):
        if self.process is not None and self.process.poll() is None:
            self.process.stdin.close()
            self.process.wait()


STIM = Stim()
atexit.register(STIM.close)


def outcome(program, arguments, work, tag, outputs=("--out",)):
    """Runs one command. `outputs` are the flags that name a file to be written. Returns the exit code and the bytes
    of each file (None if it was not made)."""
    paths = []
    extra = []
    for flag in outputs:
        path = work / f"{tag}{flag.replace('-', '')}"
        path.unlink(missing_ok=True)
        paths.append(path)
        extra += [flag, str(path)]
    arguments = [str(a) for a in arguments] + extra
    if str(program) == "STIM":
        if "--ran_without_feedback" in arguments:
            # Stim 1.16.0 refuses feedback written with XCZ or YCZ here, which was fixed after it. It is given the same
            # feedback written with CX or CY; ours reads the circuit as it is.
            at = arguments.index("--circuit") + 1
            rewritten = work / f"{tag}.rewritten.stim"
            rewritten.write_text(without_xcz_feedback(pathlib.Path(arguments[at]).read_text()))
            arguments = [*arguments[:at], str(rewritten), *arguments[at + 1:]]
        code = STIM(arguments)
    else:
        done = subprocess.run(["prlimit", "--as=8000000000", "timeout", "600", str(program), *arguments],
                              capture_output=True, stdin=subprocess.DEVNULL)
        code = done.returncode
    return code, [p.read_bytes() if p.exists() else None for p in paths]


class Tally:
    """Compares our outcome with Stim's: the same refusal (exit 1, not a crash), or the same bytes."""

    def __init__(self, args):
        self.args = args
        self.compared = 0
        self.refused = 0
        self.wrong = []

    def same(self, name, arguments, outputs=("--out",), widths=(256,)):
        """Returns whether Stim accepted the command."""
        work = self.args.work
        want_code, want = outcome("STIM", arguments, work, "stim", outputs)
        for width in widths:
            code, got = outcome(self.args.programs[width], arguments, work, "ours", outputs)
            self.compared += 1
            if want_code != 0:
                self.refused += 1
                if code != 1:
                    self.wrong.append((name, width, "Stim refuses, we exit", code, arguments))
            elif code != 0:
                self.wrong.append((name, width, "Stim accepts, we exit", code, arguments))
            elif got != want:
                at = [(None if g is None else g[:60], None if w is None else w[:60]) for g, w in zip(got, want)]
                self.wrong.append((name, width, "bytes differ", arguments, at))
        if len(self.wrong) > 8:
            raise TooMany(self.wrong)
        return want_code == 0


def refuses(program, arguments, work, outputs):
    """For a case Stim gets wrong: our exit is 1."""
    code, _ = outcome(program, arguments, work, "ours", outputs)
    return str(program) == "STIM" or code == 1


class TooMany(Exception):
    pass


def bits(rng, shots, n, p=0.5):
    return np.array([rng.random() < p for _ in range(shots * n)], dtype=np.bool_).reshape(shots, n)


def np_bits(gen, shots, n, p=0.5):
    return gen.random((shots, n)) < p


def write_shots(path, data, fmt, m=0, d=0, o=0):
    """The file Stim writes for these shots."""
    if fmt != "dets":
        # Only dets names the types of the bits, and Stim's Python writer refuses measurements beside the others.
        m, d, o = m + d + o, 0, 0
    if m and (d or o):
        plain = path.with_suffix(".plain")
        stim.write_shot_data_file(data=data, path=str(plain), format="01", num_measurements=m + d + o)
        code = STIM(["convert", "--in", plain, "--in_format", "01", "--out", path, "--out_format", "dets",
                     "--num_measurements", m, "--num_detectors", d, "--num_observables", o])
        assert code == 0
        return
    stim.write_shot_data_file(data=data, path=str(path), format=fmt, num_measurements=m, num_detectors=d,
                              num_observables=o)


def format_shots(rng, fmt):
    if fmt == "ptb64":
        return rng.choice([64, 128, 1088])
    return rng.choice([0, 1, 2, 3, 65, 1030])


# Row 3: the readers.

def damaged(data, fmt, rng):
    """A stated list of damage: cut short, wrong characters, wrong lengths."""
    out = []
    if data:
        out += [("last byte cut", data[:-1]), ("half cut", data[:len(data) // 2]), ("first byte cut", data[1:]),
                ("a byte added", data + b"\x01")]
        at = rng.randrange(len(data))
        for c in (b"2", b"x", b" ", b",", b"\n", b"\r", b"\xff", b"\x00"):
            out.append((f"byte {c!r} put at a place", data[:at] + c + data[at + 1:]))
        out.append(("a byte taken out", data[:at] + data[at + 1:]))
    out += [("only a newline", b"\n"), ("only junk", b"junk"), ("empty", b"")]
    if fmt == "01":
        out += [("short line", b"010\n"), ("long line", b"0" * 9 + b"\n"), ("windows newlines", data.replace(b"\n", b"\r\n")),
                ("no last newline", data.rstrip(b"\n"))]
    if fmt == "hits":
        out += [(f"hits {t!r}", t) for t in (b"1,,2\n", b"1,2,\n", b",1\n", b"99999\n", b" 1\n", b"1 \n", b"-1\n",
                                             b"1\r\n", b"\r\n", b"1", b"1,1,1\n", b"18446744073709551616\n",
                                             b"99999999999999999999999\n", b"8\n", b"1;2\n")]
    if fmt == "dets":
        out += [(f"dets {t!r}", t) for t in (b"shot M99\n", b"shot X1\n", b"shot  M0\n", b"shot M0 \n", b"shoot M0\n",
                                             b"shot M\n", b"shotM0\n", b"  \n\t shot M0\n", b"shot M0\r\n", b"shot",
                                             b"sho", b"shot D0\n", b"shot L0\n", b"shot M8\n", b"shot M0 M0\n",
                                             b"shot M18446744073709551616\n", b"shot\tM0\n")]
    if fmt == "r8":
        out += [(f"r8 {t!r}", t) for t in (b"\x09", b"\x08", b"\xff", b"\xff\x00", b"\x00\x00", b"\x64")]
    return out


def readers(args):
    rng = random.Random(SEED + 3)
    tally = Tally(args)
    path = args.work / "in.dat"
    damaged_count = 0
    shapes = [(1, 0, 0), (7, 0, 0), (8, 0, 0), (9, 0, 0), (63, 0, 0), (64, 0, 0), (65, 0, 0), (200, 0, 0),
              (511, 0, 0), (1025, 0, 0), (3, 4, 2), (0, 5, 1), (0, 0, 3), (0, 9, 0), (70, 300, 33)]
    for fmt in FORMATS:
        for m, d, o in shapes:
            n = m + d + o
            shots = format_shots(rng, fmt)
            data = bits(rng, shots, n, rng.choice([0.02, 0.5, 0.98]))
            write_shots(path, data, fmt, m, d, o)
            if n:
                counts = ["--num_measurements", m, "--num_detectors", d, "--num_observables", o]
                arguments = ["convert", "--in", path, "--in_format", fmt, "--out_format", "01", *counts]
                ok = tally.same(f"read {fmt} {(m, d, o)} {shots}", arguments)
                if ok:
                    # Stim's reading of Stim's file is the data itself.
                    want = b"".join(bytes(49 if b else 48 for b in row) + b"\n" for row in data)
                    got = (args.work / "oursout").read_bytes()
                    if str(args.programs[256]) != "STIM" and got != want:
                        tally.wrong.append((fmt, m, d, o, shots, "not the bits written"))
        # Damaged files, read as 9 measurement bits, and in dets also as 3 of each type.
        for m, d, o in [(9, 0, 0), (3, 3, 3), (64, 0, 0)]:
            write_shots(path, bits(rng, 64 if fmt == "ptb64" else 3, m + d + o), fmt, m, d, o)
            good = path.read_bytes()
            for label, text in damaged(good, fmt, rng):
                path.write_bytes(text)
                counts = ["--num_measurements", m, "--num_detectors", d, "--num_observables", o]
                tally.same(f"damaged {fmt} {(m, d, o)}: {label}",
                           ["convert", "--in", path, "--in_format", fmt, "--out_format", "01", *counts])
                damaged_count += 1
    print(f"{tally.compared} reads, {damaged_count} of damaged files, {tally.refused} refused by both")
    return tally.wrong


# Row 4: convert.

def convert_circuit(m, d, o):
    lines = []
    if m:
        lines.append("M " + " ".join(["0"] * m))
    lines += ["DETECTOR"] * d
    if o:
        lines.append(f"OBSERVABLE_INCLUDE({o - 1})")
    return "\n".join(lines) + "\n"


def convert_model(d, o):
    lines = []
    if d:
        lines.append(f"detector D{d - 1}")
    if o:
        lines.append(f"logical_observable L{o - 1}")
    return "\n".join(lines) + "\n"


def convert(args):
    rng = random.Random(SEED + 4)
    tally = Tally(args)
    work = args.work
    path, circuit, model = work / "in.dat", work / "c.stim", work / "m.dem"
    pairs_done = collections.Counter()
    # (what the file holds, how it is said)
    plans = [
        ((13, 0, 0), ["--bits_per_shot", 13]),
        ((64, 0, 0), ["--bits_per_shot", 64]),
        ((5, 0, 0), ["--num_measurements", 5]),
        ((0, 70, 0), ["--num_detectors", 70]),
        ((0, 0, 9), ["--num_observables", 9]),
        ((4, 130, 3), ["--num_measurements", 4, "--num_detectors", 130, "--num_observables", 3]),
        ((0, 8, 2), ["--dem", model]),
        ((0, 257, 0), ["--dem", model]),
        ((3, 8, 2), ["--dem", model, "--num_measurements", 3]),
        ((10, 0, 0), ["--circuit", circuit, "--types", "M"]),
        ((0, 6, 0), ["--circuit", circuit, "--types", "D"]),
        ((0, 0, 4), ["--circuit", circuit, "--types", "L"]),
        ((0, 17, 5), ["--circuit", circuit, "--types", "DL"]),
        ((0, 17, 5), ["--circuit", circuit, "--types", "LD"]),
        ((9, 65, 1), ["--circuit", circuit, "--types", "MDL"]),
        ((12, 0, 2), ["--circuit", circuit, "--types", "ML"]),
    ]
    for (m, d, o), said in plans:
        full = {"M": m, "D": d, "L": o}
        # A circuit holds more than the types asked for, so that leaving one out is seen.
        circuit.write_text(convert_circuit(m or 2, d or 3, o or 1))
        model.write_text(convert_model(d, o))
        for fmt in FORMATS:
            shots = rng.choice([64, 1088]) if fmt == "ptb64" else rng.choice([1, 5, 1030])
            write_shots(path, bits(rng, shots, m + d + o, rng.choice([0.05, 0.5])), fmt, full["M"], full["D"], full["L"])
            for out_format in FORMATS:
                base = ["convert", "--in", path, "--in_format", fmt, "--out_format", out_format, *said]
                if tally.same(f"{fmt} to {out_format} {(m, d, o)}", base):
                    pairs_done[fmt, out_format] += 1
                if o and "--bits_per_shot" not in said:
                    obs_format = rng.choice(FORMATS)
                    tally.same(f"{fmt} to {out_format} with obs_out {obs_format} {(m, d, o)}",
                               [*base, "--obs_out_format", obs_format], outputs=("--out", "--obs_out"))
    # What Stim refuses about what is said.
    path.write_text("0101\n")
    circuit.write_text(convert_circuit(4, 1, 1))
    model.write_text(convert_model(2, 1))
    for said in ([], ["--circuit", circuit], ["--circuit", circuit, "--types", "MM"], ["--circuit", circuit, "--types", "Q"],
                 ["--bits_per_shot", 0], ["--bits_per_shot", -1], ["--num_measurements", "x"], ["--nonsense"],
                 ["--circuit", work / "absent", "--types", "M"], ["--dem", work / "absent"], ["--bits_per_shot", 3],
                 ["--num_detectors", 4, "--num_measurements", 0]):
        tally.same(f"said {said}", ["convert", "--in", path, "--in_format", "01", "--out_format", "01", *said])
    for extra in (["--out_format", "dets"], ["--out_format", "nonsense"], ["--in_format", "nonsense"]):
        tally.same(f"{extra}", ["convert", "--in", path, "--in_format", "01", "--bits_per_shot", 4, *extra])
    tally.same("no in_format", ["convert", "--in", path, "--bits_per_shot", 4])
    # ptb64 has no writer of single shots, so Stim refuses every convert into it.
    expected = len(FORMATS) * (len(FORMATS) - 1)
    if len(pairs_done) != expected:
        tally.wrong.append(("pairs of formats compared", len(pairs_done), expected))
    print(f"{tally.compared} conversions compared, {len(pairs_done)} pairs of formats accepted, "
          f"{tally.refused} refused by both")
    return tally.wrong


# Row 5: m2d.

def cases(directory):
    found = sorted(p for p in directory.iterdir() if (p / "circuit.stim").is_file())
    if len(found) != CASE_COUNT:
        sys.exit(f"{len(found)} cases under {directory}, not {CASE_COUNT}")
    return found


def m2d_circuit(rng):
    """A circuit with sweep bits, feedback, observables and repeat blocks."""
    while True:
        n = rng.choice([1, 2, 3, 4, 5, 8, 12] * 6 + [65, 129, 300])
        b = sample_rows.Builder(rng, n)
        lines = []
        for _ in range(rng.randrange(3, 35)):
            r = rng.random()
            if r < 0.08:
                lines.append(b.block(1, True))
            elif r < 0.2 and b.results:
                recs = " ".join(b.rec(b.results) for _ in range(rng.randrange(0, 4)))
                lines.append(rng.choice([f"DETECTOR {recs}", f"OBSERVABLE_INCLUDE({rng.randrange(4)}) {recs}",
                                         f"DETECTOR(1, 2) {recs}"]))
            elif r < 0.3:
                bit = f"sweep[{rng.randrange(rng.choice([1, 3, 9, 70]))}]"
                q = rng.randrange(n)
                lines.append(rng.choice([f"CX {bit} {q}", f"CY {bit} {q}", f"CZ {bit} {q}", f"XCZ {q} {bit}", f"YCZ {q} {bit}"]))
            elif r < 0.34:
                lines.append(f"OBSERVABLE_INCLUDE({rng.randrange(3)}) {rng.choice('XYZ')}{rng.randrange(n)}")
            elif r < 0.44:
                q = rng.randrange(n)
                lines.append(f"M {q}")
                b.results += 1
                lines.append(f"{rng.choice(['CX', 'CY', 'CZ'])} rec[-1] {rng.randrange(n)}")
            else:
                lines.append(b.line(True))
        if b.results:
            lines += [f"DETECTOR {b.rec(b.results)} {b.rec(b.results)}", f"OBSERVABLE_INCLUDE(1) {b.rec(b.results)}"]
        text = "\n".join(lines) + "\n"
        circuit = stim.Circuit(text)
        if circuit.num_measurements <= 3000 and circuit.num_detectors <= 3000:
            return text


def without_xcz_feedback(text):
    """Feedback written with XCZ or YCZ, which Stim refuses with `--ran_without_feedback`, written with CX or CY."""
    return re.sub(r"(X|Y)CZ (\d+) (rec\[-\d+\])", lambda g: f"C{g.group(1)} {g.group(3)} {g.group(2)}", text)


def m2d(args):
    rng = random.Random(SEED + 5)
    gen = np.random.default_rng(SEED + 5)
    tally = Tally(args)
    work = args.work
    circuit_path, data_path, sweep_path = work / "c.stim", work / "in.dat", work / "sweep.dat"
    used = collections.Counter()

    def check(name, text, variants):
        circuit_path.write_text(text)
        circuit = stim.Circuit(text)
        m, s = circuit.num_measurements, circuit.num_sweep_bits
        for k in range(variants):
            in_format, out_format = rng.choice(FORMATS), rng.choice(FORMATS[:3] + FORMATS[4:] * 2)
            if rng.random() < 0.05:
                out_format = "ptb64"
            shots = 64 * rng.choice([1, 2, 17]) if in_format == "ptb64" or out_format == "ptb64" else rng.choice(
                [0, 1, 5, 64, 100, 1030] if k == 0 else [1, 7, 70])
            write_shots(data_path, np_bits(gen, shots, m), in_format, m=m)
            options = ["--append_observables", "--skip_reference_sample", "--ran_without_feedback"]
            flags = [f for f in options if rng.random() < 0.3]
            arguments = ["m2d", "--circuit", circuit_path, "--in", data_path, "--in_format", in_format,
                         "--out_format", out_format, *flags]
            outputs = ["--out"]
            if rng.random() < 0.3:
                outputs.append("--obs_out")
                arguments += ["--obs_out_format", rng.choice(FORMATS[:3] + FORMATS[4:])]
                flags.append("--obs_out")
            if s and rng.random() < 0.8 or not s and rng.random() < 0.05:
                sweep_format = rng.choice(FORMATS)
                if sweep_format == "ptb64":
                    shots_of_sweep = shots if shots % 64 == 0 else None
                    sweep_format = "ptb64" if shots_of_sweep is not None else "01"
                write_shots(sweep_path, np_bits(gen, shots, s), sweep_format, m=s)
                arguments += ["--sweep", sweep_path, "--sweep_format", sweep_format]
                flags.append("--sweep")
            if tally.same(f"{name} variant {k}", arguments, outputs=tuple(outputs)):
                used.update(flags)
                used.update([f"in {in_format}", f"out {out_format}"])

    for case in cases(args.cases):
        check(case.name, (case / "circuit.stim").read_text(), 3)
    for k in range(RANDOM_M2D):
        text = m2d_circuit(random.Random(rng.randrange(2 ** 60)))
        check(f"random {k}", text, 6)
    # A sweep file with another number of shots, and a measurement file that says nothing.
    circuit_path.write_text("CX sweep[2] 0\nM 0\nDETECTOR rec[-1]\n")
    data_path.write_text("0\n1\n0\n")
    for sweep in ("001\n001\n", "001\n" * 4, "", "001\n" * 3):
        sweep_path.write_text(sweep)
        tally.same(f"sweep of {len(sweep) // 4} shots", ["m2d", "--circuit", circuit_path, "--in", data_path,
                   "--in_format", "01", "--sweep", sweep_path])
    circuit_path.write_text("DETECTOR\n")
    for fmt in FORMATS:
        data_path.write_bytes(b"\n\n" if fmt == "01" else b"shot\nshot\n" if fmt == "dets" else b"")
        tally.same(f"no measurements, {fmt}", ["m2d", "--circuit", circuit_path, "--in", data_path, "--in_format", fmt])
    needed = ["--append_observables", "--skip_reference_sample", "--ran_without_feedback", "--obs_out", "--sweep"]
    # Stim's m2d has no writer for ptb64 and refuses it; those runs are compared as refusals.
    needed += [f"in {f}" for f in FORMATS] + [f"out {f}" for f in FORMATS if f != "ptb64"]
    for option in needed:
        if used[option] < 20:
            tally.wrong.append(("option accepted too rarely", option, used[option]))
    print(f"{tally.compared} runs compared, {tally.refused} refused by both; accepted with "
          + ", ".join(f"{o} {used[o]}" for o in needed))
    return tally.wrong


# Rows 6 and 7: sample_dem.

def random_model(rng, most_det=None, most_obs=None):
    """A model text. Small ones (most_det given) have few detectors and observables."""
    small = most_det is not None
    det = most_det if small else rng.choice([1, 3, 8, 70, 300])
    obs = most_obs if small else rng.choice([0, 1, 2, 9, 70])
    ps = [0, 0.001, 0.01, 0.019, 0.02, 0.1, 0.25, 0.5, 0.75, 0.999, 1]

    def error():
        targets = []
        for _ in range(rng.randrange(0, 4)):
            if obs and rng.random() < 0.3:
                targets.append(f"L{rng.randrange(obs)}")
            elif det:
                targets.append(f"D{rng.randrange(det)}")
        if len(targets) > 1 and rng.random() < 0.2:
            targets.insert(rng.randrange(1, len(targets)), "^")
        p = rng.choice(ps) if not small else rng.choice([0.001, 0.02, 0.05, 0.1, 0.3, 0.5, 0.8])
        return f"error({p}) {' '.join(targets)}"

    lines = [error() for _ in range(rng.randrange(1, 8 if small else 40))]
    if small:
        return "\n".join(lines) + "\n"
    if rng.random() < 0.5:
        body = [error() for _ in range(rng.randrange(1, 5))] + [f"shift_detectors(1, 0) {rng.choice([0, 1, 5])}"]
        if rng.random() < 0.3:
            body = [f"repeat {rng.choice([2, 7])} {{"] + body + ["}"]
        lines += [f"repeat {rng.choice([1, 3, 20])} {{"] + body + ["}"]
    lines += [f"shift_detectors {rng.choice([0, 3])}", f"detector(1, 2) D{rng.randrange(det or 1)}"]
    if obs:
        lines.append(f"logical_observable L{obs - 1}")
    lines.append(error())
    return "\n".join(lines) + "\n"


def model_shape(text):
    model = stim.DetectorErrorModel(text)
    return model.num_errors, model.num_detectors, model.num_observables


def replay(args):
    rng = random.Random(SEED + 6)
    gen = np.random.default_rng(SEED + 6)
    tally = Tally(args)
    work = args.work
    model_path, err_path = work / "m.dem", work / "err.dat"

    def check(name, text, variants):
        model_path.write_text(text)
        e, d, o = model_shape(text)
        for k in range(variants):
            fmt = rng.choice(FORMATS)
            shots = 64 * rng.choice([1, 2, 17, 33]) if fmt == "ptb64" else rng.choice([1, 70, 1030, 2500])
            if k == 0:
                shots = rng.choice([1088, 2048 + 64])
            data = np_bits(gen, shots, e, rng.choice([0.001, 0.05, 0.5]))
            write_shots(err_path, data, fmt, m=e)
            out_format, obs_format, err_format = (rng.choice(FORMATS) for _ in range(3))
            if shots % 64:
                out_format, obs_format, err_format = ("01" if f == "ptb64" else f
                                                      for f in (out_format, obs_format, err_format))
            tally.same(f"{name} variant {k}", [
                "sample_dem", "--shots", shots, "--in", model_path, "--replay_err_in", err_path,
                "--replay_err_in_format", fmt, "--out_format", out_format, "--obs_out_format", obs_format,
                "--err_out_format", err_format], outputs=("--out", "--obs_out", "--err_out"))

    for case in cases(args.cases):
        check(case.name, (case / "model.dem").read_text(), 3)
    for k in range(RANDOM_MODELS):
        check(f"random {k}", random_model(random.Random(rng.randrange(2 ** 60))), 4)
    check("nothing", "", 2)
    check("no errors", "detector D3\nlogical_observable L1\n", 2)
    # Damaged and short error files.
    text = "error(0.1) D0 L0\nerror(0.1) D1\n" + "error(0.5) D2\n" * 7
    model_path.write_text(text)
    past = 0
    for fmt in FORMATS:
        shots = 64 if fmt == "ptb64" else 3
        write_shots(err_path, bits(rng, shots, 9), fmt, m=9)
        good = err_path.read_bytes()
        for label, bad in damaged(good, fmt, rng):
            err_path.write_bytes(bad)
            arguments = ["sample_dem", "--shots", shots, "--in", model_path, "--replay_err_in", err_path,
                         "--replay_err_in_format", fmt]
            # Stim 1.16.0 does not check a hits index, and a large one crashes it. We refuse.
            if fmt == "hits" and any(int(number) >= 9 for number in re.findall(rb"[0-9]+", bad)):
                if not refuses(args.programs[256], arguments, work, ("--out", "--obs_out")):
                    tally.wrong.append((fmt, label, "hits index past the last error: not refused"))
                past += 1
                continue
            tally.same(f"damaged {fmt}: {label}", arguments, outputs=("--out", "--obs_out"))
        err_path.write_bytes(good)
        for more in (shots - 1, shots + 1, shots * 2, 0):
            tally.same(f"{fmt}: {more} shots of {shots}", ["sample_dem", "--shots", more, "--in", model_path,
                       "--replay_err_in", err_path, "--replay_err_in_format", fmt])
    print(f"{tally.compared} replays compared, {tally.refused} refused by both; {past} with a hits index past the "
          "last error, held to our refusal alone")
    return tally.wrong


def unpack(data, shots, n):
    """A b8 file as a table of shots."""
    width = (n + 7) // 8
    if len(data) != shots * width:
        raise ValueError(f"{len(data)} bytes, not {shots} shots of {n} bits")
    table = np.frombuffer(data, dtype=np.uint8).reshape(shots, width)
    return np.unpackbits(table, axis=1, bitorder="little")[:, :n]


class Rates:
    def __init__(self):
        self.count = 0
        self.largest = 0.0

    def compare(self, ours, theirs, n):
        """Two arrays of hit counts out of n shots each. Returns the indices that are out of bound."""
        ours = np.asarray(ours, dtype=np.float64)
        theirs = np.asarray(theirs, dtype=np.float64)
        p = (ours + theirs) / (2 * n)
        sd = np.sqrt(2 * n * p * (1 - p))
        gap = np.abs(ours - theirs)
        self.count += gap.size
        if gap.size:
            self.largest = max(self.largest, float(np.max(np.where(sd > 1, gap / np.maximum(sd, 1), 0))))
        return np.nonzero(gap > SIGMAS * sd + SLACK)[0]


def halves(rates, name, ours, theirs, wrong):
    """Compares the columns of two tables of shots, the first FIRST shots apart from the rest."""
    for label, part in (("first", slice(0, FIRST)), ("rest", slice(FIRST, None))):
        a, b = ours[part], theirs[part]
        bad = rates.compare(a.sum(axis=0, dtype=np.int64), b.sum(axis=0, dtype=np.int64), a.shape[0])
        if bad.size:
            wrong.append((name, label, "columns", bad[:4].tolist(), a.sum(axis=0)[bad[:4]].tolist(),
                          b.sum(axis=0)[bad[:4]].tolist()))


def law(args):
    rng = random.Random(SEED + 7)
    work = args.work
    program = args.programs[256]
    model_path = work / "m.dem"
    rates = Rates()
    joint = Rates()
    wrong = []

    def check(name, text, small):
        model_path.write_text(text)
        e, d, o = model_shape(text)
        base = ["sample_dem", "--shots", LAW_SHOTS, "--in", model_path, "--out_format", "b8",
                "--obs_out_format", "b8", "--err_out_format", "b8"]
        outputs = ("--out", "--obs_out", "--err_out")
        code, ours = outcome(program, [*base, "--seed", rng.randrange(2 ** 62)], work, "ours", outputs)
        stim_code, theirs = outcome("STIM", [*base, "--seed", rng.randrange(2 ** 62)], work, "stim", outputs)
        if stim_code != 0 or code != 0:
            wrong.append((name, "exit", code, stim_code))
            return
        tables = []
        for files in (ours, theirs):
            tables.append([unpack(files[0], LAW_SHOTS, d), unpack(files[1], LAW_SHOTS, o),
                           unpack(files[2], LAW_SHOTS, e)])
        for k, what in enumerate(("detectors", "observables", "errors")):
            halves(rates, f"{name} {what}", tables[0][k], tables[1][k], wrong)
        if small:
            weights = 1 << np.arange(d + o)
            counts = []
            for det, obs, _ in tables:
                index = np.concatenate([det, obs], axis=1).astype(np.int64) @ weights
                counts.append(index)
            for label, part in (("first", slice(0, FIRST)), ("rest", slice(FIRST, None))):
                a = np.bincount(counts[0][part], minlength=1 << (d + o))
                b = np.bincount(counts[1][part], minlength=1 << (d + o))
                bad = joint.compare(a, b, len(counts[0][part]))
                if bad.size:
                    wrong.append((name, label, "joint", bad[:4].tolist(), a[bad[:4]].tolist(), b[bad[:4]].tolist()))
        # The errors written, replayed by both programs, give the detectors written beside them.
        err_path = work / "err.b8"
        err_path.write_bytes(ours[2])
        again = ["sample_dem", "--shots", LAW_SHOTS, "--in", model_path, "--out_format", "b8",
                 "--obs_out_format", "b8", "--replay_err_in", err_path, "--replay_err_in_format", "b8"]
        # An error file of no errors holds no bytes, and Stim refuses to replay it.
        for who in ([program, "STIM"] if e else []):
            code, replayed = outcome(who, again, work, "again", ("--out", "--obs_out"))
            if code != 0 or replayed != ours[:2]:
                wrong.append((name, "replayed by", str(who), code))

    for case in cases(args.cases):
        check(case.name, (case / "model.dem").read_text(), False)
        if len(wrong) > 8:
            return wrong
    for k in range(SMALL_MODELS):
        d = rng.randrange(1, 7)
        o = rng.randrange(0, 7 - d)
        check(f"small {k}", random_model(random.Random(rng.randrange(2 ** 60)), d, o), True)
        if len(wrong) > 8:
            return wrong
    for k in range(20):
        check(f"large random {k}", random_model(random.Random(rng.randrange(2 ** 60))), False)
    print(f"{rates.count} rates and {joint.count} outcome frequencies compared; largest gaps "
          f"{rates.largest:.2f} and {joint.largest:.2f} sigma, bound {SIGMAS} sigma + {SLACK} shots")
    return wrong


# Row 8: detect.

def certain_from_case(rng, text):
    """A stored circuit whose noise happens always or never."""
    def noise(g):
        name = g.group(1)
        if name in ("X_ERROR", "Y_ERROR", "Z_ERROR", "M", "MR", "MX", "MY", "MRX", "MRY", "MZ"):
            return f"{name}({rng.choice([0, 0, 0, 1])})"
        count = len(g.group(2).split(","))
        return f"{name}({', '.join(['0'] * count)})"
    return re.sub(r"\b([A-Z_0-9]+)\(([0-9.e\-, ]+)\)(?= \d)",
                  lambda g: g.group(0) if g.group(1) in ("QUBIT_COORDS", "DETECTOR", "OBSERVABLE_INCLUDE") else noise(g),
                  text)


def certain_random(rng):
    """Every measurement determined, with detectors, observables and certain faults."""
    while True:
        text = sample_rows.determined_circuit(rng)
        lines = text.split("\n")
        n = stim.Circuit(text).num_qubits
        for _ in range(rng.randrange(0, 4)):
            # Not inside a repeat block, and not between an MPAD and what follows.
            at = rng.randrange(0, next((i for i, l in enumerate(lines) if l.startswith("REPEAT")), len(lines) - 1) + 1)
            lines.insert(at, f"{rng.choice(['X', 'Y', 'Z'])}_ERROR(1) {rng.randrange(n)}")
        m = stim.Circuit("\n".join(lines)).num_measurements
        for _ in range(rng.choice([0, 1, 5, 12, 300])):
            recs = " ".join(f"rec[-{rng.randrange(1, m + 1)}]" for _ in range(rng.randrange(0, 4)))
            lines.append(f"DETECTOR {recs}")
        for _ in range(rng.choice([0, 1, 3])):
            lines.append(f"OBSERVABLE_INCLUDE({rng.randrange(12)}) rec[-{rng.randrange(1, m + 1)}]")
        text = "\n".join(lines) + "\n"
        circuit = stim.Circuit(text)
        converter = circuit.compile_detector_sampler(seed=1)
        sample = converter.sample(256, append_observables=True)
        if (sample == sample[0]).all():
            return text


MODES = [[], ["--append_observables"], ["--prepend_observables"], ["obs_out"], ["--append_observables", "obs_out"],
         ["--append_observables", "--prepend_observables"]]


def detect(args):
    rng = random.Random(SEED + 8)
    tally = Tally(args)
    work = args.work
    path = work / "c.stim"
    accepted = collections.Counter()

    certain = []
    stored = cases(args.cases)
    for case in stored[::3]:
        certain.append((case.name, certain_from_case(rng, (case / "circuit.stim").read_text())))
    for k in range(CERTAIN_DETERMINED):
        certain.append((f"determined {k}", certain_random(random.Random(rng.randrange(2 ** 60)))))
    fired = 0
    for name, text in certain:
        path.write_text(text)
        circuit = stim.Circuit(text)
        fired += bool(circuit.compile_detector_sampler(seed=1).sample(1, append_observables=True).any())
        for fmt in FORMATS:
            shots = rng.choice([64, 1088]) if fmt == "ptb64" else rng.choice([1, 3, 64, 1025, 2500])
            for mode in MODES:
                arguments = ["detect", "--shots", shots, "--in", path, "--out_format", fmt, "--seed", 5]
                outputs = ["--out"]
                for word in mode:
                    if word == "obs_out":
                        outputs.append("--obs_out")
                        arguments += ["--obs_out_format", rng.choice(FORMATS[:3] + FORMATS[4:])]
                    else:
                        arguments.append(word)
                if tally.same(f"{name} {fmt} {mode}", arguments, outputs=tuple(outputs)):
                    accepted[fmt, tuple(mode)] += 1
    if fired < 20:
        tally.wrong.append(("too few certain circuits with an event", fired))
    path.write_text("X_ERROR(1) 0\nM 0\nDETECTOR rec[-1]\nOBSERVABLE_INCLUDE(1) rec[-1]\n")
    for arguments in (["detect"], ["--detect"], ["--detect", "3"], ["--detect=3"], ["detect", "--shots", "0"],
                      ["detect", "--shots=3"], ["detect", "--shots", "-1"], ["detect", "--nonsense"],
                      ["detect", "--out_format", "nonsense"], ["detect", "--shots", "64", "--out_format", "ptb64"],
                      ["detect", "--shots", "65", "--out_format", "ptb64"]):
        tally.same(f"{arguments}", [*arguments, "--in", path])

    # Where results are random: rates.
    rates = Rates()
    program = args.programs[256]
    for case in stored:
        path = case / "circuit.stim"
        circuit = stim.Circuit(path.read_text())
        n = circuit.num_detectors + circuit.num_observables
        base = ["detect", "--shots", LAW_SHOTS, "--in", path, "--out_format", "b8", "--append_observables"]
        code, ours = outcome(program, [*base, "--seed", rng.randrange(2 ** 62)], work, "ours")
        stim_code, theirs = outcome("STIM", [*base, "--seed", rng.randrange(2 ** 62)], work, "stim")
        if code != 0 or stim_code != 0:
            tally.wrong.append((case.name, "exit", code, stim_code))
            break
        halves(rates, case.name, unpack(ours[0], LAW_SHOTS, n), unpack(theirs[0], LAW_SHOTS, n), tally.wrong)
    print(f"{len(certain)} certain circuits ({fired} with an event), {tally.compared} runs compared, "
          f"{tally.refused} refused by both, {len(accepted)} of {len(FORMATS) * len(MODES)} formats and modes "
          f"accepted; {rates.count} rates, largest gap {rates.largest:.2f} sigma")
    return tally.wrong


# Row 9: the same bytes at every width.

def widths(args):
    rng = random.Random(SEED + 9)
    work = args.work
    wrong = []
    compared = 0
    stored = cases(args.cases)

    def same(name, arguments, outputs, refused=False):
        nonlocal compared
        results = [outcome(args.programs[w], arguments, work, f"w{w}", outputs) for w in WIDTHS]
        compared += 1
        if results[0][0] != (1 if refused else 0) or results[1] != results[0] or results[2] != results[0]:
            wrong.append((name, arguments, [r[0] for r in results]))

    path = work / "m.dem"
    for k, case in enumerate(stored):
        for j in range(3):
            shots = WIDTH_SHOTS[(k + 3 * j) % len(WIDTH_SHOTS)]
            fmts = [rng.choice(FORMATS if shots % 64 == 0 else FORMATS[:3] + FORMATS[4:]) for _ in range(3)]
            same(case.name, ["sample_dem", "--shots", shots, "--seed", WIDTH_SEED, "--in", case / "model.dem",
                             "--out_format", fmts[0], "--obs_out_format", fmts[1], "--err_out_format", fmts[2]],
                 ("--out", "--obs_out", "--err_out"))
            mode = rng.choice(MODES[:4])
            extra = [w for w in mode if w != "obs_out"]
            outputs = ("--out", "--obs_out") if "obs_out" in mode else ("--out",)
            same(case.name, ["detect", "--shots", shots, "--seed", WIDTH_SEED, "--in", case / "circuit.stim",
                             "--out_format", fmts[0], *extra], outputs,
                 refused=fmts[0] == "dets" and "obs_out" in mode)
        if len(wrong) > 8:
            return wrong
    for k in range(60):
        text = random_model(random.Random(rng.randrange(2 ** 60)))
        path.write_text(text)
        same(f"random model {k}", ["sample_dem", "--shots", WIDTH_SHOTS[k % len(WIDTH_SHOTS)], "--seed", WIDTH_SEED,
                                   "--in", path], ("--out", "--obs_out", "--err_out"))
    circuit_path = work / "c.stim"
    for k in range(120):
        circuit_path.write_text(sample_rows.random_circuit(random.Random(rng.randrange(2 ** 60))))
        same(f"random circuit {k}", ["detect", "--shots", WIDTH_SHOTS[k % 8], "--seed", WIDTH_SEED, "--in",
                                     circuit_path, "--append_observables"], ("--out",))
    print(f"{compared} commands give the same bytes at {WIDTHS}")
    return wrong


# Rows 10 and 11: the two ways `sample_dem` can draw its last batch, chosen when the program is built. Stim's way (the
# default) draws all 1,024 shots of it; rule D1's (the feature `d1_dem_draw`) draws the shots asked for.

SEEDED_SHOTS = (1, 63, 64, 65, 1000, 1023, 1024, 1025, 3000)
ORACLE_ERRORS = 10
ORACLE_SEED = 5


def seeded_models(args, rng):
    for case in cases(args.cases):
        yield case.name, (case / "model.dem").read_text()
    for k in range(RANDOM_MODELS):
        yield f"random {k}", random_model(random.Random(rng.randrange(2 ** 60)))


def seeded(args):
    """Our bytes for a seed are Stim's, at every number of shots and every width."""
    rng = random.Random(SEED + 10)
    tally = Tally(args)
    model_path = args.work / "m.dem"
    for k, (name, text) in enumerate(seeded_models(args, rng)):
        model_path.write_text(text)
        for j in range(3):
            shots = (SEEDED_SHOTS + (64, 128, 1088))[(k + 4 * j) % (len(SEEDED_SHOTS) + 3)]
            fmts = [rng.choice(FORMATS if shots % 64 == 0 else FORMATS[:3] + FORMATS[4:]) for _ in range(3)]
            tally.same(f"{name}, {shots} shots", [
                "sample_dem", "--shots", shots, "--seed", rng.randrange(2 ** 40), "--in", model_path,
                "--out_format", fmts[0], "--obs_out_format", fmts[1], "--err_out_format", fmts[2]],
                outputs=("--out", "--obs_out", "--err_out"), widths=WIDTHS)
    print(f"{tally.compared} seeded runs have Stim's bytes")
    return tally.wrong


def mt19937_64(seed):
    """The generator of C++'s <random>, written here so that rule D1's draws can be predicted without our code."""
    mask = (1 << 64) - 1
    state = [seed & mask]
    for i in range(1, 312):
        state.append((6364136223846793005 * (state[-1] ^ (state[-1] >> 62)) + i) & mask)
    while True:
        for i in range(312):
            x = (state[i] & 0xFFFFFFFF80000000) | (state[(i + 1) % 312] & 0x7FFFFFFF)
            state[i] = state[(i + 156) % 312] ^ (x >> 1) ^ (0xB5026F5AA96619E9 if x & 1 else 0)
        for y in state:
            y ^= (y >> 29) & 0x5555555555555555
            y ^= (y << 17) & 0x71D67FFFEDA60000
            y ^= (y << 37) & 0xFFF7EEE000000000
            yield y ^ (y >> 43)


def d1_expected(shots):
    """`ORACLE_ERRORS` errors of probability one half, one detector each, drawn by rule D1: batches of 1,024 with a
    shorter last one, and per error one number for each 64 shots of the batch."""
    stream = mt19937_64(ORACLE_SEED ^ 0xDEADBEEF124C)
    lines = []
    for start in range(0, shots, 1024):
        batch = min(1024, shots - start)
        words = [[next(stream) for _ in range((batch + 63) // 64)] for _ in range(ORACLE_ERRORS)]
        for s in range(batch):
            lines.append("".join(str((w[s // 64] >> (s % 64)) & 1) for w in words))
    return ("\n".join(lines) + "\n").encode()


def d1(args):
    """The build of rule D1: its draws are the rule's, full batches are Stim's, and every width gives them."""
    rng = random.Random(SEED + 11)
    tally = Tally(args)
    work = args.work
    wrong = []
    model_path = work / "m.dem"
    model_path.write_text("".join(f"error(0.5) D{k}\n" for k in range(ORACLE_ERRORS)))
    predicted = 0
    for shots in SEEDED_SHOTS:
        for width in WIDTHS:
            code, got = outcome(args.programs[width], ["sample_dem", "--shots", shots, "--seed", ORACLE_SEED, "--in",
                                                       model_path], work, "ours")
            predicted += 1
            if code != 0 or got[0] != d1_expected(shots):
                wrong.append(("not rule D1's draws", shots, width, code))
    same = 0
    for k, (name, text) in enumerate(seeded_models(args, rng)):
        model_path.write_text(text)
        outputs = ("--out", "--obs_out", "--err_out")
        full = 1024 * (1 + k % 3)
        tally.same(f"{name}, {full} shots", ["sample_dem", "--shots", full, "--seed", WIDTH_SEED, "--in", model_path],
                   outputs=outputs, widths=WIDTHS)
        shots = SEEDED_SHOTS[k % len(SEEDED_SHOTS)]
        arguments = ["sample_dem", "--shots", shots, "--seed", WIDTH_SEED, "--in", model_path]
        results = [outcome(args.programs[w], arguments, work, f"w{w}", outputs) for w in WIDTHS]
        same += 1
        if results[0][0] != 0 or results[1] != results[0] or results[2] != results[0]:
            wrong.append((name, shots, "widths differ", [r[0] for r in results]))
        if len(wrong) > 8:
            break
    print(f"{predicted} runs draw as rule D1 says, {tally.compared} with full batches have Stim's bytes, {same} others "
          "are the same at every width")
    return wrong + tally.wrong


ROWS = {"readers": readers, "convert": convert, "m2d": m2d, "replay": replay, "random": law, "detect": detect,
        "widths": widths, "seeded": seeded, "d1": d1}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("row", choices=ROWS)
    parser.add_argument("--cases", type=pathlib.Path, required=True)
    parser.add_argument("--work", type=pathlib.Path, required=True)
    for width in WIDTHS:
        parser.add_argument(f"--program{width}", required=True)
    args = parser.parse_args()
    args.programs = {w: getattr(args, f"program{w}") for w in WIDTHS}
    for program in args.programs.values():
        if program != "STIM" and not pathlib.Path(program).is_file():
            sys.exit(f"{program} is not built")
    args.work.mkdir(parents=True, exist_ok=True)
    try:
        wrong = ROWS[args.row](args)
    except TooMany as stop:
        print("stopped early, after many differences")
        wrong = stop.args[0]
    raise SystemExit(report(wrong))


def report(wrong):
    for line in wrong[:8]:
        print("  wrong:", str(line)[:600])
    return 1 if wrong else 0


main()
