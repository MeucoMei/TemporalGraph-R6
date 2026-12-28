#!/bin/bash
source "$P/src/base.sh"
which=$1
stage=$2
sha256sum --quiet -c log/ext.source
check(){ sha256sum --quiet -c "log/$which.source"; }
if [[ $stage == fit ]]; then
  test ! -e "log/$which.source"
  sha256sum src/{base.sh,read_ext.sh,read_ext.py,protocol.md,ext.py} >"log/$which.source"
fi
check
if [[ $which == old ]];then
 sites=(sx-askubuntu sx-superuser)
 ro "$V/private/preflight/preflight.json" /seal/preflight.json
 ro "$V/private/lock/readout_lock.json" /seal/readout_lock.json
 for d in "${sites[@]}";do
  ro "$V/private/$d" "/seal/$d"
  ro "$F/output/$d/readouts" "/orig/$d/readouts"
  for j in 0 1 2;do
   for x in validation_export.json validation_logits_PRIVATE.npz validation_ranks.npz fit_receipt.json;do
    ro "$F/output/$d/seed$j/$x" "/orig/$d/seed$j/$x"
   done
  done
 done
else
 test "$which" = new
 sites=(bitcoin-alpha)
 test -e log/neural.done
 sha256sum --quiet -c log/ext.input
 sha256sum --quiet -c log/ext.weights
 ro "$P/private/input/input.json" /ext/input/input.json
 ro "$P/private/input/dev" /ext/input/dev
 for j in 0 1 2;do ro "$P/private/seed$j" "/ext/seed$j";done
fi
waitall(){ local x=0;for pid in "$@";do wait "$pid"||x=1;done;test "$x" = 0; }
if [[ $stage == fit ]];then
 if [[ $which == old ]];then ro "$F/inputs_dev" /inputs;fi
 jobs3=()
 for d in "${sites[@]}";do run "fit-$d" read_ext fit "$d" & jobs3+=($!);done
 waitall "${jobs3[@]}"
fi
for d in "${sites[@]}";do ro "$P/private/fit-$d" "/fits/$d";done
check
if [[ $stage == fit ]];then
 run "lock-$which" read_ext lock "$which"
 for d in "${sites[@]}";do cp "private/fit-$d/fits.json" "public/fits-$d.json";done
 cp "private/lock-$which/lock.json" "public/lock-$which.json"
 sha256sum "public/lock-$which.json" >"log/$which.lock"
 date -u >"log/$which.ready"
 exit 0
fi
test "$stage" = score; test -e "log/$which.ready"
sha256sum --quiet -c "log/$which.lock"
cmp "public/lock-$which.json" "private/lock-$which/lock.json"
ro "$P/public/lock-$which.json" /lock.json
if [[ $which == old ]];then ro "$F/inputs_score" /inputs;else ro "$P/private/input/sealed_test" /ext/input/sealed_test;fi
jobs3=()
for d in "${sites[@]}";do
 (
  if [[ $which == old ]];then
   ro "$V/private/score-$d" /parent
   for j in 0 1 2;do
    for x in test_export.json test_claim.json test_logits_PRIVATE.npz;do
      ro "$F/output/$d/seed$j/$x" "/orig/$d/seed$j/$x"
    done
   done
  fi
  run "test-$d" read_ext test "$d"
 ) & jobs3+=($!)
done
waitall "${jobs3[@]}"
for d in "${sites[@]}";do
 cp "private/test-$d/receipt.json" "public/test-$d.json"
 cp "private/test-$d/metrics.csv" "public/metrics-$d.csv"
done
date -u >"log/$which.scored"
