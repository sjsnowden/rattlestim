#!/bin/sh
# Part of RattleStim. Apache License 2.0; see LICENSE and NOTICE.
# The check of reading results, detection events, sampling an error model. Exits 0 only if
# every row passes.
#
#   1  it builds: the unit tests, and the program at 64, 128 and 256 bits
#   2  the unit tests of every ported Stim file pass, at 64, 128 and 256 bits
#   3  files Stim wrote are read to the same bits, and damaged ones are refused where Stim refuses them
#   4  `convert` is Stim's byte for byte between every pair of formats
#   5  `m2d` gives Stim's detection events, with every option
#   6  `sample_dem --replay_err_in` is Stim's byte for byte
#   7  `sample_dem` has Stim's law, and the errors it writes replay to what it wrote
#   8  `detect` with every option: Stim's bytes where results are certain, its law where they are not
#   9  `sample_dem` and `detect` give the same bytes at 64, 128 and 256 bits
#
# The bounds, shot counts and seeds are in check/events_rows.py.
# RATTLE, STIM_PYTHON, STIM_SOURCE and CASES may be set. Nothing is written outside ./build. Every program is capped,
# and they run one at a time.
set -u
cd "$(dirname "$0")"

: "${RATTLE:?set RATTLE to the folder 'rattle' of a built Rattle checkout (see BUILD.md)}"
: "${STIM_PYTHON:?set STIM_PYTHON to a Python that has Stim 1.16.0 (see BUILD.md)}"
STIM_SOURCE=${STIM_SOURCE:-$PWD/third_party/stim}
[ -d "$STIM_SOURCE/src/stim" ] || { echo "no source of Stim 1.16.0 at $STIM_SOURCE: set STIM_SOURCE (see BUILD.md)" >&2; exit 1; }
export STIM_SOURCE
CAP="prlimit --as=8000000000 timeout 600"
BUILD_CAP="prlimit --as=12000000000 timeout 600"
LIB=$RATTLE/library
unset PYTHONHOME
CASES=${CASES:-$PWD/check/cases}
mkdir -p build/events-work

build() {
    out=$1
    shift
    $BUILD_CAP "$RATTLE/build/rattle" build --unproved -O3 --crate-name "${out}" --output "build/${out}" \
        --library-crates core,os,access,heap,global,alloc,std \
        core="$LIB/core/src/lib.rt" \
        os="$LIB/os/src/lib.rt,core" \
        access="$LIB/access/src/lib.rt,core,os" \
        heap="$LIB/heap/src/lib.rt,core,access,os" \
        global="$LIB/global/src/lib.rt,core" \
        alloc="$LIB/alloc/src/lib.rt,core,global" \
        std="$LIB/std/src/lib.rt,core,access,alloc,global,heap,os" \
        stim=src/stim/lib.rt,core,alloc,std \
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
    rm -f build/unit_tests_events build/events_w64 build/events_w128 build/events_w256 \
        build/events_d1_w64 build/events_d1_w128 build/events_d1_w256
    ok=0
    build unit_tests_events unit_tests_events=src/unit_tests/events_main.rt,core,alloc,std,stim || ok=1
    build events_w64 --feature events_w64/w64 events_w64=src/main.rt,core,alloc,std,stim || ok=1
    build events_w128 --feature events_w128/w128 events_w128=src/main.rt,core,alloc,std,stim || ok=1
    build events_w256 events_w256=src/main.rt,core,alloc,std,stim || ok=1
    build events_d1_w64 --feature stim/d1_dem_draw --feature events_d1_w64/w64 \
        events_d1_w64=src/main.rt,core,alloc,std,stim || ok=1
    build events_d1_w128 --feature stim/d1_dem_draw --feature events_d1_w128/w128 \
        events_d1_w128=src/main.rt,core,alloc,std,stim || ok=1
    build events_d1_w256 --feature stim/d1_dem_draw events_d1_w256=src/main.rt,core,alloc,std,stim || ok=1
    return $ok
}

row_unit() {
    $CAP "$STIM_PYTHON" -I check/events_unit.py --stim "$STIM_SOURCE" --program "$PWD/build/unit_tests_events" \
        --log "$PWD/build/events-work/unit.log"
}

rows() {
    $CAP "$STIM_PYTHON" -I check/events_rows.py "$1" --cases "$CASES" --work "$PWD/build/events-work" \
        --program64 "$PWD/build/events_w64" --program128 "$PWD/build/events_w128" \
        --program256 "$PWD/build/events_w256"
}

rows_d1() {
    $CAP "$STIM_PYTHON" -I check/events_rows.py d1 --cases "$CASES" --work "$PWD/build/events-work" \
        --program64 "$PWD/build/events_d1_w64" --program128 "$PWD/build/events_d1_w128" \
        --program256 "$PWD/build/events_d1_w256"
}

row "1: it builds" row_build
row "2: Stim's tests at every width" row_unit
row "3: reading results" rows readers
row "4: convert" rows convert
row "5: detection events (m2d)" rows m2d
row "6: sample_dem, replayed" rows replay
row "7: sample_dem, random" rows random
row "8: detect" rows detect
row "9: the same bytes at every width" rows widths
row "10: sample_dem, seeded" rows seeded
row "11: sample_dem as rule D1 draws it (feature d1_dem_draw)" rows_d1

if [ $failed -eq 0 ]; then
    echo "all eleven rows pass"
else
    echo "some rows fail"
fi
exit $failed
