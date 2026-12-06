#!/usr/bin/env bash
# Complete Wikipedia fits, the matched diagnostic, then one locked test release.
set -euo pipefail
umask 077
lab="${1:?pass the R6 server root}"
root="$lab/wiki-control-r1"
cd "$root"
mkdir -p logs dispatch runs
exec 9>dispatch/.lock
flock 9
image="$(docker inspect --format '{{.Image}}' temporalgraph-r6-ens-tgat-wikipedia)"
sourcedir="$lab/native-wiki/official/CurNM"
test -s "$sourcedir/Ring_dens/ring_robust.py"
common=(--network none --user "$(id -u):$(id -g)" -e HOME=/tmp -e OMP_NUM_THREADS=2 -e MKL_NUM_THREADS=2
        -e PYTHONUNBUFFERED=1 -e PYTHONPATH=/r6-runtime
        -v "$lab/runtime/py311:/r6-runtime:ro" -v "$root:/control:ro"
        -v "$root/runs:/runs" -v "$sourcedir:/curnm:ro" -w /control --entrypoint python)

gpu_job() {
  local gpu="$1" job="$2" stamp
  shift 2
  stamp="$(date -u +%Y%m%d_%H%M%S)"
  if docker inspect "$job" >/dev/null 2>&1; then
    if [[ "$(docker inspect --format '{{.State.Running}}' "$job")" == true ]]; then
      docker wait "$job" > "logs/$job.wait.$stamp.txt"
      [[ "$(cat "logs/$job.wait.$stamp.txt")" == 0 ]]
      return
    fi
    docker rename "$job" "$job-prior-$stamp"
  fi
  while [[ -n "$(nvidia-smi -i "$gpu" --query-compute-apps=pid --format=csv,noheader)" ]]; do
    sleep 30
  done
  printf '%s %s gpu=%s\n' "$(date -u +%FT%TZ)" "$job" "$gpu"
  docker run --name "$job" --gpus "device=$gpu" "${common[@]}" "$image" "$@" > "logs/$job.$stamp.log" 2>&1
}

collect_status() {
  local reason="$1" stamp status
  stamp="$(date -u +%Y%m%d_%H%M%S)"
  status="$root/runs/closeout_status.json"
  python3 - "$root" "$reason" > "$status.part" <<'PY'
import glob, json, os, sys
root, reason = sys.argv[1:]
rows = []
for p in sorted(glob.glob(root + "/runs/*/seed*/fit_receipt.json")):
    with open(p) as f:
        record = json.load(f)
    rows.append(dict(run=os.path.relpath(p, root), status=record["status"],
        epochs=len(record.get("epochs", [])), best_epoch=record.get("best_epoch"),
        train_seconds=sum(e.get("train_s", 0) for e in record.get("epochs", [])),
        validation_seconds=sum(e.get("validation_s", 0) for e in record.get("epochs", [])),
        checkpoint_sha256=record["checkpoint_sha256"]))
print(json.dumps(dict(status=reason, fits=rows), indent=2))
PY
  mv "$status.part" "$status"
  local target="$lab/return/r6_wiki_core_status_$stamp.tar"
  local items=(runs/closeout_status.json)
  local file
  for file in runs/wikipedia_results/wikipedia_test_metrics.csv runs/wikipedia_results/wikipedia_paired_statistics.csv \
      runs/wikipedia_results/wikipedia_frozen_outcome.json runs/wikipedia_validation_lock.json runs/frozen_gate_diagnosis.json; do
    [[ ! -s "$file" ]] || items+=("$file")
  done
  tar -cf "$target.part" "${items[@]}"
  mv "$target.part" "$target"
  (cd "$lab/return" && sha256sum "$(basename "$target")") > "$target.sha256"
}
trap 'collect_status CLOSEOUT_FAILED_OR_BLOCKED' ERR
collect_status CUR_NM_AND_MATCHED_DIAGNOSTICS_DISPATCHED

run_curnm_and_diagnostic() {
  local gpu="$1" seed="$2"
  if [[ ! -s "runs/curnm/seed$seed/fit_receipt.json" ]]; then
    gpu_job "$gpu" "temporalgraph-r6-wiki-curnm-s$seed" \
      /control/scripts/r6_wiki_curnm_fit.py /control /control/tgn /curnm "$seed" "/runs/curnm/seed$seed"
  fi
  if [[ -s "runs/random/seed$seed/fit_receipt.json" && ! -s "runs/random_reduced/seed$seed/fit_receipt.json" ]]; then
    gpu_job "$gpu" "temporalgraph-r6-wiki-reduced-s$seed" \
      /control/scripts/r6_wiki_control_capacity.py /control /control/tgn /runs "$seed"
  fi
}

jobs=()
for seed in 0 1 2; do
  run_curnm_and_diagnostic "$seed" "$seed" &
  jobs+=("$!")
done
failed=0
for j in "${jobs[@]}"; do wait "$j" || failed=1; done
if ((failed)); then collect_status FIT_FAILED; exit 1; fi
for method in random fixed_50pct static_degree ens_linear atnsf curnm random_reduced; do
 for seed in 0 1 2; do
   if [[ ! -s "runs/$method/seed$seed/fit_receipt.json" ]]; then
     collect_status INCOMPLETE_VALIDATION_MATRIX
     exit 75
   fi
 done
done

docker run --rm "${common[@]}" "$image" /control/scripts/r6_wiki_control_diagnosis.py /control \
  gate /runs /control/protocol/r6_wiki_control_demand_20261206.json
if [[ ! -s runs/wikipedia_validation_lock.json ]]; then
  docker run --rm "${common[@]}" "$image" /control/scripts/r6_wiki_control_lock.py /runs /runs/wikipedia_validation_lock.json
fi
collect_status VALIDATION_LOCK_VERIFIED

score_seed() {
  local seed="$1" m
  for m in random fixed_50pct static_degree ens_linear atnsf curnm; do
    if [[ ! -s "runs/$m/seed$seed/test_receipt.json" ]]; then
      gpu_job "$seed" "temporalgraph-r6-wiki-score-$m-s$seed" /control/scripts/r6_wiki_control_score.py \
        /control /control/tgn /runs /runs/wikipedia_validation_lock.json "$m" "$seed" || return "$?"
    fi
  done
}

jobs=()
for seed in 0 1 2; do score_seed "$seed" & jobs+=("$!"); done
failed=0
for j in "${jobs[@]}"; do wait "$j" || failed=1; done
if ((failed)); then collect_status TEST_FAILED; exit 1; fi
docker run --rm "${common[@]}" "$image" /control/scripts/r6_wiki_control_analysis.py \
  /control /runs /runs/wikipedia_validation_lock.json /runs/wikipedia_results
collect_status ALL_WIKIPEDIA_CONTROLLED_RESULTS_VERIFIED
