# Release notes

## 0.1.0

The first release: a port of Stim 1.16.0 to Rattle, for Linux, x86-64 with AVX2. Every comparison below is with Stim 1.16.0.

- [Faults of Stim 1.16.0 that are not here](#faults-of-stim-1160-that-are-not-here)
- [Where we differ by choice](#where-we-differ-by-choice)
- [What is new](#what-is-new)
- [Speed](#speed)
- [What is missing](#what-is-missing)

The names in brackets, such as (`heralded-shots-1`), are entries of
[docs/differences/differences.toml](docs/differences/differences.toml), which gives an input for each. A script there runs
the inputs against both programs.

## Faults of Stim 1.16.0 that are not here

There are 32. We looked for each in Stim's issues and pull requests:

- **Fixed since** in Stim's source, and not in a release when we looked: six, marked **fixed since**.
- **Reported and open:** three, marked **open**.
- **Not found there:** the rest. Someone may still have reported them in other words.

The first three groups are about Stim's commands. The others are about functions that Stim offers in Python. RattleStim has
those as functions of its Rattle library, and most also as [commands of its own](docs/COMMANDS.md). Five are in the library
only: `solve_flow_measurements`, appending a circuit to itself, the tag of an inserted instruction, and two in
`broadcast_pauli_errors`.

### Sampling, and detection events (`sample`, `sample_dem`, `m2d`)

- **`sample --shots 1` leaves out the results of heralded errors.** `HERALDED_ERASE(1) 0` gives nothing with one shot, and
  one bit a shot with two. A heralded error records a result, so here it is always written. (`heralded-shots-1`)
- **`sample_dem --replay_err_in` crashes on a large error number in the `hits` format.** The number names no error, so here
  the file is refused. (`replay-hits-index`)
- **`m2d --ran_without_feedback` refuses feedback written with the record second,** as in `XCZ 1 rec[-1]`, though it
  takes the same feedback as `CX rec[-1] 1`. Here both are taken. **Fixed since.** (`feedback-record-second`)

### Error models (`analyze_errors`)

- **`--decompose_errors` loses a detector from an error with more than 32 symptoms.** An error that flips 33 detectors is
  written with 32. Here all are kept. **Fixed since:** [pull request 1123](https://github.com/quantumlib/Stim/pull/1123).
  (`decompose-over-32-detectors`)

### Explaining errors (`explain_errors`)

An explanation has to be an error that flips the detectors it is given for. In these two it is not:

- **A noisy `MPAD` is passed over,** and the next noise channel is blamed for its detector. Here it is explained as a
  flipped measurement. (`explain-noisy-mpad`)
- **A detector that is random by itself is given to the noise before it.** Here the noise is explained by the detector that
  it flips. (`explain-gauge-detector`)

### Searches and SAT problems

- **The graphlike search misses a one-error logical fault when the error names a detector twice.** `D0 D0` flips nothing;
  Stim counts two symptoms. Here the two cancel. (`graphlike-repeated-detector`)
- **`likeliest_error_sat_problem` gives an error of probability 1 a weight above the hard weight,** which makes the file
  invalid. Here the clause is hard: an error that is certain has to happen. (`sat-certain-error`)
- **An observable that no error flips gives a clause with variable 18446744073709551615.** Here no such variable is written.
  (`sat-unflippable-observable`)
- **The header counts clauses that are not written,** those whose weight rounds to 0. Here it counts the clauses written.
  (`sat-header-count`)

### Flows, and reversing time

- **`flow_generators` gives flows that do not hold when `MR`, `MRX` or `MRY` names a qubit twice.** `solve_flow_measurements`
  and `missing_detectors` are affected too. Here every generator holds. **Open:**
  [issue 1109](https://github.com/quantumlib/Stim/issues/1109). (`flows-mr-repeated-qubit`)
- **The flow generators of `MPAD` with several targets have the values in reverse.** Here each value goes with its own
  result. **Open:** [issue 1109](https://github.com/quantumlib/Stim/issues/1109). (`flows-mpad-order`)
- **`solve_flow_measurements` answers None for a flow that can be solved, if others in the same call cannot.** Here each flow
  is answered for itself. **Open:** [issue 1114](https://github.com/quantumlib/Stim/issues/1114).
  (`solve-flow-measurements-row`)
- **`time_reversed_for_flows` gives an invalid circuit when a reset names a qubit twice:** too many measurements, and a
  detector that looks back before the first. Here each target is handled once. **Fixed since:**
  [pull request 1131](https://github.com/quantumlib/Stim/pull/1131). (`time-reversal-repeated-reset`)
- **`time_reversed_for_flows` moves detectors that come before a `SHIFT_COORDS`.** Here detectors keep their coordinates.
  (`time-reversal-shift-coords`)

### Circuits

- **`count_determined_measurements` counts `MPP X0*X0` as not determined.** It always gives 0, so here it counts.
  (`count-determined-repeated-qubit`)
- **`decomposed` drops the flip probability of a measurement:** `M(0.25) 0` becomes `M 0`. Here it is kept, since noise is
  part of the circuit. (`decomposed-flip-probability`)
- **`decomposed` fails on an inverted target,** as in `MX !0`, of eight measurement gates. Here it is decomposed.
  (`decomposed-inverted-measurement`)
- **`decomposed` turns `CZ 0 rec[-1]` into `CX 0 rec[-1]`,** which Stim cannot read back: a record can only be the control.
  Here the record is the control. (`decomposed-classical-cz`)
- **`get_final_qubit_coordinates` joins the coordinates of a qubit that is given them twice.** Here the last ones count.
  (`final-coords-repeated-qubit`)
- **`c += c` can write a target twice.** Here it gives what `c + c` gives. (`append-circuit-to-itself`)
- **After `c.insert(i, other)`, the tag of a `REPEAT` block still points into `other`,** and reads freed memory once `other`
  is gone. Here every instruction owns its data. **Fixed since:**
  [pull request 1131](https://github.com/quantumlib/Stim/pull/1131). (`insert-keeps-tag-reference`)

### Exports: OpenQASM, Quirk, Crumble

- **`to_qasm` defines eight of its fifteen custom gates as some other gate.** `C_ZYX` and `SQRT_Y_DAG` get one definition,
  which is neither. Here each gate has its own angles. (`qasm-gate-definitions`)
- **`to_qasm` writes feedback on a register that it never declares, with gates it never defines,** so the program does not
  load. Here both are declared. (`qasm-feedback-register`)
- **`to_qasm` crashes on a detector that looks back before the first measurement.** Here the circuit is refused.
  (`qasm-lookback-crash`)
- **`to_quirk_url` draws `MYY` and `MZZ` as `MXX`.** Here each has its own parity. (`quirk-yy-zz`)
- **`to_quirk_url` drops the `!` of `SPP !X0`,** which makes it the inverse gate. Here it is kept. (`quirk-inverted-spp`)
- **`to_quirk_url` draws only the last factor of a qubit named twice in a product.** Here it draws the product.
  (`quirk-repeated-qubit`)
- **`to_crumble_url` loses or misplaces the mark of an error inside a `REPEAT`.** Here the mark stands where the error is.
  (`crumble-marks-in-repeat`)
- **A marked Crumble link runs the iterations of a `REPEAT` together,** without the `;` between them, so its circuit is not
  the circuit. Here they are separated. (`crumble-iterations-run-together`)

### The flip simulator (`FlipSimulator.broadcast_pauli_errors`)

- **With `p=0` the error is applied everywhere.** Here `p=0` does nothing. **Fixed since:**
  [pull request 1131](https://github.com/quantumlib/Stim/pull/1131). (`broadcast-p-zero`)
- **The last shots never get an error when the batch size is not a multiple of 64.** Here every shot is drawn. **Fixed
  since:** [pull request 1131](https://github.com/quantumlib/Stim/pull/1131). (`broadcast-tail-shots`)

## Where we differ by choice

None of these is a fault of Stim.

**What a seed gives**

- **Noisy `sample` and `detect` give the same bytes at every vector width, and they are not Stim's.** Stim's bytes for a
  seed depend on the width of its build, and it says that seeds do not carry across machines. We wanted results that can be
  made again elsewhere. (`seed-noisy-sample-detect`)
- **`sample_dem` gives Stim's bytes,** on the inputs tried and in the default build. (`seed-bytes-shared-with-stim`)
- **`sample` without noise gives Stim's bytes only for some numbers of shots,** when results are random. One shot agreed on
  every circuit tried; other numbers mostly did not.
- **The bytes for a seed may change between versions of RattleStim,** above all in the fast build, `rattlestim-fast`. Keep
  the version with the seed.
- **Without `--seed`, the clock is the seed.** Stim asks the operating system for randomness, which Rattle's library did not
  offer us. Give parallel runs their own seeds: two started at the same instant could draw alike. (`no-seed-clock`)
- **Random tableaus, Pauli strings and Clifford strings** come from our own draw, and were not compared with Stim's. In C++
  the draw depends on the implementation. (`library-random-objects`)
- **`broadcast_pauli_errors` draws its own way,** so a seed does not give Stim's bits. Stim's way is what leaves the last
  shots out. (`broadcast-own-draw`)

**What is refused**

- **`sample` refuses a `DETECTOR` or `OBSERVABLE_INCLUDE` that looks back before the first result.** Stim ignores the line.
  The circuit is not valid, and we say so. (`lookback-refused-in-sample`)
- **More than 1000 nested `REPEAT` blocks are refused,** so that a file cannot exhaust the stack. (`nesting-limit`)
- **Very large sizes are refused,** so that a mistaken number gives a message and does not run out of memory. (`size-limits`)

  | Where | Refused |
  |---|---|
  | the library's repetition code generator | a distance over 2^22 |
  | the library's surface and color code generators | a distance over 2047, the limit of the command `gen` here and in Stim |
  | `detect` | over 2^24 qubits, lookback or observables |
  | `m2d` | over 2^24 measurements or detectors in a shot |
  | `convert`, `sample_dem` | over 2^34 bits in a record, or in a model's buffers |
  | a sparse Pauli string | qubit 2^24 or more |

- **A refusal may be worded differently.** We refuse what Stim refuses, but not always in the same text, and the library
  returns errors, since Rattle has no exceptions. (`refusal-messages`)

**What is written**

- **`sample --shots 1` of a circuit with a bad line** writes the results before that line, as Stim does. The fast build
  writes nothing, so that no output looks like a result and is not one. (`shots-1-reads-whole-circuit`)
- **Probabilities that `analyze_errors` makes from `DEPOLARIZE2` can differ in the last places.** Stim uses the C library's
  power function and we use Rattle's. For `DEPOLARIZE2(0.4957098441825229)` we write 0.1567643546803539623 and Stim
  writes 0.1567643546803538235.
- **`explain_errors --single` shows the location that Stim 1.16.0 shows.** Stim's choice among several is arbitrary, and
  its source has changed since, so a later Stim may show another. (`simplest-location-as-stim`)
- **Five more commands,** `stab`, `circuits`, `gencases`, `search` and `leftcases`, read test cases for the checks. They
  are not for use. (`case-commands`)

## What is new

- **The same bytes at 64, 128 and 256 bits** for the same circuit, seed and shots. (`same-bytes-every-width`)
- **`rattlestim noise`** puts noise into a noiseless circuit of your own, with flat rates or rates spread over the qubits.
  Stim adds noise only to the circuits it generates. (`noise-command`)
- **`noise --table`** reads a device's rates by qubit and round, and `--times` says how long operations take, for noise on
  qubits that wait. A noise function can also be written in Rattle. (`noise-table`)
- **22 commands for what Stim offers only in Python,** among them `shortest_error`, `missing_detectors`,
  `detecting_regions`, `flows`, `time_reverse`, `export` and `tableau`. [docs/COMMANDS.md](docs/COMMANDS.md) lists them.
- **An ordinary Rust version,** experimental: `tools/as_rust.py` writes the source as a Cargo project for nightly Rust. A
  check holds its output to that of the Rattle build. No proof covers it.
- **`reference_sample` and `dem`** as commands. (`reference-sample-command`, `dem-command`)
- **Typed options** for how noise is drawn, how the last batch of `sample_dem` is drawn, what the graphlike search ignores,
  the word width, and how the data qubits are known. [docs/OPTIONS.md](docs/OPTIONS.md) describes each.
- **Three functions rewritten for speed are proved** in AnTT, Rattle's proof language, to give the same results as the code
  they replaced: the transpose, the flip of a noise bit, and the writing of results. [The report](proofs/speedups/REPORT.md) states the theorems and their limits. Nothing else is proved.

## Speed

The [README](README.md#speed) has the times, where we are slower among them.

What was changed in the port, with the same output:

- the random generator refills in three loops without remainders, and a noise hit is split with one division;
- the transpose no longer writes lanes one at a time, and does its passes two at a time (proved);
- in the format `b8` a shot's bytes are written straight to the output (proved for the bytes written, if both versions return);
- a noise bit is indexed directly (proved);
- only the rows that hold results are transposed, not the whole padded table (proved for the bytes written, if both
  versions return).

The option `stim/fast_draw` draws noise by another method, and changes the bytes.

## What is missing

- **Diagrams are coming.** `diagram` is refused in this version. (`diagram`)
- **There is no Python package,** no Cirq glue and no `sinter`. Most of what Stim offers only in Python is
  here as [commands](docs/COMMANDS.md), but not all. There is a command line program and there are Rattle crates. (`python-package`)
- **Only Linux on x86-64 with AVX2.**
- **It has not been audited for untrusted input,** and Rattle is a research preview.
