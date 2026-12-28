#!/bin/bash
source "$P/src/common.sh"
test -e log/score.done
sha256sum -c log/lock.sha256
(cd src; sha256sum -c ../log/dev.sha256;sha256sum -c ../log/post.sha256)
test ! -e log/stats.claim;date -u >log/stats.claim
ro "$R/execution_kit_v2/compare_locked.py" /compare.py
for d in sx-askubuntu sx-superuser;do
 ro "$P/private/score-$d" "/data/$d"
done
run summary stats
for f in completion.json legacy.csv legacy.json screen.json screen.csv sensitivity.csv strata.csv leave_block.csv;do
 cp "private/summary/$f" "public/$f"
done
date -u >log/stats.done
