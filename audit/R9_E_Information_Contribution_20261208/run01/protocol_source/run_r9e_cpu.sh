#!/usr/bin/env bash
# R9-E only; no GPU, checkpoint, TGN import or test candidate mounts.
set -Eeuo pipefail
umask 077
KIT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
PIN='sha256:7693a9e0f67b5d94d15d694bbbc2fe4a8492f0de4186c3eb5a59f1f85ec8189a'
for key in R6_ROOT R9_RESULTS D2_ROOT R9D1_DEPS R9D1_DEPS_MANIFEST R9E_OUT; do
  [[ -n "${!key:-}" ]] || { echo "Missing $key" >&2; exit 2; }
done
(cd "$KIT" && sha256sum -c SHA256SUMS.txt)
for key in R6_ROOT R9_RESULTS D2_ROOT R9D1_DEPS R9D1_DEPS_MANIFEST; do
  printf -v "$key" '%s' "$(realpath -e -- "${!key}")"
done
image=${R6_IMAGE:-$PIN}; id=$(docker image inspect --format '{{.Id}}' "$image")
[[ "$id" == "$PIN" ]] || { echo 'Fixed image mismatch' >&2; exit 2; }
[[ $(sha256sum "$R9D1_DEPS_MANIFEST" | cut -d ' ' -f1) == 3766985a676e226027c2faaf580fe07ae2155cdde4c0284b00ccad56256ea903 ]] || { echo 'Dependency manifest mismatch' >&2; exit 2; }
[[ $(find "$R9D1_DEPS" -type f | wc -l) -eq 1512 && -z $(find "$R9D1_DEPS" -type l -print -quit) ]] || { echo 'Dependency tree mismatch' >&2; exit 2; }
# Resolve paths before any write. Reject output inside existing D2/R6/R9 roots.
R9E_OUT=$(realpath -m -- "$R9E_OUT")
for parent in "$D2_ROOT" "$R6_ROOT" "$R9_RESULTS" "$R9D1_DEPS" "$KIT"; do
  [[ "$R9E_OUT" != "$parent" && "$R9E_OUT" != "$parent/"* ]] || { echo 'Output must be independent of input' >&2; exit 2; }
done
[[ ! -e "$R9E_OUT" ]] || { echo 'New output directory required' >&2; exit 2; }
mkdir -p "$R9E_OUT/logs"
trap 'rc=$?; printf "exit_code=%s\nended_utc=%s\n" "$rc" "$(date -u +%FT%TZ)" > "$R9E_OUT/run_status.txt"; exit "$rc"' EXIT
(cd "$R9D1_DEPS" && sha256sum -c "$R9D1_DEPS_MANIFEST") > "$R9E_OUT/logs/dependency_hashes.log"
printf 'image_id=%s\nstarted_utc=%s\n' "$id" "$(date -u +%FT%TZ)" > "$R9E_OUT/image_binding.txt"
mount_file(){ local f; f=$(realpath -e -- "$1"); [[ -f "$f" ]]; printf 'type=bind,src=%s,dst=%s,readonly' "$f" "$2"; }
mounts=()
for f in summary.json Wikipedia/execution.json Reddit/execution.json LastFM/execution.json LastFM/input_audit.json; do
  mounts+=(--mount "$(mount_file "$R9_RESULTS/$f" "/r9_results/$f")")
done
for f in gpu_release.json readout/joint.json; do
  mounts+=(--mount "$(mount_file "$D2_ROOT/$f" "/d2/$f")")
done
for ds in Wikipedia LastFM; do
  for f in all_positive_events.npz validation_candidates.npz; do
    rel="protocol/r6_candidates/$ds/$f"; mounts+=(--mount "$(mount_file "$R6_ROOT/$rel" "/r6_root/$rel")")
  done
  for seed in 0 1 2; do
    for f in export_receipt.json parity.json environment.json validation_logits_PRIVATE.npz; do
      rel="extract/$ds/seed$seed/$f"; mounts+=(--mount "$(mount_file "$D2_ROOT/$rel" "/d2/$rel")")
    done
    for f in receipt.json cpu_parity.json B_fit.json D_fit.json late_metrics.npz; do
      rel="readout/$ds/seed$seed/$f"; mounts+=(--mount "$(mount_file "$D2_ROOT/$rel" "/d2/$rel")")
    done
  done
done
common=(--rm --pull=never --network none --read-only --tmpfs /tmp:rw,nosuid,size=2g --cap-drop ALL --security-opt no-new-privileges --cpus 2 --memory 8g --user "$(id -u):$(id -g)" --workdir /tmp
  -e HOME=/tmp -e PYTHONDONTWRITEBYTECODE=1 -e PYTHONNOUSERSITE=1 -e CUDA_VISIBLE_DEVICES=-1 -e NVIDIA_VISIBLE_DEVICES=void -e PYTHONPATH=/r9d1_deps -e "R9D2_IMAGE_PIN=$PIN"
  --mount "type=bind,src=$KIT,dst=/kit,readonly" --mount "type=bind,src=$R9E_OUT,dst=/out" --mount "type=bind,src=$R9D1_DEPS,dst=/r9d1_deps,readonly" --entrypoint python)
docker run "${common[@]}" "${mounts[@]}" "$id" -u /kit/audit_info.py run --r9-results /r9_results --root /r6_root --d2-root /d2 --out /out/results 2>&1 | tee "$R9E_OUT/logs/audit.log"
