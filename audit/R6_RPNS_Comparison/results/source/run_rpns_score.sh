#!/usr/bin/env bash
set -uo pipefail

dataset=${1:?dataset}
method=${2:?method}
seed=${3:?seed}
gpu=${4:?host GPU index}
case "$dataset" in
  Wikipedia) data_root=/control ;;
  LastFM) data_root=/research ;;
  *) echo "invalid dataset: $dataset" >&2; exit 2 ;;
esac
case "$method" in rpns90_global|rpns50_pool) ;; *) echo "invalid method: $method" >&2; exit 2 ;; esac
case "$seed" in 0|1|2) ;; *) echo "invalid seed: $seed" >&2; exit 2 ;; esac
case "$gpu" in 0|1|2) ;; *) echo "invalid GPU: $gpu" >&2; exit 2 ;; esac

out=/home/book/temporalgraph-r6-20261207/rpns_comparison
lab=/home/book/temporalgraph-r6-20261206
image=sha256:7693a9e0f67b5d94d15d694bbbc2fe4a8492f0de4186c3eb5a59f1f85ec8189a
key="${dataset}_score_${method}_seed${seed}_gpu${gpu}"
container="rpns-${key//_/-}"
mkdir -p "$out/logs" "$out/resources" "$out/status"
claim="$out/status/score_claim_${dataset}_${method}_seed${seed}"
if ! mkdir "$claim" 2>/dev/null; then
  echo "refusing duplicate score claim: $dataset $method seed $seed" >&2
  exit 73
fi
log="$out/logs/$key.log"
gpu_log="$out/resources/$key.gpu.csv"
cpu_log="$out/resources/$key.docker_stats.csv"
time_log="$out/resources/$key.time.txt"
status_file="$out/status/$key.json"
printf 'start_utc=%s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" > "$log"

nvidia-smi -i "$gpu" --query-gpu=timestamp,utilization.gpu,memory.used,memory.total --format=csv,noheader,nounits -l 1 > "$gpu_log" 2>&1 &
gpu_monitor=$!

/usr/bin/time -v -o "$time_log" docker run --rm --name "$container" --network none \
  --gpus "device=$gpu" --user 1004:1004 \
  -e PYTHONPATH=/control/scripts:/research:/r6-runtime \
  -e OMP_NUM_THREADS=1 -e MKL_NUM_THREADS=1 -e NUMEXPR_NUM_THREADS=1 \
  -v "$lab/wiki-control-r1:/control:ro" \
  -v "$lab/p0p1-research:/research:ro" \
  -v "$lab/runtime/py311:/r6-runtime:ro" \
  -v "$out:/out" \
  -v "$out/inputs/R6_RPNS_Comparison:/rpns-src:ro" \
  --entrypoint python "$image" \
  /rpns-src/compare_rpns.py score --dataset "$dataset" --root "$data_root" \
  --backbone /control/tgn --out /out --method "$method" --seed "$seed" --device cuda:0 \
  >> "$log" 2>&1 &
docker_pid=$!
printf 'timestamp_utc,docker_cpu_percent,container_memory_usage\n' > "$cpu_log"
while kill -0 "$docker_pid" 2>/dev/null; do
  docker stats --no-stream --format '{{.CPUPerc}},{{.MemUsage}}' "$container" 2>/dev/null \
    | sed "s/^/$(date -u +%Y-%m-%dT%H:%M:%SZ),/" >> "$cpu_log" || true
  sleep 5
done
wait "$docker_pid"
rc=$?
kill "$gpu_monitor" 2>/dev/null || true
wait "$gpu_monitor" 2>/dev/null || true
printf 'end_utc=%s\nexit_code=%s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$rc" >> "$log"
printf '{"key":"%s","dataset":"%s","phase":"score","method":"%s","seed":%s,"gpu":%s,"exit_code":%s,"log":"%s","gpu_samples":"%s","cpu_samples":"%s","time":"%s"}\n' \
  "$key" "$dataset" "$method" "$seed" "$gpu" "$rc" "$log" "$gpu_log" "$cpu_log" "$time_log" > "$status_file"
exit "$rc"