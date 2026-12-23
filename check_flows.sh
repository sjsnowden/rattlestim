#!/bin/sh
# Part of RattleStim. Apache License 2.0; see LICENSE and NOTICE.
# The check of flows, inverses, missing detectors and exports. Exits 0 only if every row
# passes.
#
#   1  it builds: the unit tests, and the program at 64, 128 and 256 bits
#   2  the unit tests of every ported Stim file pass, at 64, 128 and 256 bits where they have a width
#   3  the same text as Stim, on the 120 circuits and on random inputs
#   4  the same refusals, without a crash
#   5  whether a circuit has a flow, with signs and without
#   6  our flows, inverses and time reversals by meaning, and where the port departs from Stim
#   7  MPAD and the number of qubits, and inverted measurements
#   8  rows 3 to 7 give the same output at 64, 128 and 256 bits
#
# The counts and seeds are in check/flows_rows.py.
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
mkdir -p build/flows-work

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
    rm -f build/unit_tests_flows build/flows_w64 build/flows_w128 build/flows_w256
    ok=0
    build unit_tests_flows unit_tests_flows=src/unit_tests/flows_main.rt,core,alloc,std,stim || ok=1
    build flows_w64 --feature flows_w64/w64 flows_w64=src/main.rt,core,alloc,std,stim || ok=1
    build flows_w128 --feature flows_w128/w128 flows_w128=src/main.rt,core,alloc,std,stim || ok=1
    build flows_w256 flows_w256=src/main.rt,core,alloc,std,stim || ok=1
    return $ok
}

row_unit() {
    $CAP "$STIM_PYTHON" -I check/flows_unit.py --stim "$STIM_SOURCE" --program "$PWD/build/unit_tests_flows" \
        --log "$PWD/build/flows-work/unit.log"
}

rows() {
    $CAP "$STIM_PYTHON" -I check/flows_rows.py "$1" --cases "$CASES" --work "$PWD/build/flows-work" \
        --program64 "$PWD/build/flows_w64" --program128 "$PWD/build/flows_w128" \
        --program256 "$PWD/build/flows_w256"
}

row "1: it builds" row_build
row "2: Stim's tests at every width" row_unit
row "3: the same text" rows text
row "4: the same refusals" rows refusals
row "5: has flow" rows hasflow
row "6: meaning" rows meaning
row "7: the leftovers" rows leftovers
row "8: the same output at every width" rows widths

if [ $failed -eq 0 ]; then
    echo "all eight rows pass"
else
    echo "some rows fail"
fi
exit $failed
