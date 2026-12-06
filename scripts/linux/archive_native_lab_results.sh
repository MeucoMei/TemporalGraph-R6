#!/usr/bin/env bash
# Save the native job receipts, original metrics and checkpoints after execution ends.
set -eo pipefail
umask 077
root="$(cd "$(dirname "$0")/.." && pwd)"
method="${1:?expected curnm or atnsf}"
case "$method" in
  curnm) prefix=CurNM_WIKI; model=official/CurNM/saved_models; outputs=official/CurNM/saved_results ;;
  atnsf) prefix=ATNSF_wiki; model=official/ATNSF/models/tgn-async; outputs= ;;
  *) exit 2 ;;
esac
job="${2:-temporalgraph-r6-$method-wikipedia}"
cd "$root"
mkdir -p environment logs
code="$(docker wait "$job")"
docker logs "$job" > "logs/${method}_lab_container.log" 2>&1
checks="environment/${method}_lab_terminal_state.txt"
docker inspect --format '{{.State.Status}} {{.State.ExitCode}} {{.State.StartedAt}} {{.State.FinishedAt}} {{.Image}}' "$job" > "$checks"
shopt -s nullglob
done_files=(checkpoints/linux_native/"$prefix"_seed*.done)
matched=0
for receipt in "${done_files[@]}"; do
    if sed 's#  /native/#  #' "$receipt" | sha256sum -c - >> "$checks"; then
        matched=$((matched + 1))
    fi
done
printf 'checked_completion_receipts=%s\n' "$matched" >> "$checks"
state=INCONCLUSIVE
if [[ "$code" = 0 && "$matched" = 3 && "${#done_files[@]}" = 3 ]]; then state=RECEIPTS_READY; fi
printf 'status=%s\n' "$state" >> "$checks"
items=("$checks" "logs/${method}_lab_container.log" "${done_files[@]}")
if [[ "$method" = curnm && -d official/CurNM/logs ]]; then
    items+=(official/CurNM/logs)
fi
for area in "$model" "$outputs" environment/"${method}"* logs/"${prefix%%_*}"_TGN_* logs/linux_gpu_run-"$method"_*; do
    [[ -n "$area" && "$area" != "$checks" && -e "$area" ]] && items+=("$area")
done
parent="$(dirname "$root")/return"
mkdir -p "$parent"
tarball="$parent/${method}_wiki_return_$(date -u +%Y%m%d_%H%M%S).tar"
tar -cf "$tarball.part" "${items[@]}"
mv "$tarball.part" "$tarball"
(cd "$parent" && sha256sum "$(basename "$tarball")" > "$(basename "$tarball").sha256")
printf '%s %s\n' "$state" "$tarball"
