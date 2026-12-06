"""Read-only pre-fit verification of the frozen R6 input, old lock, and rank receipts."""
import argparse
from pathlib import Path
from types import SimpleNamespace
import json
import compare_rpns as rp

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--dataset", choices=rp.COUNTS, required=True)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--backbone", type=Path, required=True)
    p.add_argument("--old-runs", type=Path, required=True)
    p.add_argument("--old-lock", type=Path, required=True)
    a = p.parse_args()
    eng, _, _, data = rp.load_engine(a)
    old = rp.validate_existing(a)
    out = {
        "status": "FROZEN_INPUT_AND_OLD_LOCK_PASS",
        "dataset": a.dataset,
        "train_events": int(data.train_end),
        "validation_queries": int(len(data.candidates_for("validation")[0])),
        "test_queries": int(len(data.candidates_for("test")[0])),
        "old_lock_sha256": rp.sha(a.old_lock),
        "frozen_engine": rp.SOURCE_HASHES,
        "old_ranks_sha256": rp.OLD_RANKS[a.dataset],
        "old_checkpoints_sha256": {
            method: {str(seed): old["methods"][method][str(seed)]["checkpoint_sha256"]
                     for seed in rp.SEEDS}
            for method in rp.OLD_RANKS[a.dataset]
        },
        "test_scores_computed": False,
        "old_models_rescored": False,
    }
    print(json.dumps(out, indent=2, allow_nan=False))

if __name__ == "__main__":
    main()
