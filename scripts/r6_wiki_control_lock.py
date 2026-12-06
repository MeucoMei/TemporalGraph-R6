"""Lock the complete Wikipedia method matrix from validation artifacts only."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path

from r6_wiki_control_contract import BACKBONE, METHODS, SEEDS, atomic_json, require, sha
from r6_wiki_control_train import CONFIG


GATES = {"activity_capacity", "activity_historical_gain"}
TRAIN_POSITIVES = 110232


def build_lock(runs, destination):
    require(not destination.exists(), "Validation lock already exists")
    diag_path = runs / "frozen_gate_diagnosis.json"
    diag = json.loads(diag_path.read_text(encoding="utf-8"))
    require(diag["status"] == "VALIDATION_GATE_COMPLETE" and diag["selection_uses_test"] is False,
            "The gate decision is not frozen from validation data")
    starts, budget = {}, None
    for method in METHODS:
        if method in GATES:
            continue
        starts[method] = {}
        for seed in SEEDS:
            p = runs / method / f"seed{seed}"
            rec_file = p / "fit_receipt.json"
            rec = json.loads(rec_file.read_text(encoding="utf-8"))
            info = rec["identity"]
            require(rec["status"] == "FIT_AND_VALIDATION_COMPLETE" and info["seed"] == seed and
                    info["method"] == method and info["config"] == CONFIG and info["backbone"] == BACKBONE,
                    f"Inconsistent controlled fit: {method}/{seed}")
            if method == "curnm":
                require(info["training_track"] == "controlled_sampling_adaptation" and
                        all("selector_proposals" in e for e in rec["epochs"]),
                        "Missing CurNM auxiliary-selector or proposal accounting")
            epochs = rec["epochs"]
            require(len(epochs) >= 1 and 0 <= rec["best_epoch"] < len(epochs), "Invalid selection checkpoint")
            for i, e in enumerate(epochs):
                require(e["epoch"] == i and e["positive_count"] == TRAIN_POSITIVES, f"Wrong event count {method}/{seed}")
                if budget is None:
                    budget = e["loss_negative_slots"]
                require(e["loss_negative_slots"] == budget, f"Loss budget differs: {method}/{seed}/{i}")
            require(sha(p / "best.pt") == rec["checkpoint_sha256"], "Wrong checkpoint hash")
            require(sha(p / "validation_ranks.npz") == rec["validation_rank_sha256"], "Wrong validation-rank hash")
            starts[method][str(seed)] = {"formal_fit_verified": True, "source_method": method,
                                        "checkpoint_sha256": rec["checkpoint_sha256"],
                                        "fit_receipt_sha256": sha(rec_file), "epochs": len(epochs)}
    diag_sha = sha(diag_path)
    for gate in GATES:
        method = diag[gate]
        require(method in ("random", "fixed_50pct"), "Invalid gate source")
        starts[gate] = {}
        for seed in SEEDS:
            real = starts[method][str(seed)]
            require(diag["checkpoint_sources"][f"{method}/{seed}"]["checkpoint_sha256"] == real["checkpoint_sha256"],
                    f"Gate was learned using different weights: {gate}/{seed}")
            starts[gate][str(seed)] = {**real, "formal_fit_verified": False,
                                      "gate_receipt_sha256": diag_sha}
    atomic_json(destination, {"status": "REVIEWED_VALIDATION_LOCK", "scope": "Wikipedia",
                "registered_utc": datetime.now(timezone.utc).isoformat(), "method_seed_choices": 24,
                "loss_negative_slots_per_epoch": budget, "gate_receipt_sha256": diag_sha, "methods": starts})


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("runs", type=Path)
    p.add_argument("output", type=Path)
    a = p.parse_args()
    build_lock(a.runs, a.output)


if __name__ == "__main__":
    main()
