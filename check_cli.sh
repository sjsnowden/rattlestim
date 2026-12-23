#!/bin/sh
# Part of RattleStim. Apache License 2.0; see LICENSE and NOTICE.
# The check of the whole command line, and of parts of the library no other check reaches. Exits 0 only if
# every row passes.
#
#   0  it builds: the unit tests, and the program at 64, 128 and 256 bits
#   1  every test of Stim outside `diagram` runs and passes in a unit test program of ours, at 64, 128 and 256 bits
#      where it has a width; what is left out is named in check/cli_unit.py
#   2  help is Stim's, byte for byte
#   3  choosing the command: Stim's output, error text and exit status
#   4  arguments: every flag of every command missing its value, given twice, misspelt, out of range or not allowed;
#      files and standard input and output
#   5  every command end to end, at least 1,000 seeded command lines
#   6  `repl` gives Stim's output where measurements are certain
#   7  those parts of the library, against Stim's Python or by meaning
#   8  rows 2 to 7 give the same output at 64, 128 and 256 bits
#   9  every place docs/PORT-INVENTORY.md names is in the port and nothing is undecided (needs universal-ctags)
#
# The counts and seeds are in check/cli_rows.py. RATTLE, STIM_PYTHON, STIM_SOURCE and CASES may be set. Nothing is
# written outside ./build. Every program is capped, and they run one at a time.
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
mkdir -p build/cli-work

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
    rm -f build/unit_tests_cli build/cli_w64 build/cli_w128 build/cli_w256
    ok=0
    build unit_tests_cli unit_tests_cli=src/unit_tests/cli_main.rt,core,alloc,std,stim || ok=1
    build cli_w64 --feature cli_w64/w64 cli_w64=src/main.rt,core,alloc,std,stim || ok=1
    build cli_w128 --feature cli_w128/w128 cli_w128=src/main.rt,core,alloc,std,stim || ok=1
    build cli_w256 cli_w256=src/main.rt,core,alloc,std,stim || ok=1
    return $ok
}

# The unit test programs, all of them: row 1 holds Stim's tests against what they run.
UNIT="main dem circuits events flows gen sample search stab"

row_unit() {
    set --
    for p in $UNIT; do
        prog=unit_tests_$p
        [ "$p" = main ] && prog=unit_tests
        root=src/unit_tests/${p}_main.rt
        [ "$p" = main ] && root=src/unit_tests/main.rt
        rm -f "build/$prog"
        build "$prog" "$prog=$root,core,alloc,std,stim" || return 1
        set -- "$@" --program "$p=$PWD/build/$prog"
    done
    $CAP "$STIM_PYTHON" -I check/cli_unit.py --stim "$STIM_SOURCE" --program "cli=$PWD/build/unit_tests_cli" "$@" \
        --log "$PWD/build/cli-work/unit.log"
}

rows() {
    $CAP "$STIM_PYTHON" -I check/cli_rows.py "$1" --cases "$CASES" --work "$PWD/build/cli-work" \
        --program64 "$PWD/build/cli_w64" --program128 "$PWD/build/cli_w128" \
        --program256 "$PWD/build/cli_w256"
}

row "0: it builds" row_build
row "1: Stim's tests at every width" row_unit
row "2: help" rows help
row "3: choosing the command" rows choose
row "4: arguments" rows args
row "5: every command end to end" rows e2e
row "6: repl" rows repl
row "7: the other parts of the library" rows leftout
row "8: the same output at every width" rows widths
row "9: the list of what the port has is checked" python3 -I tools/port_inventory.py --check

if [ $failed -eq 0 ]; then
    echo "all ten rows pass"
else
    echo "some rows fail"
fi
exit $failed
