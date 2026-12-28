#!/bin/bash
source "$P/src/common.sh"
test ! -e log/dev.claim; date -u >log/dev.claim
ro "$F/inputs_dev" /inputs
run preflight fit
ro "$P/private/preflight/preflight.json" /seal/preflight.json
run sx-askubuntu fit & a=$!
run sx-superuser fit & b=$!
x=0; wait "$a" || x=1;wait "$b" || x=1
test "$x" = 0
for d in sx-askubuntu sx-superuser;do ro "$P/private/$d" "/seal/$d";done
run lock fit
cp private/lock/readout_lock.json private/preflight/preflight.json public/
for d in sx-askubuntu sx-superuser;do cp "private/$d/fits.json" "public/$d-fits.json";done
sha256sum public/readout_lock.json >log/lock.sha256
date -u >log/dev.done
