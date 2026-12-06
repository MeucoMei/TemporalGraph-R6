#!/usr/bin/env bash
# Run the released CurNM and ATNSF TGN tracks on a CUDA-capable Linux system.
set -euo pipefail

root="$(cd "$(dirname "$0")/.." && pwd)"
action="${1:-probe}"
dataset="${2:-wiki}"
cur_rev=496afdc1103c95c0d14f85850cf761b9c05498c9
atn_rev=4420ff463edbffa0640812574fa917c13195101c
curnm="$root/official/CurNM"
atnsf="$root/official/ATNSF"
cur_python="$root/envs/curnm/bin/python"
atn_python="$root/envs/atnsf/bin/python"
mkdir -p "$root/environment" "$root/logs" "$root/checkpoints/linux_native"
timestamp="$(date -u +%Y%m%d_%H%M%S)"
exec > >(tee "$root/logs/linux_gpu_${action}_$timestamp.log") 2>&1

blocked() {
  printf 'BLOCKED %s\n' "$*"
  exit 78
}

verify_repo() {
  local repo="$1" expected="$2" actual
  [[ -d "$repo/.git" ]] || blocked "Missing pinned repository: $repo"
  if command -v git >/dev/null 2>&1; then
    actual="$(cd "$repo" && git rev-parse HEAD)"
  else
    # Archived checkouts are detached before they are transferred to job images.
    actual="$(cat "$repo/.git/HEAD")"
  fi
  [[ "$actual" == "$expected" ]] ||
    blocked "Unexpected pinned revision: $repo"
}

check_hardware() {
  [[ "$(uname -s)" == Linux ]] || blocked "This entry requires Linux or WSL2."
  local smi
  smi="$(command -v nvidia-smi || true)"
  if [[ -z "$smi" && -x /usr/lib/wsl/lib/nvidia-smi ]]; then
    smi=/usr/lib/wsl/lib/nvidia-smi
  fi
  [[ -n "$smi" ]] || blocked "NVIDIA GPU is unavailable in this Linux environment."
  "$smi" --query-gpu=name,driver_version,memory.total,compute_cap --format=csv ||
    blocked "NVIDIA driver cannot query the GPU."
}

check_torch() {
  local python="$1" expected_cuda="$2"
  [[ -x "$python" ]] || blocked "Missing interpreter: $python"
  "$python" - "$expected_cuda" <<'PY'
import json
import sys
import torch

if not torch.cuda.is_available() or torch.version.cuda != sys.argv[1]:
    raise SystemExit(f"CUDA validation failed for {torch.__version__}, toolkit {torch.version.cuda}")
x = torch.ones((512, 512), device="cuda")
if (x @ x)[0, 0].item() != 512:
    raise SystemExit("CUDA matrix result mismatch")
print(json.dumps({"torch": torch.__version__, "cuda": torch.version.cuda,
                  "gpu": torch.cuda.get_device_name(0), "compute": torch.cuda.get_device_capability(0)}))
PY
}

uv_tool() {
  if [[ -x "$root/environment/tools/uv" ]]; then
    printf '%s\n' "$root/environment/tools/uv"
  else
    command -v uv || blocked "Install uv in the Linux workspace or put it on PATH."
  fi
}

make_venv() {
  local target="$1" version="$2"
  if [[ ! -x "$target/bin/python" ]]; then
    "$uv" python install "$version"
    "$uv" venv --python "$version" "$target"
  fi
}

verify_tgl_wiki() {
  local directory="$1"
  (
    cd "$directory"
    printf '%s  %s\n' \
      69f67879da893af4f66849b50ceb54647d80788d726602fac9e65af23382c9cc edges.csv \
      a41ec6c5ce1e93a6764675fca6a4ab81e84acd82352271b95a304c9f8d239e8a edge_features.pt \
      72ce9dd29615d50f9b2c4d0ea6036d29121c1032387a9268a7099d10e0e054e4 ext_full.npz |
      sha256sum -c -
  )
}

verify_tgl() {
  local name="$1" directory="$2"
  case "$name" in
    WIKI) verify_tgl_wiki "$directory" ;;
    REDDIT|LASTFM)
      [[ -s "$directory/SHA256SUMS" ]] || blocked "Missing verified TGL file manifest: $directory"
      (cd "$directory" && sha256sum -c SHA256SUMS)
      ;;
    *) blocked "No verified TGL migration manifest for $name." ;;
  esac
}

check_cur_dgl() {
  export DGLBACKEND=pytorch
  PYTHONPATH="$curnm${PYTHONPATH:+:$PYTHONPATH}" "$cur_python" - <<'PY'
import dgl
import dgl.function as fn
import sampler_core
import torch

u = torch.tensor([0, 1], device="cuda")
v = torch.tensor([1, 2], device="cuda")
g = dgl.graph((u, v), num_nodes=3, device="cuda")
g.ndata["h"] = torch.ones((3, 1), device="cuda")
g.update_all(fn.copy_u("h", "m"), fn.sum("m", "out"))
if g.ndata["out"].flatten().tolist() != [0.0, 1.0, 1.0]:
    raise SystemExit("DGL CUDA message passing mismatch")
print("DGL CUDA probe passed", dgl.__version__, sampler_core.__file__)
PY
}

check_hardware
export UV_CACHE_DIR="$root/environment/uv-cache"
export UV_PYTHON_INSTALL_DIR="$root/environment/uv-python"
case "$action" in
  probe)
    uname -srmo
    df -h "$root"
    command -v nvcc && nvcc --version || true
    ;;
  install-atnsf)
    verify_repo "$atnsf" "$atn_rev"
    if [[ -z "${CUDA_HOME:-}" ]]; then
      nvcc="$(command -v nvcc || true)"
      [[ -n "$nvcc" ]] || blocked "ATNSF needs CUDA Toolkit 13.0 with nvcc, not just a runtime wheel."
      export CUDA_HOME="$(dirname "$(dirname "$(readlink -f "$nvcc")")")"
    fi
    "$CUDA_HOME/bin/nvcc" --version | tee "$root/environment/atnsf_nvcc.txt"
    grep -q 'release 13\.0,' "$root/environment/atnsf_nvcc.txt" ||
      blocked "The selected CUDA 13.0 Torch build and extension setup require CUDA Toolkit 13.0."
    uv="$(uv_tool)"
    make_venv "$root/envs/atnsf" 3.12.10
    "$uv" pip install --python "$atn_python" --index-url https://download.pytorch.org/whl/cu130 \
      'torch==2.9.1+cu130' 'torchvision==0.24.1+cu130'
    "$uv" pip install --python "$atn_python" setuptools wheel ninja pandas scikit-learn
    check_torch "$atn_python" 13.0
    export MAX_JOBS="${MAX_JOBS:-4}"
    "$uv" pip install --python "$atn_python" --no-build-isolation -e "$atnsf"
    "$atn_python" -c 'import atlas; print(atlas.__file__)'
    "$uv" pip freeze --python "$atn_python" > "$root/environment/atnsf_linux_requirements.txt"
    ;;
  install-curnm)
    verify_repo "$curnm" "$cur_rev"
    [[ -s "${CUR_NM_DGL_WHEEL:-}" && "${CUR_NM_DGL_SHA256:-}" =~ ^[0-9a-fA-F]{64}$ ]] ||
      blocked "Supply the audited CUDA DGL wheel and SHA-256 matching CPython 3.9 and PyTorch 2.7.1+cu128."
    printf '%s  %s\n' "$CUR_NM_DGL_SHA256" "$CUR_NM_DGL_WHEEL" | sha256sum -c -
    uv="$(uv_tool)"
    make_venv "$root/envs/curnm" 3.9.23
    "$uv" pip install --python "$cur_python" --index-url https://download.pytorch.org/whl/cu128 'torch==2.7.1+cu128'
    "$uv" pip install --python "$cur_python" "$CUR_NM_DGL_WHEEL" \
      'numpy==1.26.4' 'pandas==2.2.3' 'scipy==1.13.1' 'scikit-learn==1.6.1' \
      'py-tgb==2.2.0' 'torch-geometric==2.6.1' pyyaml tqdm pybind11
    check_torch "$cur_python" 12.8
    check_cur_dgl
    "$uv" pip freeze --python "$cur_python" > "$root/environment/curnm_linux_requirements.txt"
    ;;
  run-atnsf)
    verify_repo "$atnsf" "$atn_rev"
    atn_python="${R6_ATNSF_PYTHON:-$atn_python}"
    check_torch "$atn_python" "${R6_ATNSF_EXPECTED_CUDA:-13.0}"
    candidates="$atnsf/examples/data/$dataset"
    [[ -s "$candidates/edges.csv" ]] || blocked "Stage the official TGL dataset: $candidates"
    verify_tgl "${dataset^^}" "$candidates"
    history=0.1
    if [[ "$dataset" == lastfm ]]; then history=0.5; fi
    cd "$atnsf"
    for seed in 0 1 2; do
      receipt="$root/checkpoints/linux_native/ATNSF_${dataset}_seed$seed.done"
      if [[ -e "$receipt" ]]; then sha256sum -c "$receipt"; continue; fi
      run_log="$root/logs/ATNSF_TGN_${dataset}_seed${seed}_$timestamp.log"
      "$atn_python" -u "$root/scripts/run_linux_seeded.py" atnsf -d "$dataset" --data-path examples \
        --gpu 0 --epochs 100 --bsize 200 --seed "$seed" --train-history-ratio "$history" \
        --eval-history-ratio 0.5 --patience 20 --loss-type softmax --prefix "R6_seed$seed" |
        tee "$run_log"
      [[ "$(grep -Ec '^  test: AP:[01]\.[0-9]{4} AUC:[01]\.[0-9]{4}$' "$run_log")" = 1 ]] ||
        blocked "ATNSF did not produce one native test result for seed $seed."
      model="$PWD/models/tgn-async/R6_seed$seed-$dataset"
      artifacts=("$model.pt" "$run_log")
      # AtlasTGN registers memory as model buffers. The separate graph file is optional upstream.
      if [[ -e "$model-mem.pt" ]]; then artifacts+=("$model-mem.pt"); fi
      sha256sum "${artifacts[@]}" > "$receipt.tmp"
      mv "$receipt.tmp" "$receipt"
    done
    ;;
  run-curnm)
    verify_repo "$curnm" "$cur_rev"
    cur_python="${R6_CURNM_PYTHON:-$cur_python}"
    check_torch "$cur_python" "${R6_CURNM_EXPECTED_CUDA:-12.8}"
    check_cur_dgl
    data="${dataset^^}"
    candidates="$curnm/DATA/$data"
    [[ -s "$candidates/edges.csv" ]] || blocked "Stage the official TGL events: $candidates"
    if [[ "$data" != LASTFM && ! -s "$candidates/edge_features.pt" ]]; then
      blocked "Stage the official TGL edge features: $candidates"
    fi
    # TGL LastFM ships without feature tensors. The released CurNM loader owns its fallback.
    verify_tgl "$data" "$candidates"
    cd "$curnm"
    mkdir -p saved_models
    for seed in 0 1 2; do
      receipt="$root/checkpoints/linux_native/CurNM_${data}_seed$seed.done"
      if [[ -e "$receipt" ]]; then sha256sum -c "$receipt"; continue; fi
      run_log="$root/logs/CurNM_TGN_${data}_seed${seed}_$timestamp.log"
      start_marker="$root/logs/.CurNM_${data}_seed${seed}_$timestamp.start"
      touch "$start_marker"
      "$cur_python" -u "$root/scripts/run_linux_seeded.py" curnm --data "$data" --config config/TGN.yml \
        --model_name "TGN_R6_seed$seed" --train_neg CurNM --gpu 0 --seed "$seed" |
        tee "$run_log"
      mapfile -d '' model_files < <(find "$PWD/saved_models" -maxdepth 1 -type f -newer "$start_marker" \
        -name "${data}_CurNM_TGN_R6_seed${seed}_*.pth" -print0)
      (( ${#model_files[@]} )) || blocked "CurNM produced no new checkpoint for seed $seed."
      sha256sum "${model_files[@]}" "$run_log" > "$receipt.tmp"
      mv "$receipt.tmp" "$receipt"
    done
    ;;
  *)
    printf 'Usage: %s {probe|install-atnsf|install-curnm|run-atnsf|run-curnm} [dataset]\n' "$0"
    exit 2
    ;;
esac

