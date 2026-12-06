#!/usr/bin/env bash
# Bundle the sealed results and audit receipts for transport after the dispatcher exits.
set -euo pipefail
umask 077
cd "${1:?provide R6 P0/P1 work directory}"
pid="$(cat lastfm_logs/dispatcher.pid)"
until grep -q 'LASTFM_RESULT_READY$' lastfm_logs/dispatcher.log; do
    if ! kill -0 "$pid" 2>/dev/null || [[ "$(ps -p "$pid" -o stat=)" == Z* ]]; then
        printf '%s dispatcher stopped without a completion marker\n' "$(date -u +%FT%TZ)" >&2
        exit 1
    fi
    sleep 60
done
files=(validation_activity_group_receipt.json receipts/lastfm_input_contract.json
    lastfm_runs/lastfm_validation_lock.json lastfm_groups/test_activity_group_receipt.json
    lastfm_confirm/paired_rank_diagnostics.csv lastfm_confirm/paired_rank_diagnostics.json
    lastfm_confirm/registered_outcome.json lastfm_confirm/fit_timing_and_artifacts.csv
    lastfm_logs/dispatcher.log lastfm_logs/additional_parallel_fits.log
    lastfm_logs/first_wave_gpu_samples.txt lastfm_logs/lastfm_confirm.log)
for arm in static_degree fixed_50pct; do
    files+=("lastfm_runs/pilot/$arm/seed0/pilot.json")
    for seed in 0 1 2; do
        for receipt in fit_receipt test_receipt; do
            files+=("lastfm_runs/$arm/seed$seed/$receipt.json")
        done
        for phase in fit score; do
            files+=("lastfm_logs/temporalgraph-r6-p0p1-lastfm-$phase-${arm}-s$seed.log")
        done
    done
done
for file in "${files[@]}"; do test -f "$file"; done
mkdir -p lastfm_export
sha256sum "${files[@]}" > lastfm_export/files.sha256
tar -czf lastfm_export/LastFM_R6_P0P1_final.tar.gz.part lastfm_export/files.sha256 "${files[@]}"
mv lastfm_export/LastFM_R6_P0P1_final.tar.gz.part lastfm_export/LastFM_R6_P0P1_final.tar.gz
sha256sum lastfm_export/LastFM_R6_P0P1_final.tar.gz > lastfm_export/LastFM_R6_P0P1_final.tar.gz.sha256
printf '%s LASTFM_EXPORT_READY\n' "$(date -u +%FT%TZ)"
