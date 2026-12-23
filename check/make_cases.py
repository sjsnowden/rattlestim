# Part of RattleStim. Apache License 2.0; see LICENSE and NOTICE.
# Apache License 2.0; see LICENSE.
"""Writes the 120 cases of check/cases: Stim's generated memory circuits and their error models.

Each case is a directory with `circuit.stim`, `model.dem` and `meta.json`. The output depends only on the installed
Stim: with Stim 1.16.0 the files are byte-identical to the stored ones.

    python3 -I check/make_cases.py [--out DIR]     (default: check/cases)
"""
import argparse
import hashlib
import json
import pathlib

import stim

CIRCUIT_TASKS = (
    "repetition_code:memory",
    "surface_code:rotated_memory_x",
    "surface_code:rotated_memory_z",
    "surface_code:unrotated_memory_z",
    "surface_code:unrotated_memory_x",
    "color_code:memory_xyz",
)
DISTANCES = (3, 5)
ROUNDS = (3, 5)
NOISE_PARAMETERS = (
    "after_clifford_depolarization",
    "before_measure_flip_probability",
    "after_reset_flip_probability",
    "before_round_data_depolarization",
)
NOISE_STRENGTH = 0.01
# Errors are not decomposed, and gauge detectors are refused.
MODEL_SETTINGS = {"decompose_errors": False, "allow_gauge_detectors": False}


def configurations():
    """Each noise parameter alone, then all four together."""
    out = [(name, {name: NOISE_STRENGTH}) for name in NOISE_PARAMETERS]
    out.append(("all", {name: NOISE_STRENGTH for name in NOISE_PARAMETERS}))
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", default=str(pathlib.Path(__file__).resolve().parent / "cases"))
    out = pathlib.Path(parser.parse_args().out)
    count = 0
    for task in CIRCUIT_TASKS:
        for distance in DISTANCES:
            for rounds in ROUNDS:
                for noise_name, noise in configurations():
                    name = "%s-d%d-r%d-%s" % (task.replace(":", "-"), distance, rounds, noise_name)
                    circuit = stim.Circuit.generated(task, distance=distance, rounds=rounds, **noise)
                    files = {"circuit.stim": (str(circuit) + "\n").encode("ascii"),
                             "model.dem": (str(circuit.detector_error_model(**MODEL_SETTINGS)) + "\n").encode("ascii")}
                    meta = {
                        "name": name,
                        "generator": {"call": "stim.Circuit.generated", "code_task": task, "distance": distance,
                                      "rounds": rounds, "noise": noise},
                        "model_call": {"call": "stim.Circuit.detector_error_model", **MODEL_SETTINGS},
                        "noise": noise,
                        "distance": distance,
                        "rounds": rounds,
                        "stim_version": stim.__version__,
                        "sha256": {k: hashlib.sha256(v).hexdigest() for k, v in files.items()},
                    }
                    files["meta.json"] = (json.dumps(meta, indent=2, sort_keys=True) + "\n").encode("ascii")
                    (out / name).mkdir(parents=True, exist_ok=True)
                    for file_name, data in files.items():
                        (out / name / file_name).write_bytes(data)
                    count += 1
    print("wrote %d cases to %s with stim %s" % (count, out, stim.__version__))


if __name__ == "__main__":
    main()
