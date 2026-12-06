"""Report the Wikipedia matrix from sealed scores, preserving every method and seed."""
import argparse
import csv
import json
from pathlib import Path

import numpy as np

from collect_r6 import holm, source_bootstrap
from r6_wiki_control_contract import METHODS, SEEDS, Wikipedia, atomic_json, require, sha
from r6_wiki_control_score import check_lock, entry


def save_csv(path, rows):
    tmp = path.with_suffix(".part")
    with tmp.open("w", newline="", encoding="utf-8") as out:
        writer = csv.DictWriter(out, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    tmp.replace(path)


def analyze(root, runs, lock_path, output):
    lock = json.loads(lock_path.read_text(encoding="utf-8"))
    check_lock(lock, runs)
    data = Wikipedia(root)
    ids, _ = data.candidates_for("test")
    source = data.src[ids]
    lock_sha = sha(lock_path)
    rows, cache, rr = [], {}, {}
    for method in METHODS:
        for seed in SEEDS:
            locked = entry(lock, method, seed)
            name = locked["source_method"]
            key = (name, seed)
            if key not in cache:
                directory = runs / name / f"seed{seed}"
                receipt = json.loads((directory / "test_receipt.json").read_text(encoding="utf-8"))
                file = directory / "test_ranks.npz"
                require(receipt["status"] == "FORMAL_TEST_COMPLETE" and receipt["seed"] == seed
                        and receipt["method"] == name and receipt["validation_lock_sha256"] == lock_sha
                        and receipt["checkpoint_sha256"] == locked["checkpoint_sha256"]
                        and sha(file) == receipt["ranks_sha256"], f"Invalid scoring receipt: {key}")
                with np.load(file, allow_pickle=False) as saved:
                    require(np.array_equal(ids, saved["event_index"]) and np.array_equal(source, saved["src"]),
                            f"Unpaired queries: {key}")
                    ranks = saved["ranks"]
                    require(ranks.shape == (len(ids), 2) and np.all((ranks >= 1) & (ranks <= 101)),
                            f"Invalid ranks: {key}")
                cache[key] = (ranks, receipt)
            ranks, receipt = cache[key]
            rr[method, seed] = 1 / ranks
            for j, candidate in enumerate(("ordinary", "difficult")):
                rank = ranks[:, j]
                rows.append({"track": "r6_wikipedia_controlled", "dataset": "Wikipedia", "method": method,
                             "seed": seed, "candidate": candidate, "queries": len(ids), "mrr": (1 / rank).mean(),
                             "hits_1": (rank <= 1).mean(), "hits_3": (rank <= 3).mean(), "hits_10": (rank <= 10).mean(),
                             "source_method": name, "model_sha256": receipt["checkpoint_sha256"],
                             "ranks_sha256": receipt["ranks_sha256"], "status": "PASS"})
    focal = "fixed_50pct"
    controls = ("random", "static_degree", "ens_linear", "curnm", "atnsf")
    pairs = []
    for base in controls:
        for j, candidate in enumerate(("ordinary", "difficult")):
            diff = np.stack([(rr[focal, s] - rr[base, s])[:, j] for s in SEEDS]).mean(axis=0)
            pairs.append({"method": focal, "contrast": f"{focal} - {base}", "candidate": candidate,
                          **source_bootstrap(diff, source)})
    holm(pairs)
    base = np.stack([rr["random", s] for s in SEEDS]).mean(axis=(0, 1))
    focal_mrr = np.stack([rr[focal, s] for s in SEEDS]).mean(axis=(0, 1))
    hard = float(focal_mrr[1] - base[1])
    relative = float(focal_mrr[0] / base[0] - 1)
    passes = hard >= .005 and relative >= -.02
    diagnostic = json.loads((runs / "frozen_gate_diagnosis.json").read_text(encoding="utf-8"))
    decisions = {}
    for gate in ("activity_capacity", "activity_historical_gain"):
        flag = diagnostic[gate] == focal
        decisions[gate] = {
            "eligible_phases": 1, "coverage": int(flag),
            "accuracy": int(flag == passes), "precision": int(passes) if flag else None,
            "recall": int(flag) if passes else None, "chosen_arm": diagnostic[gate],
        }
    output.mkdir(parents=True, exist_ok=True)
    save_csv(output / "wikipedia_test_metrics.csv", rows)
    save_csv(output / "wikipedia_paired_statistics.csv", pairs)
    atomic_json(output / "wikipedia_frozen_outcome.json", {
        "status": "ALL_WIKIPEDIA_CONTROLLED_RESULTS_VERIFIED", "method_seed_results": 24,
        "validation_lock_sha256": lock_sha, "test_difficult_mrr_gain": hard,
        "test_ordinary_mrr_relative": relative, "frozen_fixed_mix_success": bool(passes),
        "gate_diagnosis_sha256": lock["gate_receipt_sha256"], "gate_outcomes": decisions,
        "interpretation": "Phase-level operating characteristics are descriptive for one shared R6 phase.",
    })


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("runs", type=Path)
    p.add_argument("lock", type=Path)
    p.add_argument("output", type=Path)
    a = p.parse_args()
    analyze(a.root, a.runs, a.lock, a.output)


if __name__ == "__main__":
    main()
