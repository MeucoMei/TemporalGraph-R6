#!/bin/bash
# R13-C standalone CPU run. Supply absolute roots in R (R13), F (run05),
# S (R10 SX frozen code) and C (new working directory). Only /out is writable.
set -euo pipefail
umask 077
: "${R:?}" "${F:?}" "${S:?}" "${C:?}"
cd "$C"
test ! -e log/started.utc
test -z "$(ls -A public)"
echo '26c4c05ee875f0b8eac1c65456a1dec7d7f3f2470be2dfd59bb91375a30dd2e2  work/paired.py' | sha256sum -c -
date -u +%FT%TZ >log/started.utc
img=sha256:7693a9e0f67b5d94d15d694bbbc2fe4a8492f0de4186c3eb5a59f1f85ec8189a
opts=(--read-only --network none --cpus=2 --memory=6g --pids-limit=64 --cap-drop=ALL --security-opt=no-new-privileges
  --user "$(id -u):$(id -g)" --name r13c-paired-20261228 --entrypoint python3
  -e NVIDIA_VISIBLE_DEVICES=void -e CUDA_VISIBLE_DEVICES= -e OMP_NUM_THREADS=1
  -e OPENBLAS_NUM_THREADS=1 -e MKL_NUM_THREADS=1 -e NUMEXPR_NUM_THREADS=1)
ro() {
  test -e "$1"
  opts+=(--mount "type=bind,source=$1,target=$2,readonly")
}
ro "$C/work" /work
ro "$R/locked" /locks
ro "$R/execution_kit_v2" /r13
ro "$R/Base3" /Base3
ro "$R/DyGLib" /DyGLib
ro "$R/runs/parallel01/dev_checks.json" /devchecks.json
ro "$R/runs/parallel01/verified/dev" /family/dev
ro "$R/test_out" /family/test
ro "$R/comparisons/descriptive" /description
ro "$F/output" /r10
ro "$F/public_final" /published
ro "$F/code" /runner
ro "$F/r6_causal" /r6scripts
ro "$F/inputs_score" /inputs
ro "$F/reference" /reference
ro "$S" /frozen
opts+=(--mount "type=bind,source=$C/public,target=/out")
docker run "${opts[@]}" "$img" -B -u /work/paired.py
