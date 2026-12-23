#!/bin/sh
# Part of RattleStim. Apache License 2.0; see LICENSE and NOTICE.
# The check of the commands for what Stim offers only through Python. Exits 0 only if every
# row passes.
#
#   1  it builds: the program at 64, 128 and 256 bits
#   2  every command gives Stim's Python answer (with the other checks' corrections for Stim's faults) on at least
#      100 circuits or models, with each flag; refusals; the same output at every width
#   3  `help` adds the list in check/commands_help_list.txt to Stim's, and every command's example does what it says
#
# The counts and seeds are in check/commands_rows.py. RATTLE, STIM_PYTHON and CASES may be set. Nothing is written
# outside ./build. Every program is capped, and they run one at a time.
set -u
cd "$(dirname "$0")"

: "${RATTLE:?set RATTLE to the folder 'rattle' of a built Rattle checkout (see BUILD.md)}"
: "${STIM_PYTHON:?set STIM_PYTHON to a Python that has Stim 1.16.0 (see BUILD.md)}"
CAP="prlimit --as=8000000000 timeout 600"
BUILD_CAP="prlimit --as=12000000000 timeout 600"
LIB=$RATTLE/library
unset PYTHONHOME
CASES=${CASES:-$PWD/check/cases}
mkdir -p build/commands-work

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
    rm -f build/commands_w64 build/commands_w128 build/commands_w256
    ok=0
    build commands_w64 --feature commands_w64/w64 commands_w64=src/main.rt,core,alloc,std,stim || ok=1
    build commands_w128 --feature commands_w128/w128 commands_w128=src/main.rt,core,alloc,std,stim || ok=1
    build commands_w256 commands_w256=src/main.rt,core,alloc,std,stim || ok=1
    return $ok
}

rows() {
    $CAP "$STIM_PYTHON" -I check/commands_rows.py "$1" --cases "$CASES" --work "$PWD/build/commands-work" \
        --program64 "$PWD/build/commands_w64" --program128 "$PWD/build/commands_w128" \
        --program256 "$PWD/build/commands_w256"
}

row "1: it builds" row_build
row "2: every command" rows text
row "3: help" rows help

if [ $failed -eq 0 ]; then
    echo "all three rows pass"
else
    echo "some rows fail"
fi
exit $failed
