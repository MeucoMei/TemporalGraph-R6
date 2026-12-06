"""Compute pre-test demand and bind the frozen two gate policies to trained models."""
import argparse
import json
from pathlib import Path

import numpy as np

from freeze_r4_candidates import EventHistory
from r6_wiki_control_contract import SEEDS, Wikipedia, atomic_json, gate_choices, require, sha


def estimate_demand(root, output):
    data = Wikipedia(root)
    _, src = np.unique(data.src[:data.train_end], return_inverse=True)
    _, dst = np.unique(data.dst[:data.train_end], return_inverse=True)
    # Use only the first partition; the reference date and fallback use the frozen train boundary.
    graph = EventHistory(np.column_stack((src, dst, data.ts[:data.train_end])))
    graph.reference_time = 7.0
    visible = np.flatnonzero(graph.first_dst < graph.reference_time)
    require(len(visible) >= 100 and graph.time[-1] > 7, "Frozen Wikipedia reference is unavailable")
    graph.activity_scale = np.maximum(.1, graph.activity(graph.reference_time, visible).std(axis=0))
    keep = np.flatnonzero((graph.query_time >= graph.reference_time)
                          & (graph.first_src[graph.query_src] < graph.query_time)
                          & (graph.first_dst[graph.query_dst] < graph.query_time))
    frozen = graph.build(keep, np.random.default_rng(81379), training=True)
    idx = frozen["queries"][:, 0].astype(np.int64)
    require(len(idx) > 0 and np.all(idx < data.train_end), "Demand crossed training boundary")
    samples = output.with_suffix(".npz")
    samples.parent.mkdir(parents=True, exist_ok=True)
    tmp = samples.with_suffix(".part")
    with tmp.open("wb") as stream:
        np.savez_compressed(stream, event_index=idx, d_by_query=frozen["d_by_query"])
    tmp.replace(samples)
    receipt = {"status": "TRAIN_ONLY_D_VERIFIED", "D": float(frozen["d_by_query"].mean()),
               "queries": len(idx), "eligible_before_small_pool_exclusion": len(keep), "seed": 81379,
               "training_event_count": int(data.train_end), "sample_sha256": sha(samples),
               "d_definition": "R4 mean one-day activity percentile against ordinary minus matched candidates"}
    atomic_json(output, receipt)
    print(json.dumps(receipt))


def diagnosis(root, runs, demand_path):
    data = Wikipedia(root)
    query, _ = data.candidates_for("validation")
    cutoff = data.ts[query[len(query) // 2]]
    late = data.ts[query] >= cutoff
    demand = json.loads(demand_path.read_text(encoding="utf-8"))
    require(demand["status"] == "TRAIN_ONLY_D_VERIFIED" and demand["training_event_count"] == data.train_end
            and demand["sample_sha256"] == sha(demand_path.with_suffix(".npz")), "Unverified D")
    calculations, evidence = {}, {}
    for method in ("random", "fixed_50pct", "random_reduced"):
        rows = []
        for seed in SEEDS:
            path = runs / method / f"seed{seed}"
            receipt = json.loads((path / "fit_receipt.json").read_text(encoding="utf-8"))
            require(receipt["status"] == ("MATCHED_REDUCED_DIAGNOSTIC_COMPLETE" if method == "random_reduced"
                                         else "FIT_AND_VALIDATION_COMPLETE"), f"Wrong receipt: {path}")
            rank_file = path / "validation_ranks.npz"
            require(sha(rank_file) == receipt["validation_rank_sha256"], f"Validation ranks changed: {path}")
            require(sha(path / "best.pt") == receipt["checkpoint_sha256"], f"Model changed: {path}")
            if method == "random_reduced":
                orig = evidence[f"random/{seed}"]
                require(receipt["matched_random_sha256"] == orig["checkpoint_sha256"]
                        and receipt["matched_epoch"] == orig["best_epoch"], f"Unpaired reduced fit: {seed}")
            with np.load(rank_file, allow_pickle=False) as arrays:
                require(np.array_equal(arrays["event_index"], query), "Changed validation event identities")
                ranks, auc = arrays["ranks"][late], arrays["auc"][late]
                require(ranks.shape == auc.shape and ranks.shape == (int(late.sum()), 2)
                        and np.all((ranks >= 1) & (ranks <= 101)) and np.all((auc >= 0) & (auc <= 1)),
                        "Unverified rank or AUC")
                rows.append([(1 / ranks).mean(axis=0), auc.mean(axis=0)])
            evidence[f"{method}/{seed}"] = {k: receipt[k] for k in ("checkpoint_sha256", "validation_rank_sha256",
                                            "best_epoch" if method != "random_reduced" else "matched_epoch")}
        calculations[method] = np.asarray(rows).mean(axis=0).tolist()
    features = gate_choices(
        demand["D"], calculations["random"][1][1], calculations["random_reduced"][1][1],
        calculations["random"][0], calculations["fixed_50pct"][0])
    atomic_json(runs / "frozen_gate_diagnosis.json", {
        "status": "VALIDATION_GATE_COMPLETE", "selection_uses_test": False,
        "demand_receipt_sha256": sha(demand_path), "diagnosis_start": float(cutoff),
        "diagnosis_queries": int(late.sum()), "checkpoint_sources": evidence, **features,
    })


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    options = p.add_subparsers(dest="action", required=True)
    options.add_parser("demand").add_argument("output", type=Path)
    gate = options.add_parser("gate")
    gate.add_argument("runs", type=Path)
    gate.add_argument("demand", type=Path)
    a = p.parse_args()
    if a.action == "demand":
        estimate_demand(a.root, a.output)
    else:
        diagnosis(a.root, a.runs, a.demand)


if __name__ == "__main__":
    main()
