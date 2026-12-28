#!/bin/bash
source "$P/src/base.sh"
which=$1
test -e "log/$which.scored"
sha256sum -c --quiet "log/$which.source"
sha256sum -c --quiet "log/$which.lock"
ro "$P/public/lock-$which.json" /lock.json
ro "$R/execution_kit_v2/compare_locked.py" /compare.py
if [[ $which == old ]];then sites=(sx-askubuntu sx-superuser);else sites=(bitcoin-alpha);fi
for d in "${sites[@]}";do
 cmp "private/test-$d/receipt.json" "public/test-$d.json"
 ro "$P/private/test-$d" "/data/$d"
done
sha256sum src/paired_ext.{py,sh} >"log/$which.stats"
run "paired-$which" paired_ext "$which"
mkdir "public/$which"
cp "private/paired-$which/"{audit.json,screen.csv,screen.json,summary.csv,strata.csv,sensitivity.csv,blocks.csv} "public/$which/"
date -u >"log/$which.done"
