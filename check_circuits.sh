#!/bin/sh
# Part of RattleStim. Apache License 2.0; see LICENSE and NOTICE.
# The check of circuits to tableaus, states and simpler circuits. Exits 0 only if every row
# passes.
#
#   1  it builds: the unit tests, and the program at 64, 128 and 256 bits
#   2  the unit tests of every ported Stim file pass, at 64, 128 and 256 bits where they have a width
#   3  the same text as Stim, on the 120 circuits and on random inputs
#   4  the same refusals, without a crash
#   5  state vectors and unitary matrices, within 1e-5 on every amplitude, up to 8 qubits
#   6  what Stim's Python does not reach, and where the port departs from Stim, checked by meaning
#   7  rows 3 to 6 give the same output at 64, 128 and 256 bits
# The counts, seeds and the tolerance are in check/circuits_rows.py.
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
mkdir -p build/circuits-work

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
    rm -f build/unit_tests_circuits build/circuits_w64 build/circuits_w128 build/circuits_w256
    ok=0
    build unit_tests_circuits unit_tests_circuits=src/unit_tests/circuits_main.rt,core,alloc,std,stim || ok=1
    build circuits_w64 --feature circuits_w64/w64 circuits_w64=src/main.rt,core,alloc,std,stim || ok=1
    build circuits_w128 --feature circuits_w128/w128 circuits_w128=src/main.rt,core,alloc,std,stim || ok=1
    build circuits_w256 circuits_w256=src/main.rt,core,alloc,std,stim || ok=1
    return $ok
}

row_unit() {
    $CAP "$STIM_PYTHON" -I check/circuits_unit.py --stim "$STIM_SOURCE" --program "$PWD/build/unit_tests_circuits" \
        --log "$PWD/build/circuits-work/unit.log"
}

rows() {
    $CAP "$STIM_PYTHON" -I check/circuits_rows.py "$1" --cases "$CASES" --work "$PWD/build/circuits-work" \
        --program64 "$PWD/build/circuits_w64" --program128 "$PWD/build/circuits_w128" \
        --program256 "$PWD/build/circuits_w256"
}

row "1: it builds" row_build
row "2: Stim's tests at every width" row_unit
row "3: the same text" rows text
row "4: the same refusals" rows refusals
row "5: state vectors" rows states
row "6: meaning" rows meaning
row "7: the same output at every width" rows widths

if [ $failed -eq 0 ]; then
    echo "all seven rows pass"
else
    echo "some rows fail"
fi
exit $failed
