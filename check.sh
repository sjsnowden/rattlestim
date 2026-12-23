#!/bin/sh
# Part of RattleStim. Apache License 2.0; see LICENSE and NOTICE.
# The build and the first checks: memory, gates, sampling and error models. Exits 0 only if all ten rows pass.
#
# RATTLE and STIM_PYTHON may be set to say where Rattle's repository and a Python with Stim 1.16.0 are.
# Nothing is written outside ./build. Every program is capped, and they run one at a time.
set -u
cd "$(dirname "$0")"

: "${RATTLE:?set RATTLE to the folder 'rattle' of a built Rattle checkout (see BUILD.md)}"
: "${STIM_PYTHON:?set STIM_PYTHON to a Python that has Stim 1.16.0 (see BUILD.md)}"
CASES=${CASES:-$PWD/check/cases}
CAP="prlimit --as=8000000000 timeout 600"
# Compiles only: -O3 needs 9 GiB of address space for its tables.
BUILD_CAP="prlimit --as=12000000000 timeout 600"
LIB=$RATTLE/library
mkdir -p build

# build OUTPUT [OPTION...] CRATE=ROOT,DEPENDENCIES... : one program, with Rattle's library compiled from its sources.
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
    rm -f build/rattlestim build/unit_tests
    ok=0
    build rattlestim rattlestim=src/main.rt,core,alloc,std,stim || ok=1
    build unit_tests unit_tests=src/unit_tests/main.rt,core,alloc,std,stim || ok=1
    return $ok
}

row_unit() {
    $CAP build/unit_tests
}

rows() {
    $CAP "$STIM_PYTHON" -I check/rows.py "$1" --cases "$CASES" --program "$PWD/build/rattlestim" --work "$PWD/build/work"
}

row_unit_dem() {
    rm -f build/unit_tests_dem
    build unit_tests_dem unit_tests_dem=src/unit_tests/dem_main.rt,core,alloc,std,stim || return 1
    $CAP build/unit_tests_dem
}

rows_dem() {
    $CAP "$STIM_PYTHON" -I check/rows_dem.py "$1" --cases "$CASES" --program "$PWD/build/rattlestim" --work "$PWD/build/work"
}

# Row 10: one build at each width. The one of 256 bits is made as row 1 makes it.
row_width() {
    rm -f build/rattlestim_w64 build/rattlestim_w128 build/rattlestim_w256
    ok=0
    build rattlestim_w64 --feature rattlestim_w64/w64 rattlestim_w64=src/main.rt,core,alloc,std,stim || ok=1
    build rattlestim_w128 --feature rattlestim_w128/w128 rattlestim_w128=src/main.rt,core,alloc,std,stim || ok=1
    build rattlestim_w256 rattlestim_w256=src/main.rt,core,alloc,std,stim || ok=1
    [ $ok -eq 0 ] || return 1
    $CAP "$STIM_PYTHON" -I check/rows_width.py --cases "$CASES" --work "$PWD/build/width-work" \
        --program64 "$PWD/build/rattlestim_w64" --program128 "$PWD/build/rattlestim_w128" \
        --program256 "$PWD/build/rattlestim_w256"
}

row "1: it builds" row_build
row "2: memory and gates" row_unit
row "3: no noise, no events" rows noiseless
row "4: one certain fault at a time" rows faults
row "5: with noise" rows noisy
row "6: unit tests of the error model" row_unit_dem
row "7: the format round-trips" rows_dem roundtrip
row "8: the model is Stim's" rows_dem analyze
row "9: refusals" rows_dem refusals
row "10: the same bytes at every width" row_width

if [ $failed -eq 0 ]; then
    echo "all ten rows pass"
else
    echo "some rows fail"
fi
exit $failed
