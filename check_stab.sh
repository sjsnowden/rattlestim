#!/bin/sh
# Part of RattleStim. Apache License 2.0; see LICENSE and NOTICE.
# The check of the stabilizers layer. Exits 0 only if every row passes.
#
#   1  it builds: the unit tests, and the program at 64, 128 and 256 bits
#   2  every test of every ported Stim file passes, at 64, 128 and 256 bits
#   3  Pauli strings are Stim's          (at least 1,000 cases, at each width)
#   4  tableaus are Stim's               (at least 1,000 cases, at each width)
#   5  flows and Clifford strings are Stim's (at least 1,000 cases, at each width)
#   6  the output of rows 3 to 5 is the same bytes at every width
#
# The cases are made by check/stab_cases.py from a fixed seed; the expected answers are Stim 1.16.0's.
# RATTLE, STIM_PYTHON and STIM_SOURCE may be set. Nothing is written outside ./build. Every program is capped,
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
mkdir -p build/stab-work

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
    rm -f build/unit_tests_stab build/stab_w64 build/stab_w128 build/stab_w256
    ok=0
    build unit_tests_stab unit_tests_stab=src/unit_tests/stab_main.rt,core,alloc,std,stim || ok=1
    build stab_w64 --feature stab_w64/w64 stab_w64=src/main.rt,core,alloc,std,stim || ok=1
    build stab_w128 --feature stab_w128/w128 stab_w128=src/main.rt,core,alloc,std,stim || ok=1
    build stab_w256 stab_w256=src/main.rt,core,alloc,std,stim || ok=1
    return $ok
}

row_unit() {
    $CAP "$STIM_PYTHON" -I check/stab_unit.py --stim "$STIM_SOURCE" --program "$PWD/build/unit_tests_stab" \
        --log "$PWD/build/stab-work/unit.log"
}

cases() {
    $CAP "$STIM_PYTHON" -I check/stab_cases.py "$1" --work "$PWD/build/stab-work" \
        --program64 "$PWD/build/stab_w64" --program128 "$PWD/build/stab_w128" --program256 "$PWD/build/stab_w256"
}

row "1: it builds" row_build
row "2: Stim's tests at every width" row_unit
rm -f build/stab-work/*.out
row "3: Pauli strings" cases pauli
row "4: tableaus" cases tableau
row "5: flows and Clifford strings" cases flow
row "6: the same bytes at every width" cases widths

if [ $failed -eq 0 ]; then
    echo "all six rows pass"
else
    echo "some rows fail"
fi
exit $failed
