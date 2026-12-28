#!/bin/bash
source "$P/src/base.sh"
test -s log/complete
test "$(cat log/start.return)" = 0
test ! -e private/confirm
sha256sum --quiet -c log/source
sha256sum --quiet -c log/preconfirm.source
sha256sum --quiet -c log/new.lock
ro "$P/public" /pub
ro "$P/private/input" /ext/input
ro "$P/private/test-email-dnc" /saved/email-dnc
ro "$P/private/fit-email-dnc" /fits/email-dnc
run confirm confirm
mkdir public/confirmation
cp private/confirm/*.csv private/confirm/confirmation.json public/confirmation/
date -u >log/confirmed
