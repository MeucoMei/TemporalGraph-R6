#!/bin/bash
source "$P/src/base.sh"
echo '3766985a676e226027c2faaf580fe07ae2155cdde4c0284b00ccad56256ea903  pandas_site_SHA256SUMS.txt'| (cd "$D1";sha256sum --quiet -c -)
(cd "$D1/site";sha256sum --quiet -c ../pandas_site_SHA256SUMS.txt)
sha256sum src/{base.sh,protocol.md,ext.py,neural.sh} >log/ext.source
ro "$P/private/soc-sign-bitcoinalpha.csv.gz" /raw.csv.gz
num=${#opts[@]}
run input ext admit
cp private/input/input.json public/
sha256sum private/input/input.json >log/ext.input
unset 'opts[num-1]' 'opts[num-2]'
ro "$P/private/input/input.json" /ext/input/input.json
ro "$P/private/input/dev" /ext/input/dev
run pilot ext pilot 0
cp private/pilot/receipt.json public/pilot.json
ro "$P/private/pilot/receipt.json" /ext/pilot/receipt.json
sha256sum -c --quiet log/ext.source
sha256sum -c --quiet log/ext.input
run seed0 ext fit 0 & a=$!
run seed1 ext fit 1 & b=$!
run seed2 ext fit 2 & c=$!
x=0
for j in $a $b $c;do wait "$j"||x=1;done
test "$x" = 0
for j in 0 1 2;do
 cp "private/seed$j/receipt.json" "public/external-seed$j.json"
 cp "private/seed$j/fit_receipt.json" "public/external-training$j.json"
done
sha256sum private/seed*/receipt.json >log/ext.weights
date -u >log/neural.done
