#!/bin/bash
set -euo pipefail
umask 077
cd "$P"
test ! -e log/registration
date -u >log/registration
echo 'GitHub 7c1321060cf587c612f77e3959c6f33370b66445 2026-12-28T15:16:38Z b1ea0d46386ad7d1d453eb90723c6962fe7b9775' >> log/registration
echo '31e169dd424f90a7e38c81a1a16da54694518760a7d7b59324cb4b280785f744  src/protocol.md' |sha256sum -c - >>log/registration
sha256sum src/* > log/source
ret=0
bash src/neural.sh >log/neural.host 2>&1 || ret=$?
echo "$ret" >log/neural.return
test "$ret" = 0
sha256sum --quiet -c log/source
bash src/follow_ext.sh new
date -u >log/complete
