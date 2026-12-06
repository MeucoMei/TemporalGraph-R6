#!/usr/bin/env bash
# Stage verified inputs and release the Reddit ENS matrix after Wikipedia exits.
set -euo pipefail
umask 077
root="$(cd "${1:?expected the lab run directory}" && pwd)"
action="${2:?expected stage or ens-reddit}"
incoming="$root/incoming"
returns="$root/return"
ens="$root/ens-tgat-reddit"
native="$root/native-wiki"
image=sha256:7693a9e0f67b5d94d15d694bbbc2fe4a8492f0de4186c3eb5a59f1f85ec8189a

verify_transfer() {
  local file="$1" bytes="$2"
  for ((attempt=0; attempt<180; attempt++)); do
    if [[ -s "$incoming/$file.sha256" && -f "$incoming/$file" ]] &&
       [[ "$(stat -c '%s' "$incoming/$file")" = "$bytes" ]] &&
       (cd "$incoming" && sed 's/\r$//' "$file.sha256" | sha256sum -c --status -); then
      printf '%s: verified %s bytes\n' "$file" "$bytes"
      return
    fi
    sleep 10
  done
  printf 'BLOCKED missing or invalid transfer %s\n' "$file" >&2
  return 78
}

stage_inputs() {
  verify_transfer ens_tgat_reddit_input.tar 967280640
  verify_transfer ens_tgat_wikipedia_20261206_104333.tar 121247744
  mkdir -p "$ens"
  tar -xf "$incoming/ens_tgat_wikipedia_20261206_104333.tar" -C "$ens" ./official ./scripts
  tar -xf "$incoming/ens_tgat_reddit_input.tar" -C "$ens"
  # Use the already exercised launcher, which supports the image's absent Git binary.
  install -m 600 "$root/ens-tgat/scripts/run_ens_tgat_linux.py" "$ens/scripts/run_ens_tgat_linux.py"
  docker run --rm --network none --user "$(id -u):$(id -g)" -v "$ens:/r6:ro" -w /r6 \
    --entrypoint python "$image" /r6/scripts/run_ens_tgat_linux.py reddit \
    /r6/environment/ens_reddit_reference_config.json --verify-only > "$ens/environment/reddit_verified_matrix.json.part"
  mv "$ens/environment/reddit_verified_matrix.json.part" "$ens/environment/reddit_verified_matrix.json"

  verify_transfer native_tgl_reddit_lastfm_input.tar 628767744
  tar -xf "$incoming/native_tgl_reddit_lastfm_input.tar" -C "$native"
  for dataset in REDDIT LASTFM; do
    (cd "$native/data/tgl/$dataset" && sed -i 's/\r$//' SHA256SUMS && sha256sum -c SHA256SUMS)
    cur="$native/official/CurNM/DATA/$dataset"
    atn="$native/official/ATNSF/examples/data/${dataset,,}"
    [[ -L "$cur" ]] || ln -s "../../../data/tgl/$dataset" "$cur"
    [[ -L "$atn" ]] || ln -s "../../../../data/tgl/$dataset" "$atn"
    [[ "$(realpath -e "$cur")" = "$native/data/tgl/$dataset" ]]
    [[ "$(realpath -e "$atn")" = "$native/data/tgl/$dataset" ]]
  done
  printf 'INPUTS_VERIFIED %s\n' "$(date -u +%FT%TZ)"
}

run_reddit() {
  local predecessor=temporalgraph-r6-ens-tgat-wikipedia job=temporalgraph-r6-ens-tgat-reddit
  local prefix sampler count code state archive active
  code="$(docker wait "$predecessor")"
  if [[ "$code" != 0 ]]; then
    printf 'BLOCKED Wikipedia predecessor exit=%s\n' "$code" >&2
    return 78
  fi
  for ((count=0; count<120; count++)); do
    if [[ -s "$ens/environment/reddit_verified_matrix.json" ]] &&
       grep -q '^status=RECEIPTS_READY$' "$root/ens-tgat/environment/ens_lab_terminal_state.txt" 2>/dev/null; then
      break
    fi
    sleep 10
  done
  [[ -s "$ens/environment/reddit_verified_matrix.json" ]]
  grep -q '^status=RECEIPTS_READY$' "$root/ens-tgat/environment/ens_lab_terminal_state.txt"
  active="$(nvidia-smi -i 0 --query-compute-apps=pid --format=csv,noheader)"
  if [[ -n "$active" ]]; then
    printf 'BLOCKED GPU 0 is occupied\n' >&2
    return 78
  fi
  docker run -d --name "$job" --network none --gpus device=0 --user "$(id -u):$(id -g)" \
    -e HOME=/tmp -e PYTHONPATH=/r6-runtime -e PYTHONUNBUFFERED=1 \
    -v "$ens:/r6" -v "$root/runtime/py311:/r6-runtime:ro" -w /r6 --entrypoint python "$image" \
    /r6/scripts/run_ens_tgat_linux.py reddit /r6/environment/ens_reddit_reference_config.json
  code="$(docker wait "$job")"
  docker inspect --format '{{.State.Status}} {{.State.ExitCode}} {{.State.StartedAt}} {{.State.FinishedAt}} {{.Image}}' \
    "$job" > "$ens/environment/ens_lab_reddit_terminal_state.txt"
  docker logs "$job" > "$ens/logs/ens_lab_reddit_container.log" 2>&1
  count=0
  for prefix in TGAT TGAT_cl_linear TGAT_cl_root TGAT_cl_geometric; do
    for sampler in hist_nre induc_nre; do
      if [[ -s "$ens/checkpoints/ens_tgat_reddit_${prefix}_${sampler}.json" ]]; then
        count=$((count+1))
      fi
    done
  done
  state=INCONCLUSIVE
  if [[ "$code" = 0 && "$count" = 8 ]]; then state=RECEIPTS_READY; fi
  printf 'status=%s\n' "$state" >> "$ens/environment/ens_lab_reddit_terminal_state.txt"
  archive="$returns/ens_tgat_reddit_return_$(date -u +%Y%m%d_%H%M%S).tar"
  tar -cf "$archive.part" -C "$ens" environment logs checkpoints official/ENS/tgat/saved_models official/ENS/tgat/saved_checkpoints
  mv "$archive.part" "$archive"
  (cd "$returns" && sha256sum "$(basename "$archive")" > "$(basename "$archive").sha256")
  printf '%s %s\n' "$state" "$archive"
}

mkdir -p "$returns"
case "$action" in
  stage) stage_inputs ;;
  ens-reddit) run_reddit ;;
  *) exit 2 ;;
esac
