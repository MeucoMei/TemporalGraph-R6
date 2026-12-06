#!/usr/bin/env bash
# Dispatch only the registered Wikipedia fit arms. Common test dispatch uses a separate lock.
set -euo pipefail
umask 077
lab="${1:?provide R6 lab root}"
work="$lab/wiki-control-r1"
cd "$work"
mkdir -p dispatch logs
exec 9>dispatch/.lock
flock -n 9
image="$(docker inspect --format '{{.Image}}' temporalgraph-r6-ens-tgat-wikipedia)"
methods=(random fixed_50pct static_degree ens_linear atnsf)
while true; do
  pending=0
  for seed in 0 1 2; do
    for method in "${methods[@]}"; do
      job="temporalgraph-r6-wiki-core-$method-s$seed"
      if [[ -f "dispatch/$job.terminal" ]]; then continue; fi
      state="$(docker inspect --format '{{.State.Status}}' "$job" 2>/dev/null || true)"
      if [[ "$state" == exited || "$state" == dead ]]; then
        docker logs "$job" > "logs/$job.log" 2>&1
        facts="$(docker inspect --format '{{.State.Status}} {{.State.ExitCode}} {{.State.OOMKilled}}' "$job")"
        status=INCONCLUSIVE
        if [[ "$facts" == 'exited 0 false' && -s "runs/$method/seed$seed/fit_receipt.json" ]]; then
          status=FIT_AND_VALIDATION_COMPLETE
        else
          touch "dispatch/$method.failed"
        fi
        printf '%s %s %s\n' "$(date -u +%FT%TZ)" "$status" "$facts" > "dispatch/$job.terminal"
        continue
      fi
      if [[ "$state" == running ]]; then pending=1; continue; fi
      if [[ -n "$state" ]]; then pending=1; continue; fi
      if [[ -f "dispatch/$method.failed" ]]; then continue; fi
      pending=1
      if ((seed > 0)) && [[ ! -s "runs/$method/seed0/fit_receipt.json" ]]; then continue; fi
      for gpu in 0 1 2; do
        if [[ "$gpu" == 2 ]] && [[ "$(docker inspect --format '{{.State.Running}}' temporalgraph-r6-atnsf-reddit)" == true ]]; then
          continue
        fi
        active="$(nvidia-smi -i "$gpu" --query-compute-apps=pid --format=csv,noheader)"
        if [[ -n "$active" ]]; then continue; fi
        if [[ "$(docker ps -q --filter "label=r6.control.gpu=$gpu")" ]]; then continue; fi
        # The two seed-0 fits launched at handoff predate device labels.
        if [[ "$gpu:$state" == 0: && "$(docker inspect --format '{{.State.Running}}' temporalgraph-r6-wiki-core-random-s0)" == true ]]; then
          continue
        fi
        if [[ "$gpu:$state" == 1: && "$(docker inspect --format '{{.State.Running}}' temporalgraph-r6-wiki-core-fixed_50pct-s0)" == true ]]; then
          continue
        fi
        if docker run -d --name "$job" --network none --gpus "device=$gpu" --user "$(id -u):$(id -g)" \
           --label "r6.control.gpu=$gpu" -e HOME=/tmp -e PYTHONPATH=/r6-runtime -e PYTHONUNBUFFERED=1 \
           -e OMP_NUM_THREADS=2 -e MKL_NUM_THREADS=2 -v "$lab/runtime/py311:/r6-runtime:ro" \
           -v "$work:/control:ro" -v "$work/runs:/runs" -w /control --entrypoint python "$image" \
           /control/scripts/r6_wiki_control_train.py /control /control/tgn "$method" "$seed" "/runs/$method/seed$seed"; then
          printf '%s %s gpu=%s\n' "$(date -u +%FT%TZ)" "$job" "$gpu"
          break
        fi
      done
    done
  done
  if (( ! pending )); then break; fi
  sleep 30
done
