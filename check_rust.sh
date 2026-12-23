#!/bin/sh
# Part of RattleStim. Apache License 2.0; see LICENSE and NOTICE.
# The ordinary Rust version (tools/as_rust.py) against the Rattle build. Needs cargo with a nightly toolchain, named by
# RUST_TOOLCHAIN if it is not `nightly`. Nothing is written outside ./build.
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
    rm -rf build/rust_src build/rust_fast build/rust_plain
    # The compiled parts are kept from run to run, and made again where the source has changed.
    python3 -I tools/as_rust.py build/rust_src || return 1
    cargo="prlimit --as=16000000000 timeout 600 cargo +${RUST_TOOLCHAIN:-nightly}"
    (cd build/rust_src && $cargo build --release --offline --target-dir ../rust_target >../rust_build.log 2>&1) ||
        { grep -A7 '^error' build/rust_build.log | head -20; return 1; }
    mkdir -p build/rust_tests && cp build/rust_target/release/unit_* build/rust_tests/ && rm -f build/rust_tests/*.d
    cp build/rust_target/release/rattlestim build/rust_plain || return 1
    (cd build/rust_src && $cargo build --release --offline --target-dir ../rust_target --features fast_draw --bin rattlestim \
        >../rust_build.log 2>&1) || return 1
    cp build/rust_target/release/rattlestim build/rust_fast || return 1
    build rust_rattle rust_rattle=src/main.rt,core,alloc,std,stim &&
        build rust_rattle_fast --feature stim/fast_draw rust_rattle_fast=src/main.rt,core,alloc,std,stim
}

row_unit() {
    ok=0
    count=0
    for test in build/rust_tests/unit_*; do
        # A tool of check_fast.sh that wants arguments, and no test.
        [ "$test" = build/rust_tests/unit_fast_main ] && continue
        $CAP "$test" >build/rust_unit.log 2>&1 || { echo "$test"; tail -4 build/rust_unit.log; ok=1; }
        count=$((count + 1))
    done
    echo "$count test programs"
    [ $count -gt 8 ] || return 1
    return $ok
}

same() {
    $STIM_PYTHON -I check/rust_rows.py --rattle "build/$1" --rust "build/$2" --cases "$CASES"
}

row "1: it is made and builds" row_build
row "2: our unit tests, Stim's among them, under ordinary Rust" row_unit
row "3: the same output as the Rattle build" same rust_rattle rust_plain
row "4: the same for the fast build" same rust_rattle_fast rust_fast

if [ $failed -eq 0 ]; then
    echo "all four rows pass"
else
    echo "some rows fail"
fi
exit $failed
