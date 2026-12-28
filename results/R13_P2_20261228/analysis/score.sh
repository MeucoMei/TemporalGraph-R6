#!/bin/bash
source "$P/src/common.sh"
test -e log/dev.done
sha256sum -c log/lock.sha256
(cd src; sha256sum -c ../log/dev.sha256;sha256sum -c ../log/post.sha256)
cmp public/readout_lock.json private/lock/readout_lock.json
test ! -e log/score.claim;date -u >log/score.claim
ro "$P/private/preflight/preflight.json" /seal/preflight.json
ro "$P/public/readout_lock.json" /seal/readout_lock.json
ro "$F/inputs_score" /inputs
ro "$R/locked" /locked
ro "$R/test_out" /tests
for d in sx-askubuntu sx-superuser;do
 ro "$P/private/$d" "/seal/$d"
 for x in test_evaluation.json test_metrics_PRIVATE.npz;do ro "$F/output/$d/$x" "/orig/$d/$x";done
 for j in 0 1 2;do
   for x in test_export.json test_claim.json test_logits_PRIVATE.npz;do ro "$F/output/$d/seed$j/$x" "/orig/$d/seed$j/$x";done
 done
done
run score-sx-askubuntu score & a=$!
run score-sx-superuser score & b=$!
x=0;wait "$a" || x=1;wait "$b" || x=1
test "$x" = 0
for d in sx-askubuntu sx-superuser;do
 for f in receipt.json metrics.csv batch.csv match.csv;do cp "private/score-$d/$f" "public/$d-$f";done
done
date -u >log/score.done
