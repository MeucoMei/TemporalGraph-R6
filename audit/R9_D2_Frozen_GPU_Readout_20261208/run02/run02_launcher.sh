#!/usr/bin/env bash
# One authorized D2 attempt, on original lab host; no pulling/building or installations.
set -Eeuo pipefail
umask 077
KIT=/home/book/R9_D2_Frozen_GPU_Readout_20261208/R9_D2_Frozen_GPU_Readout
R9D2_EXT=$(cd -- "$(dirname -- "$0")" && pwd -P)
R6_ROOT=/home/book/R9_D1_Technical_Repair_20261208/R6_INPUT_VIEW
R6_SCRIPTS=/home/book/temporalgraph-r6-20261206/wiki-control-r1/scripts
TGN=/home/book/temporalgraph-r6-20261206/wiki-control-r1/tgn
R9_RESULTS=/home/book/R9_D1_Technical_Repair_20261208/results
WIKI_RUNS=/home/book/temporalgraph-r6-20261206/wiki-control-r1/runs
WIKI_LOCK=$WIKI_RUNS/wikipedia_validation_lock.json
LASTFM_RUNS=/home/book/temporalgraph-r6-20261206/p0p1-research/lastfm_runs
LASTFM_LOCK=$LASTFM_RUNS/lastfm_validation_lock.json
R9D1_DEPS=/home/book/R9_D1_Technical_Repair_20261208/dependency_repair/run02/site
R9D1_DEPS_MANIFEST=/home/book/R9_D1_Technical_Repair_20261208/dependency_repair/run02/pandas_site_SHA256SUMS.txt
R9D2_RUN01=/home/book/R9_D2_Frozen_GPU_Readout_20261208/outputs/run01
R9D2_OUT=/home/book/R9_D2_Frozen_GPU_Readout_20261208/outputs/run02
R9D2_GPU=0
export R9D2_EXT R6_ROOT R6_SCRIPTS TGN R9_RESULTS WIKI_RUNS WIKI_LOCK LASTFM_RUNS LASTFM_LOCK R9D1_DEPS R9D1_DEPS_MANIFEST R9D2_RUN01 R9D2_OUT R9D2_GPU
exec > >(tee -a "$R9D2_EXT/attempt.log") 2>&1
PIN='sha256:7693a9e0f67b5d94d15d694bbbc2fe4a8492f0de4186c3eb5a59f1f85ec8189a'
for key in R6_ROOT R6_SCRIPTS TGN R9_RESULTS WIKI_RUNS WIKI_LOCK LASTFM_RUNS LASTFM_LOCK R9D1_DEPS R9D1_DEPS_MANIFEST R9D2_RUN01 R9D2_EXT R9D2_OUT R9D2_GPU; do
  [[ -n "${!key:-}" ]] || { echo "Missing required variable: $key" >&2; exit 2; }
done
[[ "$R9D2_GPU" =~ ^[0-9]+$ ]] || { echo 'Choose one idle lab GPU index' >&2; exit 2; }
image=${R6_IMAGE:-$PIN}
id=$(docker image inspect --format '{{.Id}}' "$image")
[[ "$id" == "$PIN" ]] || { echo 'Original image ID mismatch' >&2; exit 2; }
(cd "$KIT" && sha256sum -c SHA256SUMS.txt)
for key in R6_ROOT R6_SCRIPTS TGN R9_RESULTS WIKI_RUNS WIKI_LOCK LASTFM_RUNS LASTFM_LOCK R9D1_DEPS R9D1_DEPS_MANIFEST R9D2_RUN01 R9D2_EXT; do
  [[ -e "${!key}" ]] || { echo "Missing input $key" >&2; exit 2; }
  printf -v "$key" '%s' "$(realpath -- "${!key}")"
done
[[ ! -e "$R9D2_OUT" ]] || { echo 'New output required; no overwrite or retry' >&2; exit 2; }
check_idle(){
  local start now snapshot procs uuid name mem util transient=0 zero_streak=0 sample=0
  start=$(date -u +%s)
  while :; do
    sample=$((sample+1))
    snapshot=$(nvidia-smi -i "$R9D2_GPU" --query-gpu=uuid,name,memory.used,utilization.gpu --format=csv,noheader,nounits) || { echo 'GPU telemetry command failed'; exit 2; }
    procs=$(nvidia-smi -i "$R9D2_GPU" --query-compute-apps=pid,used_memory --format=csv,noheader,nounits) || { echo 'GPU process query failed'; exit 2; }
    printf 'utc=%s sample=%s gpu=%s\nsnapshot=%s\ncompute_processes=%s\n' "$(date -u +%FT%TZ)" "$sample" "$R9D2_GPU" "$snapshot" "$procs" >> "$R9D2_EXT/gpu_idle_checks.log"
    IFS=, read -r uuid name mem util <<< "$snapshot"
    mem=$(tr -d '[:space:]' <<< "$mem")
    util=$(tr -d '[:space:]' <<< "$util")
    [[ "$name" == *'RTX 3090'* && "$mem" =~ ^[0-9]+$ && "$util" =~ ^[0-9]+$ ]] || { echo 'GPU identity/telemetry invalid'; exit 2; }
    if [[ -n "$(tr -d '[:space:]' <<< "$procs")" && "$procs" != 'No running processes found' ]]; then echo 'GPU process query nonempty or invalid; immediate stop'; exit 2; fi
    if (( mem > 256 )); then echo 'GPU memory exceeds 256 MiB; immediate stop'; exit 2; fi
    if (( util == 0 )); then
      if (( transient == 0 )); then echo 'GPU idle gate passed'; return 0; fi
      zero_streak=$((zero_streak+1))
      echo "zero_utilization_confirmation=$zero_streak/3"
      if (( zero_streak >= 3 )); then echo 'GPU transient-clear gate passed'; return 0; fi
    else
      transient=1
      zero_streak=0
      now=$(date -u +%s)
      if (( now-start >= 30 )); then echo 'GPU utilization stayed nonzero for 30s; stop'; exit 2; fi
      echo "Transient utilization=$util%; reviewing within 30s"
    fi
    now=$(date -u +%s)
    if (( now-start >= 30 && zero_streak < 3 )); then echo 'GPU idle not confirmed within 30s; stop'; exit 2; fi
    sleep 1
  done
}
check_idle
mkdir -p "$R9D2_OUT"; R9D2_OUT=$(realpath -- "$R9D2_OUT"); mkdir "$R9D2_OUT/logs"
trap 'rc=$?; printf "exit_code=%s\nended_utc=%s\n" "$rc" "$(date -u +%FT%TZ)" > "$R9D2_OUT/run_status.txt"; exit "$rc"' EXIT
printf 'image_id=%s\nimage_pin=%s\nstarted_utc=%s\ngpu_index=%s\n' "$id" "$PIN" "$(date -u +%FT%TZ)" "$R9D2_GPU" > "$R9D2_OUT/image_binding.txt"
# Exact run02 dependency tree. The manifest is a private local server artifact; do not create a replacement.
[[ $(sha256sum "$R9D1_DEPS_MANIFEST" | cut -d ' ' -f1) == 3766985a676e226027c2faaf580fe07ae2155cdde4c0284b00ccad56256ea903 ]] || { echo 'Run02 dependency manifest mismatch'; exit 2; }
(cd "$R9D1_DEPS" && sha256sum -c "$R9D1_DEPS_MANIFEST") > "$R9D2_OUT/logs/dependency_hashes.log"
# Detect extra files (unregistered dependencies) in the mounted tree.
[[ $(find "$R9D1_DEPS" -type f | wc -l) -eq 1512 ]] || { echo 'Dependency file count changed'; exit 2; }
[[ -z $(find "$R9D1_DEPS" -type l -print -quit) ]] || { echo 'Unexpected dependency symlink'; exit 2; }
common=(--rm --pull=never --network none --read-only --tmpfs /tmp:rw,nosuid,size=2g --cap-drop ALL --security-opt no-new-privileges --cpus 2 --memory 8g --user "$(id -u):$(id -g)" --workdir /tmp
  -e HOME=/tmp -e PYTHONDONTWRITEBYTECODE=1 -e PYTHONNOUSERSITE=1 -e "R9D2_IMAGE_PIN=$PIN"
  --mount "type=bind,src=$KIT,dst=/kit,readonly" --mount "type=bind,src=$R9D2_EXT,dst=/run02,readonly" --mount "type=bind,src=$R9D2_OUT,dst=/out" --entrypoint python)
cpu=("${common[@]}" -e CUDA_VISIBLE_DEVICES=-1 -e NVIDIA_VISIBLE_DEVICES=void -e PYTHONPATH=/r9d1_deps --mount "type=bind,src=$R9D1_DEPS,dst=/r9d1_deps,readonly")
gpu=("${common[@]}" --gpus "device=$R9D2_GPU")
# Resolve per-file symlinks in R6_INPUT_VIEW; never mount a complete runs/data directory.
mount_file(){ local f; f=$(realpath -e -- "$1"); [[ -f "$f" ]]; printf 'type=bind,src=%s,dst=%s,readonly' "$f" "$2"; }
gatemount=(); for f in summary.json Wikipedia/execution.json Reddit/execution.json LastFM/execution.json LastFM/input_audit.json; do gatemount+=(--mount "$(mount_file "$R9_RESULTS/$f" "/r9_results/$f")"); done
enginemount=(--mount "type=bind,src=$TGN,dst=/backbone,readonly")
for f in r6_wiki_control_train.py r6_wiki_control_samplers.py r6_wiki_control_contract.py verify_r6_candidates.py r6_tgn_reference_SHA256.txt; do enginemount+=(--mount "$(mount_file "$R6_SCRIPTS/$f" "/r6_scripts/$f")"); done
# Data and checkpoint paths validated before first forward; no old tests mounted.
for ds in Wikipedia LastFM; do
  low=${ds,,}; for f in all_positive_events.npz validation_candidates.npz; do [[ -f "$R6_ROOT/protocol/r6_candidates/$ds/$f" ]]; done
  for f in "ml_${low}.npy" "ml_${low}_node.npy"; do [[ -f "$R6_ROOT/data/$low/$f" ]]; done
  if [[ "$ds" == Wikipedia ]]; then runs=$WIKI_RUNS; [[ -f "$runs/frozen_gate_diagnosis.json" ]]; else runs=$LASTFM_RUNS; fi
  for seed in 0 1 2; do for f in best.pt fit_receipt.json validation_ranks.npz; do [[ -f "$runs/fixed_50pct/seed$seed/$f" ]]; done; done
done
data_mounts(){
  data=(); local ds=$1 low=${1,,} f
  for f in all_positive_events.npz validation_candidates.npz; do data+=(--mount "$(mount_file "$R6_ROOT/protocol/r6_candidates/$ds/$f" "/r6_root/protocol/r6_candidates/$ds/$f")"); done
  for f in "ml_${low}.npy" "ml_${low}_node.npy"; do data+=(--mount "$(mount_file "$R6_ROOT/data/$low/$f" "/r6_root/data/$low/$f")"); done
}
# CPU dependency and original-gate preflight BEFORE any GPU run.
docker run "${cpu[@]}" "${gatemount[@]}" "$id" -u /kit/cpu_readout.py preflight --r9-results /r9_results --out /out 2>&1 | tee "$R9D2_OUT/logs/cpu_preflight.log"
docker run "${cpu[@]}" "${gatemount[@]}" --mount "type=bind,src=$R9D2_RUN01,dst=/run01,readonly" "$id" -u /run02/reuse_seed0.py --r9-results /r9_results --run01 /run01 --out /out 2>&1 | tee "$R9D2_OUT/logs/reuse_seed0.log"
# Reserve this single GPU using the lab's existing scheduling policy before invoking this launcher.
# First seed is unique; shell fail-closed aborts entire queue on any failure.
for ds in Wikipedia LastFM; do
  data_mounts "$ds"; extra=()
  if [[ "$ds" == Wikipedia ]]; then runs=$WIKI_RUNS; lock=$WIKI_LOCK; extra+=(--mount "$(mount_file "$runs/frozen_gate_diagnosis.json" /old_runs/frozen_gate_diagnosis.json)"); else runs=$LASTFM_RUNS; lock=$LASTFM_LOCK; fi
  for seed in 0 1 2; do
    if [[ "$ds" == Wikipedia && "$seed" == 0 ]]; then continue; fi
    check_idle
    old=(--mount "$(mount_file "$lock" /old_lock.json)")
    for f in best.pt fit_receipt.json validation_ranks.npz; do old+=(--mount "$(mount_file "$runs/fixed_50pct/seed$seed/$f" "/old_runs/fixed_50pct/seed$seed/$f")"); done
    docker run "${gpu[@]}" "${gatemount[@]}" "${enginemount[@]}" "${data[@]}" "${extra[@]}" "${old[@]}" "$id" -u /kit/gpu_extract.py --dataset "$ds" --seed "$seed" --r9-results /r9_results --root /r6_root --r6-scripts /r6_scripts --backbone /backbone --old-runs /old_runs --old-lock /old_lock.json --out /out 2>&1 | tee "$R9D2_OUT/logs/gpu_${ds}_seed${seed}.log"
  done
done
# CPU stage only after all six sealed logits files pass the original parity gate.
docker run "${cpu[@]}" "${gatemount[@]}" "$id" -u /kit/cpu_readout.py seal --r9-results /r9_results --out /out 2>&1 | tee "$R9D2_OUT/logs/seal.log"
for ds in Wikipedia LastFM; do
  data_mounts "$ds"; if [[ "$ds" == Wikipedia ]]; then runs=$WIKI_RUNS; else runs=$LASTFM_RUNS; fi
  for seed in 0 1 2; do
    docker run "${cpu[@]}" "${gatemount[@]}" "${data[@]}" --mount "$(mount_file "$runs/fixed_50pct/seed$seed/validation_ranks.npz" /old_ranks.npz)" "$id" -u /kit/cpu_readout.py fit --dataset "$ds" --seed "$seed" --root /r6_root --old-ranks /old_ranks.npz --r9-results /r9_results --out /out 2>&1 | tee "$R9D2_OUT/logs/cpu_${ds}_seed${seed}.log"
  done
done
docker run "${cpu[@]}" "${gatemount[@]}" "$id" -u /kit/cpu_readout.py analyze --r9-results /r9_results --out /out 2>&1 | tee "$R9D2_OUT/logs/joint_analysis.log"

