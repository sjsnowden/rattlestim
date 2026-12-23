#!/bin/sh
# Part of RattleStim. Apache License 2.0; see LICENSE and NOTICE.
# Builds through check.sh, so that the program compared is never a stale one, then compares its bytes.
cd "$(dirname "$0")" || exit 1
mkdir -p build
sh check.sh >build/check.log 2>&1 || { tail -20 build/check.log; exit 1; }
exec prlimit --as=8000000000 timeout 600 python3 -I check/bytes.py --program build/rattlestim "$@"
