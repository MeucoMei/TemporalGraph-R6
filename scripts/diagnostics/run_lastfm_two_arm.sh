#!/usr/bin/env bash
# Run the six registered fits, seal validation, then score and analyze once.
set -euo pipefail
umask 077
lab="$(cd "${1:?provide R6 lab root}" && pwd)"
research="$lab/p0p1-research"
control="$lab/wiki-control-r1"
cd "$research"
mkdir -p receipts lastfm_runs lastfm_logs
exec 9>lastfm_runs/.dispatch.lock
flock -n 9
image="$(docker inspect --format '{{.Image}}' temporalgraph-r6-ens-tgat-wikipedia)"
execution=(--network none --user "$(id -u):$(id -g)" -e HOME=/tmp
    -e PYTHONPATH=/control/scripts:/runtime -e PYTHONUNBUFFERED=1
    -e OPENBLAS_NUM_THREADS=1 -e OMP_NUM_THREADS=1 -e MKL_NUM_THREADS=1
    -v "$lab/runtime/py311:/runtime:ro" -v "$control:/control:ro"
    -v "$research:/research" -w /research --entrypoint python)
adapter=(r6_lastfm_control.py)
args=(/research /control/tgn /research/lastfm_runs
    --preflight validation_activity_group_receipt.json --contract receipts/lastfm_input_contract.json)
arms=(static_degree fixed_50pct)
seeds=(0 1 2)

run_matrix() {
    local phase="$1" receipt="$2" pending arm seed job state gpu active
    while true; do
        pending=0
        for seed in "${seeds[@]}"; do
            for arm in "${arms[@]}"; do
                job="temporalgraph-r6-p0p1-lastfm-$phase-${arm}-s$seed"
                state="$(docker inspect --format '{{.State.Status}}' "$job" 2>/dev/null || true)"
                if [[ "$state" == exited || "$state" == dead ]]; then
                    docker logs "$job" > "lastfm_logs/$job.log" 2>&1
                    [[ "$(docker inspect --format '{{.State.ExitCode}} {{.State.OOMKilled}}' "$job")" == '0 false' ]]
                    [[ -s "lastfm_runs/$arm/seed$seed/$receipt" ]]
                    continue
                fi
                [[ -s "lastfm_runs/$arm/seed$seed/$receipt" ]] && continue
                pending=1
                [[ -n "$state" ]] && continue
                for gpu in 0 1 2; do
                    active="$(nvidia-smi -i "$gpu" --query-compute-apps=pid --format=csv,noheader)"
                    [[ -z "$active" ]] || continue
                    [[ -z "$(docker ps -q --filter "label=r6.control.gpu=$gpu")" ]] || continue
                    docker run -d --name "$job" --gpus "device=$gpu" \
                        --label "r6.control.gpu=$gpu" "${execution[@]}" "$image" \
                        "${adapter[@]}" "$phase" "${args[@]}" --method "$arm" --seed "$seed"
                    printf '%s %s gpu=%s\n' "$(date -u +%FT%TZ)" "$job" "$gpu"
                    break
                done
            done
        done
        ((pending)) || break
        sleep 20
    done
}

[[ -s receipts/lastfm_input_contract.json ]]
for arm in "${arms[@]}"; do
    [[ -s "lastfm_runs/pilot/$arm/seed0/pilot.json" ]]
done
run_matrix fit fit_receipt.json
lock=lastfm_runs/lastfm_validation_lock.json
if [[ ! -s "$lock" ]]; then
    docker run --rm "${execution[@]}" "$image" "${adapter[@]}" lock "${args[@]}"
fi
if [[ ! -s lastfm_groups/test_activity_group_receipt.json ]]; then
    docker run --rm "${execution[@]}" "$image" prepare_activity_groups.py \
        --candidates protocol/r6_candidates/LastFM --out lastfm_groups --stage test --lock "$lock"
fi
run_matrix score test_receipt.json
if [[ ! -s lastfm_confirm/paired_rank_diagnostics.csv ]]; then
    docker run --rm "${execution[@]}" "$image" analyze_paired_rank_diagnostics.py \
        --runs lastfm_runs --lock "$lock" --groups lastfm_groups/test_activity_groups.csv \
        --out lastfm_confirm --mode external | tee lastfm_logs/lastfm_confirm.log
fi
if [[ ! -s lastfm_confirm/registered_outcome.json ]]; then
    docker run --rm "${execution[@]}" "$image" summarize_lastfm_confirmation.py /research
fi
printf '%s LASTFM_RESULT_READY\n' "$(date -u +%FT%TZ)"
