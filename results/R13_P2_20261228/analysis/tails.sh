#!/bin/bash
source "$P/src/common.sh"
test -f log/stats.done
(cd src;sha256sum -c ../log/tails.sha256)
test ! -e log/tails.claim;date -u >log/tails.claim
ro "$P/private/summary" /summary
ro "$P/public" /agg
run tails tails
cp private/tails/tails.csv public/tails.csv
date -u >log/tails.done
