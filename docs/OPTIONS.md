# The options

Where RattleStim offers a choice that Stim does not, the choice is typed: it has a fixed set of values, one of them is the
default, and anything else is refused. This page lists all of them.

- [Chosen when the program is built](#chosen-when-the-program-is-built): how noise is drawn, how the last batch is drawn,
  what one search ignores, how wide a word is.
- [Chosen when it runs](#chosen-when-it-runs): the noise of `rattlestim noise`.
- [Commands that Stim does not have](#commands-that-stim-does-not-have).

Stim's own flags are the same here, and `./rattlestim help sample` and its like explain them. That help is Stim's text: it
lists `diagram`, which is refused, and does not list what is on this page.

The examples run in the folder of the ready-made programs, in the order written.

## Chosen when the program is built

| Choice | Default | The other values | Does it change what a seed gives? |
|---|---|---|---|
| [Drawing noise](#drawing-noise) | Stim's method | `stim/fast_draw` | yes |
| [The last batch of `sample_dem`](#the-last-batch-of-sample_dem) | drawn whole, as Stim does | `stim/d1_dem_draw` | yes, unless the shots are a multiple of 1024 |
| [What the graphlike search ignores](#what-the-graphlike-search-ignores) | as Stim's code does | `stim/graphlike_ignore_as_documented` | it uses no seed |
| [Word width](#word-width) | 256 bits | `rattlestim/w64`, `rattlestim/w128` | no |

`rattlestim` is the default build. `rattlestim-fast` is the build with `stim/fast_draw`. The others you build yourself, as
[BUILD.md](../BUILD.md) says, after adding a line for each to `build.sh`, below the two `build` lines that are there:

```sh
build rattlestim-d1 --feature stim/d1_dem_draw
build rattlestim-documented --feature stim/graphlike_ignore_as_documented
build rattlestim-w64 --feature rattlestim/w64
build rattlestim-w128 --feature rattlestim/w128
```

The examples need a small error model and a small circuit:

```bash
cat > small.dem <<'END'
error(0.1) D0
error(0.2) D1 L0
END
printf 'X_ERROR(0.3) 0\nM 0\nDETECTOR rec[-1]\n' > small.stim
```

### Drawing noise

**Default: Stim's method.** In `sample_dem` it gives Stim's bytes for a seed, on the inputs we tried.

**`stim/fast_draw`:** places where noise can strike are grouped by rate, and the gaps between strikes are drawn. Every
place may have its own rate. The statistics are Stim's; the bytes for a seed are not, and may change between versions of
RattleStim. [DESIGN.md](DESIGN.md), D2, describes the method.

Choose it when you do not need Stim's bytes: for `sample_dem` at noise up to about 1%, and for `sample` and `detect` from about
0.1%. Keep the default when you compare with Stim seed by seed, and for `sample_dem` when noise is high. On surface codes, on one core of one Intel processor, the fast build's time was this
fraction of the default build's (below 1 is faster):

| Command | Distance | 0.01% noise | 0.1% | 1% | 10% |
|---|---|---|---|---|---|
| `sample` | 5 | 1.07 | 0.82 | 0.49 | 0.42 |
| `sample` | 15 | 1.05 | 0.76 | 0.49 | not measured |
| `detect` | 5 | 1.07 | 0.81 | 0.50 | 0.42 |
| `detect` | 15 | 1.06 | 0.75 | 0.48 | not measured |
| `sample_dem` | 5 | 0.13 | 0.22 | 0.75 | 2.79 |
| `sample_dem` | 15 | 0.09 | 0.17 | 0.65 | not measured |

```bash
./rattlestim sample_dem --in small.dem --shots 4 --seed 5
echo and the fast build:
./rattlestim-fast sample_dem --in small.dem --shots 4 --seed 5
```
```text
00
00
00
00
and the fast build:
01
00
01
00
```

One more thing differs. Given a circuit with a bad line, `sample --shots 1` in the default build writes the results that
come before the line and then fails, as Stim does. The fast build reads the whole circuit first and writes nothing.

### The last batch of `sample_dem`

Shots are drawn in batches of 1024.

**Default:** the last batch is drawn whole and only the shots asked for are written. This is what Stim does.

**`stim/d1_dem_draw`:** only the shots asked for are drawn, as `sample` and `detect` do. Choose it if you
want one rule for all three commands. When the last batch is short, its bytes are then not Stim's.

```bash
./rattlestim sample_dem --in small.dem --shots 100 --seed 5 > default.01
./rattlestim-d1 sample_dem --in small.dem --shots 100 --seed 5 > d1.01
cmp -s default.01 d1.01 || echo different
```
```text
different
```

### What the graphlike search ignores

This is for those who call the library's search for a shortest graphlike error, with `ignore_ungraphlike_errors` on. No
command of the program calls it. Stim's documentation and Stim's code disagree about errors written in parts with `^`.

**Default:** every error written with `^` is dropped, as Stim's code and its tests have it.

**`stim/graphlike_ignore_as_documented`:** such an error is kept if each part is graphlike, as Stim's documentation says.
Choose it if your model was decomposed and you want those errors searched.

`search` is a command for the checks, not for use, but it shows the difference. The `1` turns ignoring
on. The default build finds no logical error and answers `error`; the other finds one of two parts:

```bash
printf 'shortg\t1\terror(0.1) D0 L0 ^ D1;error(0.1) D0;error(0.1) D1\n' > case.txt
./rattlestim search < case.txt
./rattlestim-documented search < case.txt
```
```text
error
error(1) D0;error(1) D0 L0
```

### Word width

How many bits the program handles at once: 256, 128 or 64. **The results do not depend on it.** Choose a narrower one to
compare, or to try with small circuits. `width` prints it.

```bash
./rattlestim width
./rattlestim-w128 width
./rattlestim-w64 width
./rattlestim detect --in small.stim --shots 1000 --seed 5 | sha256sum > at256
./rattlestim-w64 detect --in small.stim --shots 1000 --seed 5 | sha256sum > at64
cmp at256 at64 && echo the same bytes
```
```text
256
128
64
the same bytes
```

## Chosen when it runs

`rattlestim noise` reads a circuit **without** noise and writes the same circuit with noise, in Stim's format. Every other
command, and Stim, can read the result. The noise is a function from a place in the circuit to a rate. You give the function
in one of three ways:

| The function | How | When you want it |
|---|---|---|
| [Flat](#flat-noise) | a flag with one rate | a first test; the noise that Stim's `gen` adds, for a circuit of your own |
| [Spread](#spread-noise) | a flag with `low:high` | qubits that differ, when you have no measured rates |
| [A device's table](#a-devices-table) | `--table FILE` | measured rates |

These flags go with them:

| Flag | Values | Default |
|---|---|---|
| `--in`, `--out` | a file | standard input and output |
| `--spread_seed` | a whole number | 0 |
| [`--data_qubits`](#which-qubits-hold-data) | `rule`, `idle`, or a list such as `0,2` | `rule` |
| [`--ticks_per_round`](#how-long-a-round-is) | a whole number | the number of `TICK`s in the repeated block |
| [`--times`](#idle-noise-and-time) | a file | none: a qubit that waits, waits one step |

None of them touches the seed of `sample` or `detect`. The noisy circuit is an ordinary circuit, and other rates give other
samples.

The examples measure the parity of two data qubits, 0 and 2, with qubit 1, three times over:

```bash
cat > check.stim <<'END'
R 0 1 2
TICK
CX 0 1
TICK
CX 2 1
TICK
MR 1
DETECTOR rec[-1]
REPEAT 2 {
    TICK
    CX 0 1
    TICK
    CX 2 1
    TICK
    MR 1
    DETECTOR rec[-1] rec[-2]
}
M 0 2
OBSERVABLE_INCLUDE(0) rec[-1]
END
```

### Flat noise

Each flag takes a rate from 0 to 1. A flag not given adds nothing.

| Flag | Where | What |
|---|---|---|
| `--after_clifford_depolarization` | after each gate | `DEPOLARIZE1` or `DEPOLARIZE2` |
| `--after_reset_flip_probability` | after each reset | the flip the basis notices |
| `--before_measure_flip_probability` | before each measurement | the flip the basis notices |
| `--before_round_data_depolarization` | at the start of each round, on the data qubits | `DEPOLARIZE1` |
| `--idle_depolarization` | on each qubit that waits | `DEPOLARIZE1` |
| `--idle_x`, `--idle_z` | on each qubit that waits | `X_ERROR`, `Z_ERROR` |

The first four have the names they have in `gen`.

```bash
./rattlestim noise --in check.stim --after_clifford_depolarization 0.001 --after_reset_flip_probability 0.002 | head -n 8
```
```text
R 0 1 2
X_ERROR(0.002) 0 1 2
TICK
CX 0 1
DEPOLARIZE2(0.001) 0 1
TICK
CX 2 1
DEPOLARIZE2(0.001) 2 1
```

### Spread noise

`low:high` in place of a rate draws one rate for each qubit, or pair of qubits, between the two (log-uniform). A qubit keeps
its rate through the circuit. `--spread_seed` chooses the draw.

```bash
./rattlestim noise --in check.stim --after_reset_flip_probability 0.001:0.01 --spread_seed 7 | head -n 4
```
```text
R 0 1 2
X_ERROR(0.00927746106819024) 0
X_ERROR(0.008832983366892316) 1
X_ERROR(0.0025862781204650164) 2
```

### A device's table

A CSV file with the header `kind,qubits,round,rate`. Copy this one and change the numbers:

```bash
cat > device.csv <<'END'
kind,qubits,round,rate
after_gate,0 1,,0.004
after_gate,1 2,,0.007
after_reset,0,,0.001
after_reset,1,,0.002
after_reset,2,,0.001
before_measure,0,,0.01
before_measure,1,,0.02
before_measure,1,3,0.05
before_measure,2,,0.01
END
./rattlestim noise --in check.stim --table device.csv > noisy.stim
head -n 10 noisy.stim
```
```text
R 0 1 2
X_ERROR(0.001) 0
X_ERROR(0.002) 1
X_ERROR(0.001) 2
TICK
CX 0 1
DEPOLARIZE2(0.004) 0 1
TICK
CX 2 1
DEPOLARIZE2(0.007) 2 1
```

- `kind` is `after_gate`, `after_reset`, `before_measure`, `before_round`, `idle`, `idle_x` or `idle_z`: the places of the
  flags above.
- `qubits` is one qubit, or two with a space between, in either order.
- `round` is a number from 1, or nothing for every round that has no line of its own. Above, qubit 1 is measured with 0.05
  in round 3. When rates differ by round, repeated blocks are written out.
- **A place that the table does not name is refused, not taken as 0.** To say that there is no noise there, write 0. The
  start of rounds and idling may be left out altogether; if the table has one line of such a kind, it must have every
  place of it.

```bash
grep -c 'X_ERROR(0.05) 1' noisy.stim
./rattlestim detect --in noisy.stim --shots 4 --seed 3 --append_observables
```
```text
1
0010
0000
0000
0000
```

A table cannot be given together with rates.

**For anything else,** write the function in Rattle against the type `NoiseFunction` (`src/stim/noise/function.rt`), and
apply it with `apply_noise` (`src/stim/noise/apply.rt`). `src/stim/noise/table.rt` is an example to start from.

### Which qubits hold data

Noise at the start of a round goes on the data qubits, and a finished circuit does not say which those are. `--data_qubits`
says how they are found:

| Value | The data qubits are | Choose it when |
|---|---|---|
| `rule` (default) | those that nothing in the repeated block measures or resets by itself; the program prints them | the circuit has a repeated block and the list it prints is right |
| a list, `0,2` | those | there is no repeated block, or the rule is wrong for your circuit |
| `idle` | none: noise at the start of a round is refused | every qubit is alike, and you give idle noise instead |

```bash
./rattlestim noise --in check.stim --before_round_data_depolarization 0.002 | head -n 3
```
```text
data qubits by rule: 0 2
R 0 1 2
TICK
DEPOLARIZE1(0.002) 0 2
```

```bash
./rattlestim noise --in check.stim --data_qubits 2 --before_round_data_depolarization 0.002 | head -n 3
```
```text
R 0 1 2
TICK
DEPOLARIZE1(0.002) 2
```

```bash
./rattlestim noise --in check.stim --data_qubits idle --idle_depolarization 0.001 | head -n 4
```
```text
R 0 1 2
TICK
CX 0 1
DEPOLARIZE1(0.001) 2
```

### How long a round is

A round is a number of `TICK`s. If the circuit has a repeated block, it is the number in the block. If it has none, and the
noise depends on rounds, give `--ticks_per_round`:

```bash
printf 'R 0 1\nTICK\nM 1\nTICK\nM 1\n' > flat.stim
./rattlestim noise --in flat.stim --data_qubits 0 --before_round_data_depolarization 0.01 --ticks_per_round 1
```
```text
R 0 1
TICK
DEPOLARIZE1(0.01) 0
M 1
TICK
DEPOLARIZE1(0.01) 0
M 1
```

### Idle noise and time

What stands between two `TICK`s is a layer. Without a time table, a qubit that nothing acts on in a layer waits one step.
With `--times`, a layer lasts as long as its busiest qubit, each other qubit waits for the time that is left, and the idle
rates are per unit of time. The table names every operation that the circuit uses:

```bash
cat > times.csv <<'END'
operation,duration
R,1
CX,0.05
M,0.6
MR,1
END
./rattlestim noise --in check.stim --idle_z 0.001 --times times.csv | head -n 11
```
```text
R 0 1 2
TICK
CX 0 1
Z_ERROR(0.00005004756184123771) 2
TICK
CX 2 1
Z_ERROR(0.00005004756184123771) 0
TICK
MR 1
DETECTOR rec[-1]
Z_ERROR(0.001) 0 2
```

A wait of length *t* gets the rate of *t* steps in a row, so the long wait during `MR` gives 0.001 and the short ones less.

## Commands that Stim does not have

| Command | What it does |
|---|---|
| `noise` | puts noise into a circuit: above |
| `reference_sample` | prints the sample that the simulator measures flips against; in Stim, a method of the Python library |
| 22 more | what Stim offers only in Python: [COMMANDS.md](COMMANDS.md) |
| `dem [--in FILE]` | reads an error model and writes it back, which checks that it can be read |
| `width` | prints the word width |

```bash
printf 'X 0\nM 0\n' | ./rattlestim reference_sample
./rattlestim dem --in small.dem
```
```text
1
error(0.1000000000000000056) D0
error(0.2000000000000000111) D1 L0
```

`stab`, `circuits`, `gencases`, `search` and `leftcases` read test cases for the checks. They are not for use, and may
change or go.

**Without `--seed`** the program seeds itself from the clock, where Stim asks the operating system for randomness. Two runs
started at the same instant could draw alike. If you start many at once, give each its own `--seed`.
