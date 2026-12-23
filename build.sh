#!/bin/sh
# Part of RattleStim. Apache License 2.0; see LICENSE and NOTICE.
# Apache License 2.0; see LICENSE.
# Builds the two programs into dist/: the default one and the one with the fast drawing (--feature stim/fast_draw).
# RATTLE must be set; see BUILD.md. Writes only to ./dist.
set -eu
cd "$(dirname "$0")"

: "${RATTLE:?set RATTLE to the folder 'rattle' of a built Rattle checkout (see BUILD.md)}"
[ -x "$RATTLE/build/rattle" ] || { echo "no compiler at $RATTLE/build/rattle: build Rattle first (see BUILD.md)" >&2; exit 1; }
# Compiles only: -O3 needs about 9 GiB of address space.
BUILD_CAP="prlimit --as=12000000000 timeout 600"
LIB=$RATTLE/library
mkdir -p dist

build() {
    out=$1
    shift
    $BUILD_CAP "$RATTLE/build/rattle" build --unproved -O3 --crate-name rattlestim --output "dist/$out" \
        --library-crates core,os,access,heap,global,alloc,std \
        core="$LIB/core/src/lib.rt" \
        os="$LIB/os/src/lib.rt,core" \
        access="$LIB/access/src/lib.rt,core,os" \
        heap="$LIB/heap/src/lib.rt,core,access,os" \
        global="$LIB/global/src/lib.rt,core" \
        alloc="$LIB/alloc/src/lib.rt,core,global" \
        std="$LIB/std/src/lib.rt,core,access,alloc,global,heap,os" \
        stim=src/stim/lib.rt,core,alloc,std \
        rattlestim=src/main.rt,core,alloc,std,stim "$@"
}

build rattlestim
build rattlestim-fast --feature stim/fast_draw

cp LICENSE NOTICE dist/
rm -rf dist/third_party
cp -r third_party/rattle dist/third_party_rattle.tmp
mkdir dist/third_party
mv dist/third_party_rattle.tmp dist/third_party/rattle
cat >dist/README.txt <<'TXT'
RattleStim, ready-made programs for Linux, x86-64 with AVX2. They are statically linked.

  rattlestim       the default build
  rattlestim-fast  the fast drawing of noise (docs/DESIGN.md, D2): Stim's statistics, not its bytes

THESE ARE NOT PROVED BUILDS. They were compiled with Rattle's --unproved, which skips all proofs; Rattle makes
no guarantees for such builds. The proofs in proofs/speedups are about three functions of the source only.

Licenses: LICENSE, NOTICE and third_party/. Check the files with: sha256sum -c SHA256SUMS
TXT
(cd dist && sha256sum rattlestim rattlestim-fast >SHA256SUMS)
echo "built dist/rattlestim and dist/rattlestim-fast"
