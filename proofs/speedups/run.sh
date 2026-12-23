#!/bin/bash
# Part of RattleStim. Apache License 2.0; see LICENSE and NOTICE.
# run.sh STEP [OPTION]...: one step of Rattle's checker over this crate. STEP is `trial`, `contracts`, `theorem` or
# `typing`. It reads Rattle's library and logic as its own Bazel build left them checked, and writes only below $OUT.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
: "${RATTLE:?set RATTLE to the folder 'rattle' of a built Rattle checkout (see BUILD.md)}"
[ -d "$RATTLE/bazel-bin" ] || { echo "no $RATTLE/bazel-bin: the proof check needs Rattle's Bazel build" >&2; exit 1; }
OUT=${OUT:-$here/build}
NAME=speedups
THREADS=${THREADS:-12}
bin=$RATTLE/bazel-bin
export GLIBC_TUNABLES=glibc.malloc.top_pad=67108864:glibc.malloc.hugetlb=1:glibc.malloc.tcache_count=1000
mkdir -p "$OUT"
step=$1
shift

logic=(--logic-hashes "$bin/bazel/logic.hashes" --checked-logic "$bin/bazel/checked_logic")
while read -r name folder; do
    logic+=(--logic "$name=$RATTLE/$folder/src")
done <<END
std antt/lib
native antt/lib/native
collections antt/port/collections
seplogic antt/port/seplogic
RattleIntegers logic/semantics/integers
RattleTrees logic/semantics/trees
RattleIeee logic/semantics/ieee
RattleLanguage logic/semantics/language
RattleTypeCheck logic/guarantees/typecheck
RattleMemory logic/semantics/memory
RattleDenotation logic/semantics/denotation
RattleMachine logic/semantics/machine
RattleGuarantees logic/guarantees
RattleLinuxInputs logic/linux/inputs
RattleAssembly logic/assembly
RattleRoutines logic/routines
RattleCallTable build/call-table
RattleLinux logic/linux/calls
RattleAssertions logic/assertions
RattleTriples logic/triples
RattleOwnership logic/ownership
RattleSpecs logic/specs
RattleLinuxSignatures logic/linux/signatures
RattleDescriptions logic/descriptions
RattleGenerated logic/generated
RattleSep logic/sep
RattleTypes logic/types
RattleContracts logic/contracts
RattleStatements logic/statements
RattleCoroutines logic/coroutines
RattleTyping logic/typing
RattleFutures logic/futures
RattleGlue logic/glue
reals antt/lib/reals
RattleFloats logic/floats
RattleForeign logic/foreign
RattleSwapping logic/swapping
text antt/lib/native-text
RattleChecker logic/checker
RattleLinuxDescriptors logic/linux/descriptors
RattleReordering logic/reordering
END

crates=(core os access heap global alloc std)
below=() records=() typed=()
for crate in "${crates[@]}"; do
    below+=(--contracts "$bin/library/$crate/$crate.contracts")
    records+=(--records "$bin/library/$crate/$crate.contracts.records")
done
common=(--crate-name $NAME --threads "$THREADS" "${logic[@]}")
source=(--untracked)
for crate in core alloc std; do
    source+=(--interface "$bin/library/$crate/$crate.rti" --codegen-interface "$bin/library/$crate/$crate.rtc")
done
antt() { # antt OPTION FOLDER
    (cd "$here/$2" && find . -name '*.antt' | sort) | while read -r file; do
        echo "$1"; echo "${file#./}=$here/$2/${file#./}"
    done
}
mapfile -t specs < <(antt --spec specs)
mapfile -t specs_antt < <(antt --antt specs)
mapfile -t proofs < <(antt --antt proofs)

case $step in
trial)
    exec "$RATTLE/build/rattle" theorem --trial "$@" --output "$OUT/trial" "${common[@]}" "${source[@]}" "${below[@]}" \
        "${records[@]}" "${specs[@]}" "${proofs[@]}" "$here/src/lib.rt" ;;
contracts)
    exec "$RATTLE/build/rattle" contracts "$@" --library-crates "$(IFS=,; echo "${crates[*]}")" \
        --output "$OUT/$NAME.contracts" "${common[@]}" "${source[@]}" "${below[@]}" "${specs_antt[@]}" "$here/src/lib.rt" ;;
theorem)
    exec "$RATTLE/build/rattle" theorem "$@" --output "$OUT/$NAME.theorem" "${common[@]}" "${source[@]}" "${below[@]}" \
        --contracts "$OUT/$NAME.contracts" "${proofs[@]}" "$here/src/lib.rt" ;;
typing)
    exec "$RATTLE/build/rattle" typing "$@" --output "$OUT/$NAME.typing" "${common[@]}" "${below[@]}" \
        --contracts "$OUT/$NAME.contracts" "$OUT/$NAME.theorem" ;;
esac
