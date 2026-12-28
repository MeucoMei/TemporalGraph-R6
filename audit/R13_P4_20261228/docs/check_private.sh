#!/bin/bash
source "$P/src/base.sh"
sha256sum --quiet -c SEALED_SHA256SUMS
ro "$P/verify/check_private.py" /verify.py
ro "$P/public" /pub
ro "$P/private/test-email-dnc/paired_PRIVATE.npz" /saved/paired_PRIVATE.npz
ro "$P/private/input" /ext/input
docker run --rm "${opts[@]}" "$img" -B -u /verify.py
sha256sum --quiet -c SEALED_SHA256SUMS
