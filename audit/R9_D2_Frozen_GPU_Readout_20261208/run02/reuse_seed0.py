#!/usr/bin/env python3
"""Verify and server-side copy the sealed run01 Wikipedia seed0 export."""
import argparse
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, "/kit")
from common import gate, validate_export, export_paths

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--r9-results", type=Path, required=True)
    p.add_argument("--run01", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    gate_sha = gate(a.r9_results)
    source = validate_export(a.run01, "Wikipedia", 0, gate_sha)
    src = export_paths(a.run01, "Wikipedia", 0)
    dst = export_paths(a.out, "Wikipedia", 0)
    if dst.exists():
        raise RuntimeError("run02 seed0 destination already exists")
    dst.mkdir(parents=True)
    names = ("environment.json", "parity.json", "export_receipt.json", "validation_logits_PRIVATE.npz")
    for name in names:
        item = src / name
        if item.is_symlink() or not item.is_file():
            raise RuntimeError("run01 export file missing or symlink: " + name)
        shutil.copyfile(item, dst / name)
    copied = validate_export(a.out, "Wikipedia", 0, gate_sha)
    if source != copied:
        raise RuntimeError("run01/run02 seed0 receipt or payload hashes differ")
    print(json.dumps({
        "status": "RUN01_WIKIPEDIA_SEED0_VERIFIED_AND_REUSED",
        "source_receipt_sha256": source["receipt_sha256"],
        "copied_receipt_sha256": copied["receipt_sha256"],
        "private_logits_sha256": copied["logits_sha256"],
        "parity_sha256": copied["parity_sha256"],
        "files_copied": list(names),
        "logits_content_emitted": False,
        "test_scores_read": False
    }, sort_keys=True))

if __name__ == "__main__":
    main()

