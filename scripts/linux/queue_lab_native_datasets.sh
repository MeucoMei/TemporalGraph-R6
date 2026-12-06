#!/usr/bin/env bash
# Run the full native Reddit and LastFM matrices after the verified Wikipedia run.
set -eo pipefail
umask 077
root="$(cd "${1:?expected the lab run directory}" && pwd)"
method="${2:?expected curnm or atnsf}"
predecessor="${3:-temporalgraph-r6-$method-wikipedia}"
runner="${4:-run_linux_gpu_legacy_baselines.sh}"
native="$root/native-wiki"
out="$root/return"
case "$method" in
  curnm)
    title=CurNM
    device=1
    image=sha256:1a5a52d8759042a94711e9db752f4987ca1cd2a48bb97f01a41b7d86f3928875
    repository=official/CurNM
    model_dir="$repository/saved_models"
    env=(
      -e HOME=/tmp -e DGLBACKEND=pytorch -e DGLDEFAULTDIR=/runtime/curnm310/dgl-config
      -e PYTHONPATH=/native/official/CurNM:/runtime/curnm310/site:/runtime/curnm310/dgl-conda/lib/python3.10/site-packages
      -e LD_LIBRARY_PATH=/runtime/curnm310/dgl-conda/lib:/opt/conda/lib:/usr/local/nvidia/lib:/usr/local/nvidia/lib64
      -e R6_CURNM_PYTHON=/opt/conda/bin/python -e R6_CURNM_EXPECTED_CUDA=12.1
    ) ;;
  atnsf)
    title=ATNSF
    device=2
    image=sha256:7693a9e0f67b5d94d15d694bbbc2fe4a8492f0de4186c3eb5a59f1f85ec8189a
    repository=official/ATNSF
    model_dir="$repository/models/tgn-async"
    env=(
      -e HOME=/tmp -e PYTHONPATH=/runtime/atnsf312/site
      -e LD_LIBRARY_PATH=/opt/conda/lib/python3.11/site-packages/cusparselt/lib:/usr/local/nvidia/lib:/usr/local/nvidia/lib64
      -e R6_ATNSF_PYTHON=/runtime/cpython-3.12.10/bin/python3.12 -e R6_ATNSF_EXPECTED_CUDA=12.4
    ) ;;
  *) exit 2 ;;
esac

cd "$native"
shopt -s nullglob
code="$(docker wait "$predecessor")"
if [[ "$code" != 0 ]]; then
  printf 'BLOCKED Wikipedia predecessor exit=%s\n' "$code" >&2
  exit 78
fi
for ((attempt=0; attempt<120; attempt++)); do
  if grep -q '^status=RECEIPTS_READY$' "environment/${method}_lab_terminal_state.txt" 2>/dev/null &&
     grep -q '^INPUTS_VERIFIED ' "$out/followup_input_staging.log"; then
    break
  fi
  sleep 10
done
grep -q '^status=RECEIPTS_READY$' "environment/${method}_lab_terminal_state.txt"
grep -q '^INPUTS_VERIFIED ' "$out/followup_input_staging.log"

run_dataset() {
  local dataset="$1" label job active code checked receipt terminal controller state archive
  local -a receipts items models source_logs reported
  label="$dataset"
  job="temporalgraph-r6-$method-$dataset"
  if [[ "$method" = curnm ]]; then label="${dataset^^}"; fi
  active="$(nvidia-smi -i "$device" --query-compute-apps=pid --format=csv,noheader)"
  if [[ -n "$active" ]]; then
    printf 'BLOCKED GPU %s is occupied\n' "$device" >&2
    return 78
  fi
  docker run -d --name "$job" --network none --gpus "device=$device" --user "$(id -u):$(id -g)" "${env[@]}" \
    -v "$root/runtime:/runtime" -v "$native:/native" -w /native --entrypoint bash "$image" \
    "/native/scripts/$runner" "run-$method" "$dataset"
  code="$(docker wait "$job")"
  controller="logs/${method}_${dataset}_lab_container.log"
  docker logs "$job" > "$controller" 2>&1
  terminal="environment/${method}_${dataset}_lab_terminal_state.txt"
  docker inspect --format '{{.State.Status}} {{.State.ExitCode}} {{.State.StartedAt}} {{.State.FinishedAt}} {{.Image}}' \
    "$job" > "$terminal"
  receipts=(checkpoints/linux_native/"${title}_${label}"_seed*.done)
  checked=0
  for receipt in "${receipts[@]}"; do
    if sed 's#  /native/#  #' "$receipt" | sha256sum -c - >> "$terminal"; then
      checked=$((checked+1))
    fi
  done
  state=INCONCLUSIVE
  if [[ "$code" = 0 && "$checked" = 3 && "${#receipts[@]}" = 3 ]]; then state=RECEIPTS_READY; fi
  printf 'checked_completion_receipts=%s\nstatus=%s\n' "$checked" "$state" >> "$terminal"
  items=("$terminal" "$controller" "data/tgl/${dataset^^}/SHA256SUMS"
         "${receipts[@]}" logs/"${title}_TGN_${label}"_seed*.log)
  if [[ "$method" = curnm ]]; then
    models=("$model_dir/${label}"_CurNM_TGN_R6_seed*.pth)
    reported=("$repository/saved_results/${label}"-TGN_R6_seed*.csv)
    source_logs=("$repository/logs/${label}"-TGN_R6_seed*-CurNM-*.log)
    items+=("${models[@]}" "${reported[@]}" "${source_logs[@]}")
  else
    models=("$model_dir"/R6_seed*-"$label".pt "$model_dir"/R6_seed*-"$label"-mem.pt)
    items+=("${models[@]}")
  fi
  archive="$out/${method}_${dataset}_return_$(date -u +%Y%m%d_%H%M%S).tar"
  tar -cf "$archive.part" "${items[@]}"
  mv "$archive.part" "$archive"
  (cd "$out" && sha256sum "$(basename "$archive")" > "$(basename "$archive").sha256")
  printf '%s %s\n' "$state" "$archive"
  [[ "$state" = RECEIPTS_READY ]]
}

run_dataset reddit
run_dataset lastfm
