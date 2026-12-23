# Commands for what Stim offers only through Python

Stim 1.16.0 offers these as methods of its Python package. RattleStim also has them as commands, so they can be run
with the program alone. Each reads `--in` (default: standard input) and writes `--out` (default: standard output).
`rattlestim help NAME` explains one, with its flags.

| Command | What it does | Example |
|---|---|---|
| `simplify` | Rewrites a circuit using only H, S, CX, M, R and noise | `rattlestim simplify --in c.stim` |
| `inverse` | The inverse of a unitary circuit | `rattlestim inverse --in c.stim` |
| `remove_noise` | Takes the noise out of a circuit | `rattlestim remove_noise --in c.stim` |
| `inline_feedback` | Replaces classically controlled Paulis by changes to detectors | `rattlestim inline_feedback --in c.stim` |
| `flatten` | Unrolls the loops of a circuit or, with `--dem`, an error model | `rattlestim flatten --dem --in m.dem` |
| `remove_tags` | Takes the tags out of a circuit or error model | `rattlestim remove_tags --in c.stim` |
| `time_reverse` | Reverses a QEC circuit in time, keeping its flows | `rattlestim time_reverse --flow '1 -> X' --in c.stim` |
| `stats` | Counts qubits, measurements, detectors and more | `rattlestim stats --in c.stim` |
| `flows` | Generators of the stabilizer flows | `rattlestim flows --in c.stim` |
| `has_flow` | Whether a circuit has given stabilizer flows | `rattlestim has_flow --flow 'X_ -> XX' --in c.stim` |
| `missing_detectors` | Detectors the circuit has not declared | `rattlestim missing_detectors --in c.stim` |
| `detecting_regions` | Where each detector is sensitive, tick by tick | `rattlestim detecting_regions --targets D0 --in c.stim` |
| `count_determined` | How many measurements have determined results | `rattlestim count_determined --in c.stim` |
| `coordinates` | Coordinates of qubits and detectors | `rattlestim coordinates --in c.stim` |
| `shortest_error` | A shortest graphlike logical error | `rattlestim shortest_error --in c.stim` |
| `undetectable_errors` | Searches all errors for a logical error | `rattlestim undetectable_errors --dont_explore_detection_event_sets_with_size_above 4 --dont_explore_edges_with_degree_above 4 --in c.stim` |
| `sat_problem` | The search for a logical error as a MaxSAT problem | `rattlestim sat_problem --in c.stim --out problem.wcnf` |
| `export` | To OpenQASM, a Quirk link or a Crumble link | `rattlestim export --to qasm --open_qasm_version 3 --in c.stim` |
| `tableau` | Between circuits, tableaus, stabilizers, state vectors and unitaries | `rattlestim tableau --in c.stim` |
| `stabilizers` | Stabilizers of the state a circuit prepares | `rattlestim stabilizers --canonicalize --in c.stim` |
| `state_vector` | The state vector a circuit prepares | `rattlestim state_vector --in c.stim` |
| `propagate` | Moves a Pauli string through a circuit | `rattlestim propagate --pauli 'X_' --in c.stim` |

Four things to know:

- A value that starts with `-` needs `=`, as in `--pauli=-XZ`.
- Give several flows to `--flow` with commas, or use `--flow_file`. If `--flow` is repeated, only the first is read.
- `time_reverse` writes the reversed flows only with `--flows_out`.
- `export --to crumble --mark` takes files of error models.

`check_commands.sh` holds each to the answer of Stim's Python function, except where Stim is wrong
([differences/differences.toml](differences/differences.toml)).
