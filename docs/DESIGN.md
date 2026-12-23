# Design: how draws are counted, and noise as a function

Two rules that the code refers to as D1 and D2.

## D1: the same bytes at every word width

**The output for a circuit, a seed and a number of shots is the same bytes at every word width** (64, 128 or
256 bits, chosen when the program is built).

1. **One stream.** All randomness comes from one generator, seeded once, read as 64-bit numbers in a fixed order.
   Instructions are taken in circuit order, and within an instruction, targets in the order written.
2. **Draws are counted in shots, never in words.** A fair bit per shot takes exactly ⌈shots in the batch ÷ 64⌉
   numbers, and shot *s* gets bit *s* mod 64 of number ⌊*s* ÷ 64⌋. A biased bit per shot takes whatever its method
   needs. That count may depend on the number of shots, the probability and the numbers already drawn, and never on
   the word width. No draw is made for a position past the last shot.
3. **Padding takes nothing and gives nothing.** Bits beyond the last shot of a batch draw no random numbers and never
   reach the output. They may hold anything.
4. **The batch size is fixed by the rule, not by the width.** Shots are done in batches of 1,024, with a shorter last
   batch. Rare-event draws index positions as target × shots in the batch.

**One exception, for `sample_dem`.** By default every batch, the last one too, is drawn as 1,024 shots, as Stim
does, and the shots asked for are written. A seed then gives Stim's bytes. The bytes still do not depend on the
width. A build with the feature `d1_dem_draw` draws as clauses 2 and 4 say (`simulators/dem_draw.rs`).

**What this does not promise.** Not Stim's bytes in general: Stim's own stream depends on its word width. Not the
same bytes across versions: changing the batch size or the way noise is drawn changes the output for a seed.

## D2: fast drawing, and noise as a function

Every sampler draws a sparse set of faults (many independent **places**, each of which fires with its own small
probability and then takes one of a few outcomes) and applies a linear map to them. D2 is about the first step.

### The fast method (`--feature stim/fast_draw`)

1. Stim's method is the default. The fast method is a typed option chosen when the program is built.
2. Each batch of 1,024 shots has its own random stream, made only from the seed and the batch's number. The
   generator is xoshiro256++ seeded through SplitMix64, written from the published algorithms.
3. The same seed gives the same bytes at every word width.
4. Places are grouped by probability within a factor of two, in a fixed order. A group is drawn at its highest rate,
   by the gaps between hits, and each hit is kept with probability equal to its own rate divided by that rate. The law
   is exact up to the arithmetic of the probabilities, whatever the rates are.
5. It has Stim's statistics, not its bytes.

A chain of correlated errors (`E`, `ELSE_CORRELATED_ERROR`) has the law of one place with several outcomes; it may be
drawn link by link, later links closed in a shot where one has fired. A heralded error also records a measurement
when it fires. In builds with the fast method, clause 2 here takes the place of D1's clause 1.

### Noise is a function the user gives (`rattlestim noise`)

- A noise function goes from a place in a noiseless circuit to a noise distribution. A place is an operation, the
  qubits it acts on, the kind of noise (after a gate, before a measurement, after a reset, idling) and when it happens.
- **Flat noise** is the constant function, and the default. **A device** is a function read from a table: CSV with
  the header `kind,qubits,round,rate`. **Spread** draws each qubit's rate once, from a stated distribution and its own
  seed. Anything else is a function written in Rattle against the same type.
- The function is applied before sampling. Function and noiseless circuit give an ordinary noisy circuit in Stim's
  format, so the samplers see only rates and every other tool works on the result unchanged.
- Every rate is checked when applied: between 0 and 1, and a place the table does not name is refused, never taken
  as 0.
- **Idle noise and time.** An optional second table gives how long each operation takes. An idle rate is then per unit
  of time, and a wait of length `t` gets the rate of `t` such steps in a row.
- **Noise at the start of a round** goes on the qubits that hold data, which a finished circuit does not say. How they
  are known is a typed choice: **named** (the user gives the list); **by rule** (the qubits that no instruction inside
  the repeated block measures or resets by itself; the tool prints the list, and refuses where there is no repeated
  block or two blocks differ); or **idle** (no roles: every qubit that nothing acts on during a step gets idle noise).
