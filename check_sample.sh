#!/bin/sh
# Part of RattleStim. Apache License 2.0; see LICENSE and NOTICE.
# The check of the tableau simulator and the sample command. Exits 0 only if every row passes.
#
#   1  it builds: the unit tests, and the program at 64, 128 and 256 bits
#   2  the unit tests of every ported Stim file pass, at 64, 128 and 256 bits
#   3  reference samples are Stim's: the 120 circuits and 600 random ones
#   4  on circuits whose every measurement is determined, `sample` gives Stim's bits
#   5  every result format is byte for byte Stim's
#   6  random measurements have Stim's law: rates, detector parities, joint distributions
#   7  `sample` gives the same bytes at 64, 128 and 256 bits
#   8  1,000 flow products that Stim accepts agree with Stim's
#
# The bounds, shot counts and seeds are in check/sample_rows.py.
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
mkdir -p build/sample-work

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
    rm -f build/unit_tests_sample build/sample_w64 build/sample_w128 build/sample_w256
    ok=0
    build unit_tests_sample unit_tests_sample=src/unit_tests/sample_main.rt,core,alloc,std,stim || ok=1
    build sample_w64 --feature sample_w64/w64 sample_w64=src/main.rt,core,alloc,std,stim || ok=1
    build sample_w128 --feature sample_w128/w128 sample_w128=src/main.rt,core,alloc,std,stim || ok=1
    build sample_w256 sample_w256=src/main.rt,core,alloc,std,stim || ok=1
    return $ok
}

row_unit() {
    $CAP "$STIM_PYTHON" -I check/sample_unit.py --stim "$STIM_SOURCE" --program "$PWD/build/unit_tests_sample" \
        --log "$PWD/build/sample-work/unit.log"
}

rows() {
    $CAP "$STIM_PYTHON" -I check/sample_rows.py "$1" --cases "$CASES" --work "$PWD/build/sample-work" \
        --program64 "$PWD/build/sample_w64" --program128 "$PWD/build/sample_w128" --program256 "$PWD/build/sample_w256"
}

row "1: it builds" row_build
row "2: Stim's tests at every width" row_unit
row "3: reference samples" rows reference
row "4: determined measurements" rows determined
row "5: result formats" rows formats
row "6: the law of random measurements" rows laws
row "7: the same bytes at every width" rows widths
row "8: flow products" rows flows

if [ $failed -eq 0 ]; then
    echo "all eight rows pass"
else
    echo "some rows fail"
fi
exit $failed
