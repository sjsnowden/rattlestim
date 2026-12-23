# RattleStim

RattleStim simulates stabilizer circuits from the command line. It is a port of [Stim](https://github.com/quantumlib/Stim)
1.16.0 to Rattle, a language in the style of Rust in which code can be proved. It reads Stim's circuits and error models,
takes Stim's commands and flags, and writes Stim's formats.

**It is independent of Stim and its authors, who have not reviewed or endorsed it.** The design, the algorithms, the file
formats, the help texts and many of the tests are theirs.

This is version 0.1.0, for **Linux, x86-64 with AVX2**.

## A first run

Download the ready-made programs from this repository's Releases page, unpack them into a folder, and open a shell there. They need nothing else installed.

```bash
sha256sum -c SHA256SUMS
```
```text
rattlestim: OK
rattlestim-fast: OK
```

Make a surface code with noise, and sample its detectors and its logical observable (the last column):

```bash
./rattlestim gen --code surface_code --task rotated_memory_z --distance 3 --rounds 3 --after_clifford_depolarization 0.01 > surface.stim
./rattlestim detect --in surface.stim --shots 5 --seed 1 --append_observables
```
```text
0000000000000000011010000
0000000000000000000000000
0000001100000001001000001
0000000000010000000000000
0000000000000000010000000
```

Turn the circuit into an error model for a decoder:

```bash
./rattlestim analyze_errors --in surface.stim --decompose_errors > surface.dem
head -n 2 surface.dem
```
```text
error(0.002673815958446297981) D0
error(0.002673815958446297981) D0 D1
```

`./rattlestim help` lists the commands, Stim's and then ours; `./rattlestim help sample` explains one.

## Is it for you?

**It may be, if** you use Stim's command line on such a machine and want one of these:

- **32 faults of Stim 1.16.0 are not here.** Six are in its commands, and the rest in functions it offers in Python. Of the
  32, 27 concern something you can run from the shell here. The [release notes](RELEASE-NOTES.md) list all of them, and say
  which are fixed in Stim's source since.
- **22 commands for what Stim offers only in Python:** the shortest logical error, missing detectors, detecting regions,
  flows, OpenQASM export and more, without Python. [docs/COMMANDS.md](docs/COMMANDS.md) lists them.
- **A seed gives the same bytes at every vector width.** Stim's noisy samples for a seed depend on the width of its build.
- **Noise for a circuit of your own.** `rattlestim noise` puts noise into a noiseless circuit: flat, spread from qubit to
  qubit, or from a table of a device's rates.
- **Typed options.** How noise is drawn, how wide a word is and how a circuit's data qubits are found are choices with a
  stated default: [docs/OPTIONS.md](docs/OPTIONS.md).

**It is also for you if** you want to play with Rattle and AnTT.

**It is not, if** you need one of these:

- **Python.** There is no Python package, and nothing in place of `sinter` or the Cirq glue.
- **Diagrams.** `diagram` is refused in this version. Diagrams are coming.
- **Stim's bytes for a seed, in every command.** In the default build, `sample_dem` gave Stim's bytes on every
  input we tried. `sample` and `detect` do not give them; there the checks compare statistics.
- **Another system or processor.**
- **To read files you do not trust.** It has not been audited for that.

Rattle itself is a research preview.

## Speed

Which program is faster depends on the command, the circuit and how Stim was built. These are milliseconds for a whole run
on rotated surface codes at 0.1% noise, on one core of one Intel Core Ultra 9 285. Samples are 1,000,000 shots at distance 5
and 100,000 at distance 15, written in the format `b8`; rounds equal the distance:

| Command | Distance | Stim, `pip` | Stim, AVX2 | `rattlestim` | `rattlestim-fast` |
|---|---|---|---|---|---|
| `sample` | 5 | 60 | 46 | 35 | 28 |
| `sample` | 15 | 100 | 72 | 84 | 64 |
| `detect` | 5 | 55 | 47 | 37 | 30 |
| `detect` | 15 | 94 | 73 | 78 | 58 |
| `sample_dem` | 5 | 110 | 91 | 117 | 25 |
| `sample_dem` | 15 | 365 | 297 | 431 | 75 |
| `analyze_errors --decompose_errors` | 5 | 14 | 5.6 | 3.1 | 3.1 |
| `analyze_errors --decompose_errors` | 15 | 172 | 131 | 46 | 46 |

"Stim, `pip`" is Stim 1.16.0 as `pip install stim` gives it, with Python's start-up. "Stim, AVX2" is built from source with
`-DCMAKE_BUILD_TYPE=Release -DSIMD_WIDTH=256`. Each time is the median of repeated runs, the programs taking turns. We measured more codes, distances 3 to 15, and noise from 0.01% to 1%, with 10% on one code. In those measurements:

- **`analyze_errors` was faster than every Stim we timed,** at least twice as fast on surface codes of distance 9 and 15.
- **`sample` and `detect` took no longer than with Stim from `pip`.** Against Stim built for AVX2 the default build took up
  to 1.2 times as long; it was faster on small codes.
- **`sample_dem` is slower in the default build,** up to 1.6 times as long as Stim built for AVX2.
- **`rattlestim-fast` ran `sample_dem` at least 2.5 times as fast as every Stim** on surface codes of distance 5 to 15 at 0.1%
  noise and below. **It is slow when noise is high:** about three times as long as Stim at 10%. For a seed it does not give
  Stim's bytes. [docs/OPTIONS.md](docs/OPTIONS.md) says when to choose it.

**These are whole programs, start-up included,** and Python with Stim takes about 10 ms to start. If you call Stim from a Python
program that is already running, that cost is gone: `sample` was then up to 1.13 times as slow here as in Stim, and
`analyze_errors` on small circuits, which is mostly start-up, was faster in Stim.

Other processors, AMD's among them, were not measured.

## As ordinary Rust (experimental)

`python3 tools/as_rust.py FOLDER` writes this source as a Cargo project, which nightly Rust builds in about a minute without
Rattle. A check holds its output to that of the Rattle build. No proof covers it, but Rust's compiler checks memory safety,
and the source has no `unsafe` code. [BUILD.md](BUILD.md) says how.

## What is proved, and what is tested

Three functions rewritten for speed are proved, in Rattle's proof language AnTT, to give the same results as the code they
replaced: the transpose of a table of bits, the flip of a noise bit, and the writing of results.

- The proofs are about annotated copies of the code. A script holds the copies against the source.
- For the third, the bytes written are proved the same if both versions return.
- [proofs/speedups/REPORT.md](proofs/speedups/REPORT.md) states each theorem, what is not proved, and what it rests on.

**Nothing else is proved.** The ready-made programs are built with Rattle's `--unproved`, which skips all proofs. Rattle gives
no guarantee for such builds, and says that in them even safe code can corrupt memory. The rest is tested, much of it by comparing with Stim 1.16.0: [BUILD.md](BUILD.md) lists the checks and how to run them.

## Where the rest is

| File | What is in it |
|---|---|
| [docs/OPTIONS.md](docs/OPTIONS.md) | every option that Stim does not have, with examples |
| [docs/COMMANDS.md](docs/COMMANDS.md) | the 22 commands for what Stim offers only in Python |
| [RELEASE-NOTES.md](RELEASE-NOTES.md) | every difference from Stim 1.16.0, with the reason |
| [docs/differences/differences.toml](docs/differences/differences.toml) | the differences with inputs that show them, which a script runs |
| [BUILD.md](BUILD.md) | building from source, and the checks |
| [docs/DESIGN.md](docs/DESIGN.md) | how random draws are counted, and how noise is drawn |

## Licence

Apache License 2.0, as Stim's: [LICENSE](LICENSE). [NOTICE](NOTICE) credits Stim and Rattle. If you publish results,
cite Stim: its repository says how.
