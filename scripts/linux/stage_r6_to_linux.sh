#!/usr/bin/env bash
# Stage the verified TGL artifacts and frozen Linux sources without moving Windows runs.
set -euo pipefail

if (( $# != 2 )); then
  printf 'Usage: %s SOURCE_R6_ROOT NEW_LINUX_R6_ROOT\n' "$0" >&2
  exit 2
fi
source_root="$(realpath -e "$1")"
target_root="$(realpath -m "$2")"
case "$target_root/" in
  "$source_root/"*) printf 'Choose a Linux workspace outside the original R6 run.\n' >&2; exit 2 ;;
esac

mkdir -p "$target_root/scripts" "$target_root/official" "$target_root/environment"

stage_data() {
  local name="$1"
  shift
  local source="$source_root/data/tgl/$name" destination="$target_root/data/tgl/$name"
  mkdir -p "$destination"
  for filename in "$@" SHA256SUMS; do
    if [[ ! -e "$destination/$filename" ]]; then
      cp --reflink=auto -- "$source/$filename" "$destination/$filename"
    fi
  done
  (cd "$destination" && sha256sum -c SHA256SUMS) |
    tee "$target_root/environment/tgl_${name,,}_sha256_verification.txt"
}

stage_data WIKI edges.csv edge_features.pt ext_full.npz
if [[ -s "$source_root/data/tgl/REDDIT/SHA256SUMS" ]]; then
  stage_data REDDIT edges.csv edge_features.pt ext_full.npz
fi
if [[ -s "$source_root/data/tgl/LASTFM/SHA256SUMS" ]]; then
  stage_data LASTFM edges.csv ext_full.npz
fi

copy_repo() {
  local name="$1" remote="$2" revision="$3"
  local source="$source_root/official/$name" destination="$target_root/official/$name"
  [[ "$(git -C "$source" rev-parse HEAD)" == "$revision" ]]
  if [[ ! -d "$destination/.git" ]]; then
    git clone --no-hardlinks "$source" "$destination"
    git -C "$destination" remote set-url origin "$remote"
    git -C "$destination" checkout --detach "$revision"
  fi
  [[ "$(git -C "$destination" rev-parse HEAD)" == "$revision" ]]
}
copy_repo CurNM https://github.com/zziyue83/CurNM.git 496afdc1103c95c0d14f85850cf761b9c05498c9
copy_repo ATNSF https://github.com/yongqiu-star/ATNSF.git 4420ff463edbffa0640812574fa917c13195101c

mkdir -p "$target_root/official/CurNM/DATA" "$target_root/official/ATNSF/examples/data"
for name in WIKI REDDIT LASTFM; do
  data="$target_root/data/tgl/$name"
  [[ -s "$data/SHA256SUMS" ]] || continue
  for link in "$target_root/official/CurNM/DATA/$name" "$target_root/official/ATNSF/examples/data/${name,,}"; do
    if [[ ! -e "$link" ]]; then ln -s "$data" "$link"; fi
    [[ "$(realpath -e "$link")" == "$data" ]]
  done
done
for filename in run_linux_gpu_legacy_baselines.sh prepare_linux_environments.sh run_linux_seeded.py; do
  if [[ ! -e "$target_root/scripts/$filename" ]]; then
    cp -- "$source_root/scripts/$filename" "$target_root/scripts/$filename"
  fi
  if [[ "$filename" == *.sh ]]; then
    bash -n "$target_root/scripts/$filename"
  fi
done
printf 'PASS: pinned Linux sources and TGL data are staged under %s\n' "$target_root"

