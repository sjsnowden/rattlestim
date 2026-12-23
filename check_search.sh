#!/bin/sh
# Part of RattleStim. Apache License 2.0; see LICENSE and NOTICE.
# The check of splitting errors and the searches. Exits 0 only if every row passes.
#
#   1  it builds: the unit tests, the program at 64, 128 and 256 bits, and Stim's own searches as a reference
#   2  the unit tests of every ported Stim file pass, and those of error_analyzer that split errors
#   3  the error model with each splitting option is Stim's text, from the library and from analyze_errors
#   4  the searches are Stim's text
#   5  the same refusals, without a crash
#   6  by meaning: the parts of split errors, the errors found, and the shortest lengths
#   7  rows 3 to 6 give the same output at 64, 128 and 256 bits
#
# The counts and seeds are in check/search_rows.py, which also
# says where Stim is put right before it is compared.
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
mkdir -p build/search-work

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

# Stim 1.16.0's searches and SAT writer on a bare model, from Stim's own source. Built once.
build_oracle() {
    [ -x build/search_oracle ] && [ build/search_oracle -nt check/search_oracle.cc ] && return 0
    sources=$(grep -v 'cmd/\|diagram\|/gen/\|py/' "$STIM_SOURCE/file_lists/source_files_no_main" |
        sed "s|^|$STIM_SOURCE/|")
    $CAP g++ -std=c++20 -O0 -I"$STIM_SOURCE/src" -ffunction-sections -Wl,--gc-sections -o build/search_oracle \
        check/search_oracle.cc $sources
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
    rm -f build/unit_tests_search build/search_w64 build/search_w128 build/search_w256
    ok=0
    build unit_tests_search unit_tests_search=src/unit_tests/search_main.rt,core,alloc,std,stim || ok=1
    build search_w64 --feature search_w64/w64 search_w64=src/main.rt,core,alloc,std,stim || ok=1
    build search_w128 --feature search_w128/w128 search_w128=src/main.rt,core,alloc,std,stim || ok=1
    build search_w256 search_w256=src/main.rt,core,alloc,std,stim || ok=1
    build_oracle || ok=1
    return $ok
}

row_unit() {
    $CAP "$STIM_PYTHON" -I check/search_unit.py --stim "$STIM_SOURCE" --program "$PWD/build/unit_tests_search" \
        --log "$PWD/build/search-work/unit.log"
}

rows() {
    $CAP "$STIM_PYTHON" -I check/search_rows.py "$1" --cases "$CASES" --work "$PWD/build/search-work" \
        --oracle "$PWD/build/search_oracle" \
        --program64 "$PWD/build/search_w64" --program128 "$PWD/build/search_w128" \
        --program256 "$PWD/build/search_w256"
}

# The typed option `graphlike_ignore_as_documented` (search/graphlike/ignore_rule.rs): Stim's tests pass in a build with
# it, and on two models with an error written in parts the default build finds nothing under
# `ignore_ungraphlike_errors` where that build answers as the default does without the option.
row_documented() {
    rm -f build/unit_tests_documented build/search_documented
    f=graphlike_ignore_as_documented
    build unit_tests_documented --feature stim/$f unit_tests_documented=src/unit_tests/search_main.rt,core,alloc,std,stim &&
        build search_documented --feature stim/$f search_documented=src/main.rt,core,alloc,std,stim || return 1
    $CAP build/unit_tests_documented >build/search-work/documented.log 2>&1 || { tail -5 build/search-work/documented.log; return 1; }
    tail -n 1 build/search-work/documented.log
    parts='error(0.1) D0 ^ D1;error(0.1) D0 L0;error(0.1) D1'
    for m in "$parts" "error(0.1) D0 D1 D2 L0;$parts"; do
        plain=$(printf 'shortg\t0\terror(0.1) D0 ^ D1;error(0.1) D0 L0;error(0.1) D1\n' | $CAP build/search_w256 search)
        [ -n "$plain" ] && [ "$plain" != error ] || return 1
        [ "$(printf 'shortg\t1\t%s\n' "$m" | $CAP build/search_w256 search)" = error ] || return 1
        [ "$(printf 'shortg\t1\t%s\n' "$m" | $CAP build/search_documented search)" = "$plain" ] || return 1
    done
    echo "2 models: skipped by the default build, searched by the documented one"
}

row "1: it builds" row_build
row "2: Stim's tests" row_unit
row "3: the split models" rows split
row "4: the searches" rows searches
row "5: the same refusals" rows refusals
row "6: meaning" rows meaning
row "7: the same output at every width" rows widths
row "8: the documented rule for ignored errors" row_documented

if [ $failed -eq 0 ]; then
    echo "all eight rows pass"
else
    echo "some rows fail"
fi
exit $failed
