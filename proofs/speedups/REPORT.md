# What is proved about three speedups

Three speedups of RattleStim, proved in AnTT to give the same results as the code they replaced. `flip_bit` is the
version with the assertion that keeps the bounds check.

**Proved for all three, with the limits below.** Speedup 3 is proved for the bytes that are written, not for the
memory in between. That the new `write_table_data` doesn't panic where the old one returned is argued here, not proved.

## The check

    prlimit --as=12000000000 timeout 600 proofs/speedups/check.sh

It takes about 20 seconds. It runs `tie.py`, then Rattle's `contracts`,
`theorem` and `typing` steps, and writes only to `proofs/speedups/build`, which can be deleted.

## The theorems

Each is the contract of a function in [`src/same.rt`](src/same.rt) that runs the old code on one copy of the memory and
the new code on another. `requires` says that the copies start equal. `L` is the number of 64-bit lanes in a word;
`Width L` says that it is 1, 2 or 4.

| Speedup | Function | Checked statement |
|---|---|---|
| 1, lane swap | `inplace_transpose_square` | `before.old ≡ after.old` gives `0 < stride → before.new ≡ after.new` |
| 1, its caller | `exchange_low_indices` | `before.old ≡ after.old` gives `before.new ≡ after.new` |
| 2, noise flip | `flip_bit` | `before.old ≡ after.old` gives `before.new ≡ after.new`, for any `L`, row, shot and value |
| 2, its panics | `flip_bit_panics` | For either version: if it returns, `InTable L table major minor`; if it panics, `¬ InTable L table major minor` |
| 3, the table | `transposed` | `Width L →` same shape, and in every row the same first `lanes_for L major rows` lanes |
| 3, the output | `write_table_data` | `before.old ≡ after.old` gives `Width L → before.new ≡ after.new × result.0 ≡ result.1` |

`lanes_for L major rows` is `min ((rows + 63) / 64) (major * L)`: the lanes that `rows` measurements fill. In the last
row `before` and `after` are the two `out` buffers, so the bytes appended and the `Result` are the same.

An `ensures` speaks of calls that return. Panics and endings are separate clauses, and here is what they give:

- **`inplace_transpose_square`, `exchange_low_indices`, `flip_bit` and `transposed`** also have `total_if` and `panics_only_if`. If the old code accepted the input, the pair
  of calls ends and doesn't panic: under `Width L × HasSquare`, `Width L × IsWhole`,
  `Width L × InTable × minor words * (64 * L) < 2 ^ 64`, and
  `Width L × CanTurn L table × 4 * ((rows + 63) / 64 * 64) < 2 ^ 64`. `HasSquare`, `IsWhole`, `InTable` and
  `CanTurn` are the old code's own checks. The two bounds are new, and are described below.
- **`write_table_data` has neither clause.** The theorem says that if both versions return, they agree.

## Where the new code accepts something else

1. **Speedup 1, `stride = 0`.** The two versions can differ, since both rows are then the same row. The only caller
   outside the tests is `exchange_low_indices`. Its stride is the number of words in a row, and with none its loop
   doesn't run, so its theorem has no such condition.
2. **Speedup 2: nothing, for a table that `SimdBitTable::new` made.** `flip_bit_panics` takes a flag that chooses the
   version, and none of its clauses mentions the flag. It requires `Width L × IsRectangle L table`: the words are exactly
   the rows, and the bits of a row number less than 2^64. `new_table` proves that for every table that
   `SimdBitTable::new` returns, and `flip_bit_panics` that a flip keeps it. For a table with words left over after its
   last row, the new code can accept a row that the old one refused. With 2^64 bits or more in a row, only the new
   code panics.
3. **Speedup 3, lanes past the rows in use** may be zero where the old table held copies. They are never written out.
4. **Speedup 3, about 2^62 measurements or more.** `rows + 63` or `4 * used` can overflow, and the new code then panics.
   The old one returns if there are no shots. With at least one shot and one measurement, a table that the old code
   accepts has fewer than 2^58 rows, so this can't happen. That bound is argued, not checked.

## Not proved

- **That the new `write_table_data` returns whenever the old one does.** The argument: its first step accepts what
  the old one's did, but for item 4 (this is proved, as `transposed`). From there on the statements are the same, and
  they read the same row lengths and the same lanes. It isn't a theorem because the contracts here don't state when
  the writer's counters overflow.
- **That a refused shot ends in a panic.** It is proved that neither version returns for one. The new code then runs a
  failed `assert!`, and Rattle's library doesn't say that this ends.
- **That every table in RattleStim is an `IsRectangle`.** It is proved for those from `SimdBitTable::new`. By reading,
  `destructive_resize` is the only other code outside the tests that sets a table's size, and it sets the words to match.
- **Anything about widths other than 1, 2 and 4**, except for `flip_bit`'s value.
- **Running out of memory.** Rattle doesn't count it as a panic. The new code allocates tables of the same sizes, and
  has one block of 64 words on the stack.
- **The rest of RattleStim.** No theorem says that other callers don't depend on the lanes in item 3. By a text search,
  only `write_table_data` calls `transposed_of_first_rows`.

## What it rests on

- **The proofs are about copies.** `src/memory.rt`, `writer.rt`, `old.rt` and `new.rt` restate the code, with contracts
  between `// <contract>` lines. `tie.py` compares each function, struct and enum with the real one, 114 comparisons in
  all: the new code with the working tree, the old with the copies in `before/1` and `before/2`, and unchanged code with all three.
  `transpose_pass`, which only the old code still calls, is compared with both old copies. No
  change in `src/stim` was needed. If one of the tied functions there changes, `tie.py` fails.
- **`tie.py` allows these differences:** comments, white space and contracts; `pub` on functions; the names
  `old_exchange_low_indices` and `new_exchange_low_indices`; and `matches!(format, SampleFormat::X)` for
  `format == SampleFormat::X`, since the derived `==` has no contract in the Rust dialect. It doesn't compare `use` lines
  or derives. Which file `bits::`, `range::` and `simd_word::` stand for is written in its tables, by hand.
- **Rattle's front end, its AnTT checker and its library's contracts,** as already built in Rattle's `bazel-bin`.
- **No axiom, `assume` or other trusted item was added.** `check.sh` searches for them by name.

## The `b8` loop

For `b8` the new `write_table_data` puts each shot's bytes straight into `out`: the whole words, the bytes left over, and a
last byte with the bits past the results masked off. The old one made them one at a time with `MeasureRecordWriter`. The
theorem of speedup 3 is unchanged and covers it. `proofs/Bytes.antt` proves that the writer gives those bytes in `b8`,
wherever the DETS split lies, and `proofs/PrintedBytes.antt` proves the loops. With the mask left out, in the source and
in the copy, `theorem` exits 1.

`out.reserve` is given `num_shots * ((num_measurements + 7) / 8)`. That product can overflow only if there are more shots
or measurements than a table that the first step accepts can hold. This is argued, not checked, like item 4 above.

## The transpose

`inplace_transpose_square` now does its six bit passes two at a time (`transpose_two_passes`), and for words of four
lanes moves the lanes by interleaving twice (`transpose_four_lanes`). Other widths keep the loop over lanes. The
theorems for `inplace_transpose_square` and `exchange_low_indices` are unchanged and cover it.

`proofs/Quads.antt` proves that two exchanges done together, on four rows at a time, are the two done one after the
other. It also proves that `interleave` twice gives the two exchanges of lanes, from the lane order that Rattle's library
states for it. `proofs/NewPasses.antt` proves the two loops from that. The old side's proof is as it was.

On copies with the same mistake in the source and in `src/new.rt`, `tie.py` passed and `theorem` exited 1 for each of
these: the operands of an `interleave` exchanged, which exchanges lanes; two of the four written words exchanged; and one
bit wrong in a mask.

## Does the check notice a mistake?

On scratch copies, `theorem` exited 1 for each of these changes to the new code: transposing only half of the measurements,
swapping on `lane & b == 0`, masking the shot with 31, leaving
out `flip_bit`'s assertion, and writing `<=` in it. `tie.py` failed for a wrong lane and for a wrong step of `first`.

## Where things are

- [`specs/Lib.antt`](specs/Lib.antt): every definition that the statements use. Start with `Width`, `InTable`, `IsRectangle`,
  `HasSquare`, `IsWhole`, `CanTurn`, `lanes_for` and `SameLanes`.
- `proofs/`: the proofs. Both versions are proved to compute one function of the input: `square`, `flip_bit`, `turned`
  or `table_bytes`. `Blocks.antt` and `Turning.antt` show that the 64x64 transpose agrees with the vector one.
