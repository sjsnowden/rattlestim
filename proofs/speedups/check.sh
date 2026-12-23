#!/bin/bash
# Part of RattleStim. Apache License 2.0; see LICENSE and NOTICE.
# The proofs about three speedups (REPORT.md says what they are). Exits 0 only if the copies in src/ are the real code (tie.py), and
# Rattle's checker accepts the contracts, the proofs and the typing of this crate. Writes only below $OUT.
#
# Run it from anywhere, capped: prlimit --as=12000000000 timeout 600 proofs/speedups/check.sh
set -eu
here=$(cd "$(dirname "$0")" && pwd)
export OUT=${OUT:-$here/build}
rm -f "$OUT"/speedups.contracts "$OUT"/speedups.theorem "$OUT"/speedups.typing
python3 "$here/tie.py"
if grep -rnEw 'assume|axiom|postulate|trusted|unverified|unsafe' "$here/src" "$here/specs" "$here/proofs"; then
    echo "check.sh: something is taken on trust above" >&2
    exit 1
fi
for step in contracts theorem typing; do
    "$here/run.sh" $step
    echo "check.sh: $step passed"
done
echo "check.sh: all passed"
