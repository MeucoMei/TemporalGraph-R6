#!/usr/bin/env bash
# Run once on the original R6 lab host. No network, no GPU, no test rank mounts.
set -Eeuo pipefail
umask 077
KIT=$(realpath -- "${R9D1_KIT:?R9D1_KIT required}")
PIN='sha256:7693a9e0f67b5d94d15d694bbbc2fe4a8492f0de4186c3eb5a59f1f85ec8189a'
for key in R6_ROOT R6_SCRIPTS TGN R9_RESULTS WIKI_RUNS WIKI_LOCK LASTFM_RUNS LASTFM_LOCK R9D1_OUT R9D1_DEPS; do
  [[ -n "${!key:-}" ]] || { echo "Missing required path: $key" >&2; exit 2; }
done
# Only existing local image allowed; never pull or build an image.
image="${R6_IMAGE:-$PIN}"
id=$(docker image inspect --format '{{.Id}}' "$image")
digests=$(docker image inspect --format '{{range .RepoDigests}}{{println .}}{{end}}' "$image")
if [[ "$id" != "$PIN" ]] && ! grep -Fqx "${R6_IMAGE_REPOSITORY:-__unused__}@$PIN" <<< "$digests" && ! printf '%s\n' "$digests" | grep -Fq "@$PIN"; then
  echo 'Original image identity mismatch; stop.' >&2; exit 2
fi
(cd "$KIT" && sha256sum -c SHA256SUMS.txt)
for key in R6_ROOT R6_SCRIPTS TGN R9_RESULTS WIKI_RUNS WIKI_LOCK LASTFM_RUNS LASTFM_LOCK R9D1_DEPS; do
  [[ -e "${!key}" ]] || { echo "Missing input: $key" >&2; exit 2; }
  printf -v "$key" '%s' "$(realpath -- "${!key}")"
done
[[ ! -e "$R9D1_OUT" ]] || { echo 'D1 output must be a new directory; no retries in a used path.' >&2; exit 2; }
# Inputs explicitly enumerated; no test_candidates.npz, test_ranks.npz, or old test receipts.
engine=(r6_wiki_control_train.py r6_wiki_control_samplers.py r6_wiki_control_contract.py verify_r6_candidates.py r6_tgn_reference_SHA256.txt)
gate=(summary.json Wikipedia/execution.json Reddit/execution.json LastFM/execution.json LastFM/input_audit.json)
for f in "${engine[@]}"; do [[ -f "$R6_SCRIPTS/$f" ]]; done
for f in "${gate[@]}"; do [[ -f "$R9_RESULTS/$f" ]]; done
for ds in Wikipedia LastFM; do
  low=${ds,,}
  for f in all_positive_events.npz validation_candidates.npz; do [[ -f "$R6_ROOT/protocol/r6_candidates/$ds/$f" ]]; done
  for f in "ml_${low}.npy" "ml_${low}_node.npy"; do [[ -f "$R6_ROOT/data/$low/$f" ]]; done
  if [[ "$ds" == Wikipedia ]]; then runs=$WIKI_RUNS; [[ -f "$runs/frozen_gate_diagnosis.json" ]]; else runs=$LASTFM_RUNS; fi
  for seed in 0 1 2; do for f in best.pt fit_receipt.json validation_ranks.npz; do [[ -f "$runs/fixed_50pct/seed$seed/$f" ]]; done; done
done
mkdir -p -- "$R9D1_OUT"
R9D1_OUT=$(realpath -- "$R9D1_OUT")
mkdir "$R9D1_OUT/logs"
trap 'rc=$?; printf "exit_code=%s\nended_utc=%s\n" "$rc" "$(date -u +%FT%TZ)" > "$R9D1_OUT/run_status.txt"; exit "$rc"' EXIT
printf 'image_id=%s\nimage_pin=%s\nstarted_utc=%s\n' "$id" "$PIN" "$(date -u +%FT%TZ)" > "$R9D1_OUT/image_binding.txt"
printf '%s\n' "$digests" > "$R9D1_OUT/image_repo_digests.txt"
common=(--rm --pull=never --network none --read-only --tmpfs /tmp:rw,nosuid,size=2g --cap-drop ALL --security-opt no-new-privileges --cpus 2 --memory 8g --user "$(id -u):$(id -g)" --workdir /tmp
  -e HOME=/tmp -e PYTHONDONTWRITEBYTECODE=1 -e PYTHONNOUSERSITE=1 -e PYTHONPATH=/r9d1_deps -e CUDA_VISIBLE_DEVICES=-1 -e NVIDIA_VISIBLE_DEVICES=void -e "R9D1_IMAGE_PIN=$PIN"
  --mount "type=bind,src=$KIT,dst=/kit,readonly"
  --mount "type=bind,src=$R9D1_DEPS,dst=/r9d1_deps,readonly"
  --mount "type=bind,src=$R9D1_OUT,dst=/out"
  --entrypoint python)
gatemount=()
for f in "${gate[@]}"; do gatemount+=(--mount "type=bind,src=$R9_RESULTS/$f,dst=/r9_results/$f,readonly"); done
enginemount=(--mount "type=bind,src=$TGN,dst=/backbone,readonly")
for f in "${engine[@]}"; do enginemount+=(--mount "type=bind,src=$R6_SCRIPTS/$f,dst=/r6_scripts/$f,readonly"); done
# No real forward pass in preflight. If dependencies/runtime differ, fail closed.
docker run "${common[@]}" "$id" -u /kit/r9d1.py preflight 2>&1 | tee "$R9D1_OUT/logs/preflight.log"
# Wikipedia seed0 is the unique initial replay; any failure stops the entire queue.
for ds in Wikipedia LastFM; do
  low=${ds,,}
  data=()
  for f in all_positive_events.npz validation_candidates.npz; do data+=(--mount "type=bind,src=$R6_ROOT/protocol/r6_candidates/$ds/$f,dst=/r6_root/protocol/r6_candidates/$ds/$f,readonly"); done
  for f in "ml_${low}.npy" "ml_${low}_node.npy"; do data+=(--mount "type=bind,src=$R6_ROOT/data/$low/$f,dst=/r6_root/data/$low/$f,readonly"); done
  extra=()
  if [[ "$ds" == Wikipedia ]]; then
    runs=$WIKI_RUNS; lock=$WIKI_LOCK
    extra+=(--mount "type=bind,src=$runs/frozen_gate_diagnosis.json,dst=/old_runs/frozen_gate_diagnosis.json,readonly")
  else runs=$LASTFM_RUNS; lock=$LASTFM_LOCK; fi
  for seed in 0 1 2; do
    old=(--mount "type=bind,src=$lock,dst=/old_lock.json,readonly")
    for f in best.pt fit_receipt.json validation_ranks.npz; do
      old+=(--mount "type=bind,src=$runs/fixed_50pct/seed$seed/$f,dst=/old_runs/fixed_50pct/seed$seed/$f,readonly")
    done
    docker run "${common[@]}" "${gatemount[@]}" "${enginemount[@]}" "${data[@]}" "${extra[@]}" "${old[@]}" "$id" -u /kit/r9d1.py extract --dataset "$ds" --seed "$seed" --r9-results /r9_results --root /r6_root --r6-scripts /r6_scripts --backbone /backbone --old-runs /old_runs --old-lock /old_lock.json --out /out 2>&1 | tee "$R9D1_OUT/logs/${ds}_seed${seed}.log"
  done
done
docker run "${common[@]}" "${gatemount[@]}" "$id" -u /kit/r9d1.py analyze --r9-results /r9_results --out /out 2>&1 | tee "$R9D1_OUT/logs/joint_analysis.log"
