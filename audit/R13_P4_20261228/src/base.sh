#!/bin/bash
set -euo pipefail
umask 077
: "${P:?}" "${F:?}" "${V:?}" "${S:?}"
cd "$P"
img=sha256:7693a9e0f67b5d94d15d694bbbc2fe4a8492f0de4186c3eb5a59f1f85ec8189a
TGN=$HOME/temporalgraph-r6-20261206/wiki-control-r1/tgn
D1=$HOME/R9_D1_Technical_Repair_20261208/dependency_repair/run02
opts=(--read-only --network none --cpus=4 --memory=12g --pids-limit=96 --user "$(id -u):$(id -g)" --cap-drop ALL --security-opt=no-new-privileges --entrypoint python3 --tmpfs /tmp:rw,nosuid,size=256m -e NVIDIA_VISIBLE_DEVICES=void -e CUDA_VISIBLE_DEVICES= -e PYTHONDONTWRITEBYTECODE=1 -e OPENBLAS_NUM_THREADS=2 -e OMP_NUM_THREADS=4 -e MKL_NUM_THREADS=4 -e NUMEXPR_NUM_THREADS=2 -e PYTHONPATH=/p3:/work:/sx:/r6:/d1/site)
ro(){ test -e "$1"; opts+=(--mount "type=bind,source=$1,target=$2,readonly"); }
ro "$S" /sx
ro "$P/src" /p3
ro "$V/src" /work
ro "$F/r6_causal" /r6
ro "$F/code/calibration.py" /pinned/calibration.py
ro "$TGN" /tgn
ro "$D1/site" /d1/site
ro "$F/public_final/SHA256SUMS" /orig/SHA256SUMS
ro "$F/public_final/results/private_sha256_manifest.json" /orig/private_sha256_manifest.json
ro "$F/output/release.json" /orig/release.json
ro "$F/r6_causal/r6_wiki_control_contract.py" /orig/contract.py
ro "$F/r6_causal/r6_wiki_control_train.py" /orig/train.py
ro "$F/code/r10c_runner.py" /orig/adapter.py
ro "$F/code/calibration.py" /orig/calibration.py
ro "$F/reference/training_contract.json" /orig/contract.json
echo '31e169dd424f90a7e38c81a1a16da54694518760a7d7b59324cb4b280785f744  src/protocol.md'|sha256sum -c --quiet
run(){
 local tag=$1
 mkdir "private/$tag"
 date -u +"%FT%TZ" >"log/$tag.claim"
 local ret=0
 docker run --rm --name "rp4-$tag" "${opts[@]}" --mount "type=bind,source=$P/private/$tag,target=/out" "$img" -B -u "/p3/$2.py" "${@:3}" >"log/$tag.log" 2>&1 || ret=$?
 date -u +"%FT%TZ exit=$ret" >"log/$tag.exit"
 return $ret
}
