#!/usr/bin/env bash
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
if [[ $# -ne 2 ]]; then echo "Usage: $0 R6_ROOT NEW_WORKSPACE" >&2; exit 2; fi
R6_ROOT="$(realpath "$1")"; WORK="$2"
if [[ -e "$WORK" ]]; then echo 'Refusing to overwrite workspace' >&2; exit 1; fi
export CUDA_VISIBLE_DEVICES='' PYTHONHASHSEED=0
mkdir -p "$WORK"
# Work on a fresh copy of the exact previous kit; R9 original files remain untouched.
unzip -q "$HERE/R9_Independent_Time_Diagnostic_CPU_Kit.zip" -d "$WORK"
cd "$WORK/R9_Independent_Time_Diagnostic"
sha256sum -c SHA256SUMS.txt | tee original_manifest_check.log
sha256sum -c preregistration.sha256
python selftest.py | tee completion_selftest.log
# Failure, nonconvergence, or missing inputs must stop; do not fabricate LastFM.
python -u diagnose.py --dataset LastFM --r6-root "$R6_ROOT" --out results/LastFM 2>&1 | tee LastFM.log
python analyze.py --root results | tee completion_analysis.log
python - <<'PY'
import json
from pathlib import Path
p=Path('results/summary.json'); s=json.loads(p.read_text())
assert set(s['completed_datasets'])=={'Wikipedia','Reddit','LastFM'} and s['core_holm_family']==24 and not s['lastfm_pending']
gates={r['dataset']:r['diagnostic_pass'] for r in s['diagnostic_gates'] if r['contrast']=='CT-C'}
print('R9 complete; R9-D proposed gate:', 'PASS' if gates['Wikipedia'] and gates['LastFM'] else 'STOP')
PY
find . -type f ! -path './__pycache__/*' ! -name 'COMPLETION_SHA256SUMS.txt' -print0 | sort -z | xargs -0 sha256sum > COMPLETION_SHA256SUMS.txt
