#!/bin/bash
set -euo pipefail
umask 077
cd "$P"
img=sha256:7693a9e0f67b5d94d15d694bbbc2fe4a8492f0de4186c3eb5a59f1f85ec8189a
opts=(--read-only --network none --cpus=2 --memory=8g --pids-limit=50 --user "$(id -u):$(id -g)" --cap-drop ALL --security-opt=no-new-privileges --entrypoint python3 -e NVIDIA_VISIBLE_DEVICES=void -e CUDA_VISIBLE_DEVICES= -e PYTHONDONTWRITEBYTECODE=1 -e OPENBLAS_NUM_THREADS=2 -e OMP_NUM_THREADS=2 -e MKL_NUM_THREADS=2 -e NUMEXPR_NUM_THREADS=2)
ro(){ test -e "$1"; opts+=(--mount "type=bind,source=$1,target=$2,readonly"); }
ro "$S" /sx
ro "$P/src" /work
ro "$F/public_final/SHA256SUMS" /orig/SHA256SUMS
ro "$F/public_final/results/private_sha256_manifest.json" /orig/private_sha256_manifest.json
ro "$F/output/release.json" /orig/release.json
ro "$F/r6_causal/r6_wiki_control_contract.py" /orig/contract.py
ro "$F/r6_causal/r6_wiki_control_train.py" /orig/train.py
ro "$F/code/r10c_runner.py" /orig/adapter.py
ro "$F/code/calibration.py" /orig/calibration.py
ro "$F/reference/training_contract.json" /orig/contract.json
for d in sx-askubuntu sx-superuser; do
 ro "$F/output/$d/readouts" "/orig/$d/readouts"
 for j in 0 1 2;do
   for x in validation_export.json validation_logits_PRIVATE.npz validation_ranks.npz fit_receipt.json;do
     ro "$F/output/$d/seed$j/$x" "/orig/$d/seed$j/$x"
   done
 done
done
run(){
 local n=$1
 mkdir "$P/private/$n"
 docker run --rm --name "r13p2-$n" "${opts[@]}" --mount "type=bind,source=$P/private/$n,target=/out" "$img" -B -u "/work/$2.py" "$n" >"log/$n.log" 2>&1
}
