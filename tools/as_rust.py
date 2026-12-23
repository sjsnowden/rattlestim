# Part of RattleStim. Apache License 2.0; see LICENSE and NOTICE.
"""Makes the ordinary Rust version of RattleStim: a Cargo project, from the same source. Experimental.

    python3 tools/as_rust.py FOLDER
    cd FOLDER && cargo +nightly build --release

The source is in Rattle's Rust dialect, which the Rust compiler takes after three changes, all made here:

- `.rt` files are named `.rs`, and the line `#![dialect(Rust)]` (and `#![targets(..)]`) is dropped.
- The bounds `LaneCount<L>: SupportedLaneCount` are dropped: newer Rust has no such names, and takes any lane count.
- The library's root turns on `portable_simd`, which is why nightly Rust is needed.

Overflow is checked, as Rattle checks it. The proofs in `proofs/` are about the Rattle build and say nothing of this one.
"""
import pathlib
import re
import shutil
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
BOUND = r"(?:std::simd::)?LaneCount<\s*[^<>]+\s*>\s*:\s*(?:std::simd::)?SupportedLaneCount\s*,?[ \t]*\n?"
CARGO = """[package]
name = "rattlestim"
version = "0.1.0"
edition = "2021"
license = "Apache-2.0"
description = "A port of the stabilizer circuit simulator Stim to Rattle, as ordinary Rust. Experimental."

[lib]
name = "stim"
path = "src/stim/lib.rs"

[[bin]]
name = "rattlestim"
path = "src/main.rs"
{tests}
[features]
{features}
[profile.release]
codegen-units = 1
overflow-checks = true
"""


def as_rust(text):
    """The text of one file as ordinary Rust."""
    text = re.sub(r"(?m)^#!\[(?:dialect|targets)\([^\n]*\)\]\n", "", text)
    text = re.sub(BOUND, "", text)
    # A `where` with nothing left under it.
    text = re.sub(r"\bwhere\s*(?=[{;])", "", text)
    # The names in `use` lines.
    text = re.sub(r"(?m)^use std::simd::(?:Supported)?LaneCount;\n", "", text)

    def names(found):
        kept = [n.strip() for n in found.group(1).split(",")]
        kept = [n for n in kept if n and n not in ("LaneCount", "SupportedLaneCount")]
        return f"use std::simd::{{{', '.join(kept)}}};\n" if kept else ""

    text = re.sub(r"(?m)^use std::simd::\{([^{}]*)\};\n", names, text)
    if re.search(r"\b(?:Supported)?LaneCount\b", re.sub(r"//[^\n]*", "", text)):
        raise ValueError("a use of LaneCount that this script does not know")
    return text


def make(out):
    if out.exists() and any(out.iterdir()):
        sys.exit(f"{out} is not empty")
    features, tests = set(), []
    for path in sorted((ROOT / "src").rglob("*")):
        if path.suffix not in (".rt", ".rs"):
            continue
        to = out / path.relative_to(ROOT).with_suffix(".rs")
        to.parent.mkdir(parents=True, exist_ok=True)
        try:
            text = as_rust(path.read_text())
        except ValueError as error:
            sys.exit(f"{path}: {error}")
        features |= set(re.findall(r'feature = "(\w+)"', text))
        if path == ROOT / "src/stim/lib.rt":
            text = "#![feature(portable_simd)]\n#![allow(warnings)]\n" + text
        elif path.parent == ROOT / "src/unit_tests" and re.search(r"(?m)^(?:pub )?fn main\(", text):
            tests.append(path.stem)
        to.write_text(text)
    (out / "Cargo.toml").write_text(CARGO.format(
        tests="".join(f'\n[[bin]]\nname = "unit_{t}"\npath = "src/unit_tests/{t}.rs"\n' for t in tests),
        features="".join(f"{f} = []\n" for f in sorted(features))))
    (out / ".cargo").mkdir(exist_ok=True)
    # The Rattle build's processor: x86-64 with AVX2.
    (out / ".cargo/config.toml").write_text('[build]\nrustflags = ["-C", "target-cpu=x86-64-v3"]\n')
    for name in ("LICENSE", "NOTICE"):
        if (ROOT / name).exists():
            shutil.copy(ROOT / name, out / name)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    make(pathlib.Path(sys.argv[1]))
