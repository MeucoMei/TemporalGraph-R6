#!/bin/bash
set -euo pipefail
P=$C
source "$P/src/base.sh"
cd "$D"
test "$(cat a1.exit)" = 0
sha256sum --quiet -c a1.source
for d in sx-askubuntu sx-superuser bitcoin-alpha email-dnc;do ro "$D/a1-$d" /archive/$d;done
ro "$D/src" /study
sha256sum src/{stats.py,stats.sh} > "$tag.source"
mkdir "$tag"
date -u
docker run --rm "${opts[@]}" --mount "type=bind,source=$D/$tag,target=/out" "$img" -B -u /study/stats.py
date -u
