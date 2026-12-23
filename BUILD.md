# Building and checking RattleStim

## What is needed

- **Linux, x86-64 with AVX2.**
- **Rattle,** built as its own documents say: <https://github.com/anthropics/rattle>, `rattle/README.md`. This tree was
  built and checked with Rattle's commit `3237c1496` (its initial release). Building Rattle takes hours and needs
  32 GiB of memory; its README says what else it needs.
- For the checks: **Python 3.11 or later with Stim 1.16.0 and NumPy** (`pip install stim==1.16.0 numpy`); **Stim's
  source at tag `v1.16.0`** (<https://github.com/quantumlib/Stim>); **g++** with C++20; **Universal Ctags**;
  `prlimit` and `timeout`.

Compiling needs up to 12 GB of memory. Every script caps the programs it runs and runs them one at a time.

Get the source with `git clone`, and run everything below in its folder.

## Variables

| Variable | What it is |
|---|---|
| `RATTLE` | the folder `rattle` of your built Rattle checkout |
| `STIM_PYTHON` | the Python that has Stim 1.16.0, for example `$HOME/venv/bin/python` |
| `STIM_SOURCE` | optional: Stim's source. Default: `third_party/stim` in this folder, which git ignores |

```bash
git clone --depth 1 --branch v1.16.0 https://github.com/quantumlib/Stim third_party/stim
```

```bash
export RATTLE=/path/to/rattle/rattle STIM_PYTHON=/path/to/venv/bin/python
```

## The programs

```bash
sh build.sh
```

makes `dist/rattlestim` (the default build) and `dist/rattlestim-fast`, with checksums. **They are not proved
builds:** they are compiled with `--unproved`. Other choices made when building are features: `stim/fast_draw`,
`stim/d1_dem_draw`, `stim/graphlike_ignore_as_documented`, and `rattlestim/w64` or `rattlestim/w128` for narrower words
(the feature takes the crate's name).

## As ordinary Rust (experimental)

The source is in Rattle's Rust dialect, and Rust's nightly compiler takes it after small changes that a script makes. No
Rattle is needed:

```bash
python3 tools/as_rust.py rattlestim-rust
cd rattlestim-rust && cargo +nightly build --release
```

The program is `target/release/rattlestim`, and `src/stim` is a library crate named `stim`. `--features fast_draw` gives the
fast build. The other features are
`d1_dem_draw`, `graphlike_ignore_as_documented`, `w64` and `w128`; [docs/OPTIONS.md](docs/OPTIONS.md) says what they do.

The folder must be new or empty: remove it before making it again. Nightly is needed for `std::simd`; this was tried with
1.101.0-nightly. The proofs are about the Rattle build only, and so are the times in the README.

## The checks

Each script builds what it needs, under `build/`, and exits 0 only if every row passes. Times are from one run on a
desktop with 24 cores (Intel Core Ultra 9 285) while it was doing other work; they are a guide only.

| Script | What it checks | Time |
|---|---|---|
| `sh build.sh` (the two programs) | builds `dist/` | 11 s |
| `sh check.sh` | memory, gates, sampling and error models against Stim; the same bytes at every width | 1 min |
| `sh check_bytes.sh` | runs `check.sh`, then the stored bytes of 240 outputs | 1 min |
| `sh check_stab.sh` | Pauli strings, tableaus, flows, Clifford strings | 20 s |
| `sh check_sample.sh` | the tableau simulator and `sample` | 2 min |
| `sh check_events.sh` | reading results, detection events, `sample_dem`, `detect` | 2 min |
| `sh check_circuits.sh` | circuits to tableaus, states and simpler circuits | 30 s |
| `sh check_flows.sh` | flows, inverses, missing detectors, exports | 40 s |
| `sh check_search.sh` | splitting errors and the searches | 1.5 min |
| `sh check_gen.sh` | generators, the error matcher, the Crumble export | 30 s |
| `sh check_cli.sh` | the whole command line | 1 min |
| `sh check_fast.sh` | the fast drawing and noise functions | 7 min |
| `sh check_commands.sh` | the 22 commands against Stim's Python functions | 30 s |
| `sh check_rust.sh` | the ordinary Rust version: our tests, and its output against the Rattle build's; needs `cargo` with nightly Rust | 2 min |
| `python3 docs/differences/check_differences.py` | every difference from Stim 1.16.0 in `docs/differences/differences.toml` | 5 s |
| `proofs/speedups/check.sh` | the proofs about three speedups | 20 s |

`python3 -I check/make_cases.py` makes the circuits of `check/cases` again. The tools `tools/gen_*.py` write the
generated source files from Stim's source; each says how at its head. After running one, put the first line of the
file it replaced, which names Stim's file and the license, back at the head of the new one.

The proof check, `proofs/speedups/check.sh`, also needs Rattle's library and logic as its Bazel build leaves them
checked (`bazel-bin` in `$RATTLE`).
