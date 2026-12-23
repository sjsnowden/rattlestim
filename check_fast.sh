#!/bin/sh
# Part of RattleStim. Apache License 2.0; see LICENSE and NOTICE.
# The check of the fast drawing for any noise, and of noise as a function. Exits 0 only if every
# row passes. The bounds, shot counts and seeds are in check/fast_rows.py.
#
#   1  it builds: the default program, the fast one (feature stim/fast_draw) at 64, 128 and 256 bits, the drawing test
#   2  the drawing alone: each place's rate, the gaps between hits, pairs of places
#   3  the samplers have Stim's statistics, also where every place has its own rate
#   4  the same bytes at every width, and for a batch drawn alone or among others
#   5  noise functions: flat gives Stim's noisy circuits; a file and a spread give the rates asked for
#   6  it is faster where it should be
#
# `sh check_fast.sh mutants` shows that rows 2 and 3 fail when the drawing is broken on purpose (copies of the sources
# under build/fast/mutant; the sources themselves are not touched).
# RATTLE, STIM_PYTHON and CASES may be set. Nothing is written outside ./build. Every program is capped, and they run
# one at a time.
set -u
cd "$(dirname "$0")"

: "${RATTLE:?set RATTLE to the folder 'rattle' of a built Rattle checkout (see BUILD.md)}"
: "${STIM_PYTHON:?set STIM_PYTHON to a Python that has Stim 1.16.0 (see BUILD.md)}"
CASES=${CASES:-$PWD/check/cases}
CAP="prlimit --as=8000000000 timeout 600"
BUILD_CAP="prlimit --as=12000000000 timeout 600"
LIB=$RATTLE/library
unset PYTHONHOME
OUT=build/fast
mkdir -p $OUT/work

# build SOURCE_DIRECTORY OUTPUT [OPTION...] CRATE=ROOT,DEPENDENCIES...
build() {
    src=$1
    out=$2
    shift 2
    $BUILD_CAP "$RATTLE/build/rattle" build --unproved -O3 --crate-name "${out}" --output "$OUT/${out}" \
        --library-crates core,os,access,heap,global,alloc,std \
        core="$LIB/core/src/lib.rt" \
        os="$LIB/os/src/lib.rt,core" \
        access="$LIB/access/src/lib.rt,core,os" \
        heap="$LIB/heap/src/lib.rt,core,access,os" \
        global="$LIB/global/src/lib.rt,core" \
        alloc="$LIB/alloc/src/lib.rt,core,global" \
        std="$LIB/std/src/lib.rt,core,access,alloc,global,heap,os" \
        stim="$src/stim/lib.rt,core,alloc,std" \
        "$@"
}

failed=0
row() {
    name=$1
    shift
    echo "== $name"
    if "$@"; then
        echo "PASS $name"
    else
        echo "FAIL $name"
        failed=1
    fi
}

row_build() {
    rm -f $OUT/plain $OUT/fast_w64 $OUT/fast_w128 $OUT/fast_w256 $OUT/draw_test
    ok=0
    build src plain plain=src/main.rt,core,alloc,std,stim || ok=1
    build src fast_w64 --feature stim/fast_draw --feature fast_w64/w64 fast_w64=src/main.rt,core,alloc,std,stim || ok=1
    build src fast_w128 --feature stim/fast_draw --feature fast_w128/w128 \
        fast_w128=src/main.rt,core,alloc,std,stim || ok=1
    build src fast_w256 --feature stim/fast_draw fast_w256=src/main.rt,core,alloc,std,stim || ok=1
    build src draw_test draw_test=src/unit_tests/fast_main.rt,core,alloc,std,stim || ok=1
    return $ok
}

rows() {
    $CAP "$STIM_PYTHON" -I check/fast_rows.py "$1" --cases "$CASES" --work "$PWD/$OUT/work" \
        --draw "$PWD/$OUT/draw_test" --plain "$PWD/$OUT/plain" --program64 "$PWD/$OUT/fast_w64" \
        --program128 "$PWD/$OUT/fast_w128" --program256 "$PWD/$OUT/fast_w256"
}

# A mutant is a copy of the sources with one line of the drawing changed. Its rows must fail.
mutant() {
    name=$1
    change=$2
    dir=$OUT/mutant/$name
    rm -rf "$dir"
    mkdir -p "$dir"
    cp -r src/. "$dir/src"
    sed -i "$change" "$dir/src/stim/simulators/pooled.rt"
    if cmp -s "$dir/src/stim/simulators/pooled.rt" src/stim/simulators/pooled.rt; then
        echo "the mutant $name changed nothing"
        return 1
    fi
    build "$dir/src" "mutant_${name}_draw" "mutant_${name}_draw=$dir/src/unit_tests/fast_main.rt,core,alloc,std,stim" \
        || return 1
    build "$dir/src" "mutant_${name}_fast" --feature stim/fast_draw \
        "mutant_${name}_fast=$dir/src/main.rt,core,alloc,std,stim" || return 1
    ok=0
    for r in draw samplers; do
        if $CAP "$STIM_PYTHON" -I check/fast_rows.py $r --quick --cases "$CASES" --work "$PWD/$OUT/work" \
            --draw "$PWD/$OUT/mutant_${name}_draw" --plain "$PWD/$OUT/plain" \
            --program64 "$PWD/$OUT/mutant_${name}_fast" --program128 "$PWD/$OUT/mutant_${name}_fast" \
            --program256 "$PWD/$OUT/mutant_${name}_fast" >"$OUT/work/mutant-$name-$r.log" 2>&1; then
            echo "mutant $name: row '$r' PASSED, which it must not"
            ok=1
        else
            echo "mutant $name: row '$r' failed, as it must:"
            grep -m 4 '^WRONG' "$OUT/work/mutant-$name-$r.log"
        fi
    done
    return $ok
}

if [ "${1:-}" = mutants ]; then
    row "a hit is always kept" mutant keep 's/^\( *\)\/\/ MUTANT-KEEP$/\1return true;/'
    row "a batch's stream is that of the one before" mutant stream 's/^\( *\)\/\/ MUTANT-STREAM$/\1let batch = batch \& !1;/'
    exit $failed
fi

row "1: it builds" row_build
row "2: the drawing alone" rows draw
row "3: the samplers have Stim's statistics" rows samplers
row "4: the same bytes" rows bytes
row "5: noise functions" rows noise
row "6: faster where it should be" rows speed

if [ $failed -eq 0 ]; then
    echo "all six rows pass"
else
    echo "some rows fail"
fi
exit $failed
