#!/usr/bin/env python3
# Part of RattleStim. Apache License 2.0; see LICENSE and NOTICE.
"""tie.py: checks that src/{memory,writer,old,new}.rt here are copies of RattleStim's code.

Every function, struct, enum and type in those files must have the text of the real one, after comments, the blocks
between `// <contract>` and `// </contract>`, and white space are taken out, and the renames in RENAMES are undone.
The new code is read from the working tree, the old code from `before/1` (before the first speedup) and
`before/2` (before the other two). What didn't change is
compared with both, except for what only the old code calls. Exits 0 if all of it agrees.
"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
LANES_SWAP = "before/1"  # before the first speedup
REST = "before/2"  # before the second and the third

WORD = "src/stim/mem/simd_word.rt"
BITS = "src/stim/mem/simd_bits.rt"
RANGE = "src/stim/mem/simd_bits_range_ref.rt"
TABLE = "src/stim/mem/simd_bit_table.rt"
UTIL = "src/stim/mem/simd_util.rt"
FRAME = "src/stim/simulators/frame_simulator.rt"
WRITER = "src/stim/io/measure_record_writer.rt"
FORMATS = "src/stim/io/stim_data_formats.rt"

# (item in the copy, impl it is in) -> real file. The aliases `bits::` and `range::` stand for RANGE there and
# `simd_word::` for WORD; here they stand for `memory`.
SHARED = {
    "memory.rt": {
        ("SimdWord", ""): WORD, ("min_bits_to_num_bits_padded", ""): WORD, ("min_bits_to_num_simd_words", ""): WORD,
        ("zero", ""): WORD,
        ("SimdBits", ""): BITS, ("new", "SimdBits"): BITS, ("num_simd_words", "SimdBits"): BITS,
        ("num_bits_padded", "SimdBits"): BITS, ("get", "SimdBits"): BITS,
        ("SimdBitTable", ""): TABLE, ("new", "SimdBitTable"): TABLE, ("num_major_bits_padded", "SimdBitTable"): TABLE,
        ("num_minor_bits_padded", "SimdBitTable"): TABLE, ("row", "SimdBitTable"): TABLE,
        ("row_mut", "SimdBitTable"): TABLE, ("get_index_of_bitword", "SimdBitTable"): TABLE,
        ("transposed", "SimdBitTable"): TABLE, ("transpose_into", "SimdBitTable"): TABLE,
        ("get_u64", ""): RANGE, ("set_u64", ""): RANGE, ("get", ""): RANGE, ("flip", ""): RANGE,
        ("xor_assign", ""): RANGE,
        ("inplace_transpose_64x64_pass", ""): UTIL, ("inplace_transpose_64x64", ""): UTIL,
    },
    "writer.rt": {
        ("SampleFormat", ""): FORMATS, ("MeasureRecordWriter", ""): WRITER, ("push_number", ""): WRITER,
        ("make", "MeasureRecordWriter"): WRITER, ("begin_result_type", "MeasureRecordWriter"): WRITER,
        ("write_bit", "MeasureRecordWriter"): WRITER, ("write_byte", "MeasureRecordWriter"): WRITER,
        ("write_end", "MeasureRecordWriter"): WRITER,
    },
}
# Code that only the old side still calls: compared with the commits before the speedups, and not with the working tree.
GONE = {("transpose_pass", ""): WORD}
OLD = {
    ("inplace_transpose_square", ""): (LANES_SWAP, WORD),
    ("old_exchange_low_indices", "SimdBitTable"): (LANES_SWAP, TABLE),
    ("flip_bit", ""): (REST, FRAME),
    ("transposed_vs_ref", ""): (REST, WRITER),
    ("write_table_data", ""): (REST, WRITER),
}
NEW = {
    ("inplace_transpose_square", ""): (None, WORD), ("exchange", ""): (None, WORD),
    ("transpose_two_passes", ""): (None, WORD), ("transpose_four_lanes", ""): (None, WORD),
    ("new_exchange_low_indices", "SimdBitTable"): (None, TABLE),
    ("transposed_of_first_rows", "SimdBitTable"): (None, TABLE),
    ("flip_bit", ""): (None, FRAME),
    ("write_table_data", ""): (None, WRITER),
}

# How a copy may differ. `==` on an enum has no contract in the Rust dialect, so the copies match on the variant.
RENAMES = [
    (r"\b(old|new)_exchange_low_indices\b", "exchange_low_indices"),
    (r"matches!\(((?:self\.)?format), SampleFormat::(\w+)\)", r"\1 == SampleFormat::\2"),
    (r"^(\s*)pub fn", r"\1fn"),  # private functions had to be named from another file
]

ITEM = re.compile(r"^( *)(?:pub )?(?:const )?(fn|struct|enum|type) (\w+)")
IMPL = re.compile(r"^impl(?:<[^{]*?>)? (?:[\w:]+ for )?(\w+)")


def read(commit, path):
    return (ROOT / path if commit is None else HERE / commit / path).read_text()


def items(text):
    """(name, impl) -> the item's text, from its first line to the line that closes it."""
    text = re.sub(r"^ *// <contract>\n.*?^ *// </contract>\n", "", text, flags=re.S | re.M)
    lines = [line for line in text.splitlines() if not line.lstrip().startswith("//")]
    found, impl, i = {}, "", 0
    while i < len(lines):
        if m := IMPL.match(lines[i]):
            impl = m[1]
        elif lines[i] == "}":
            impl = ""
        if m := ITEM.match(lines[i]):
            start, indent = i, m[1]
            while not (lines[i] == indent + "}" or lines[i].endswith(";") and i == start):
                i += 1
            key = (m[3], impl if indent else "")
            assert key not in found, f"two items named {key}"
            found[key] = "\n".join(lines[start:i + 1])
        i += 1
    return found


def normal(text):
    text = "\n".join(re.sub(r"\s+//.*$", "", line) for line in text.splitlines())
    for pattern, new in RENAMES:
        text = re.sub(pattern, new, text, flags=re.M)
    return re.sub(r"\s+", " ", text)


def main():
    checks = []
    for name, table in SHARED.items():
        checks += [(name, key, commit, path) for key, path in table.items() for commit in (LANES_SWAP, REST, None)]
    checks += [("memory.rt", key, commit, path) for key, path in GONE.items() for commit in (LANES_SWAP, REST)]
    checks += [("old.rt", key, *source) for key, source in OLD.items()]
    checks += [("new.rt", key, *source) for key, source in NEW.items()]
    copies = {name: items((HERE / "src" / name).read_text()) for name in ("memory.rt", "writer.rt", "old.rt", "new.rt")}
    bad = 0
    for name, found in copies.items():
        for key in found.keys() - {k for n, k, *_ in checks if n == name}:
            print(f"{name}: {key} is not tied to anything")
            bad += 1
    sources = {}
    for name, key, commit, path in checks:
        if (commit, path) not in sources:
            sources[commit, path] = items(read(commit, path))
        real_key = (re.sub(r"^(old|new)_", "", key[0]), key[1])
        real = sources[commit, path].get(real_key)
        copy = copies[name].get(key)
        if real is None or copy is None or normal(real) != normal(copy):
            print(f"{name}: {key} differs from {path} at {commit or 'the working tree'}")
            bad += 1
    print(f"tie.py: {len(checks)} comparisons, {bad} problems")
    return bad != 0


sys.exit(main())
