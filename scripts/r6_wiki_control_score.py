"""Unlock common test scoring only after all method/seed checkpoints are locked."""
import argparse
import json
from pathlib import Path

import numpy as np
import torch

from r6_wiki_control_contract import METHODS, SEEDS, Wikipedia, atomic_json, require, sha
from r6_wiki_control_samplers import StrictNeighbors
from r6_wiki_control_train import CONFIG, eval_range, reference


EXECUTABLE_ARMS = {"random", "static_degree", "fixed_50pct", "ens_linear", "atnsf", "curnm"}
GATES = {"activity_capacity", "activity_historical_gain"}


def entry(index, method, seed):
    return index["methods"][method][str(seed)]


def check_lock(plan, runs):
    require(plan["status"] == "REVIEWED_VALIDATION_LOCK", "Missing reviewed validation lock")
    require(set(plan["methods"]) == set(METHODS), "Incomplete method matrix")
    for m in METHODS:
        require(set(plan["methods"][m]) == {"0", "1", "2"}, f"Missing seeds: {m}")
        for s in SEEDS:
            row = entry(plan, m, s)
            chosen = row["source_method"]
            if m in GATES:
                require(chosen in {"random", "fixed_50pct"} and row["gate_receipt_sha256"] == plan["gate_receipt_sha256"],
                        f"Invalid gate binding: {m} seed {s}")
                require(row["checkpoint_sha256"] == entry(plan, chosen, s)["checkpoint_sha256"],
                        f"Mismatched source weights: {m} seed {s}")
            else:
                require(chosen == m and row["formal_fit_verified"], f"Invalid direct arm: {m} seed {s}")
            require(chosen in EXECUTABLE_ARMS, f"Unknown source method: {chosen}")
            path = runs / chosen / f"seed{s}" / "best.pt"
            require(path.is_file() and sha(path) == row["checkpoint_sha256"], f"Changed checkpoint: {path}")
    gate = runs / "frozen_gate_diagnosis.json"
    require(gate.is_file() and sha(gate) == plan["gate_receipt_sha256"], "Changed gate diagnosis")
    gates = json.loads(gate.read_text(encoding="utf-8"))
    require(gates["selection_uses_test"] is False, "Gate diagnosis used test")
    for m in GATES:
        for s in SEEDS:
            require(entry(plan, m, s)["source_method"] == gates[m],
                    f"Locked selection does not match validation-only gate: {m}")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("backbone", type=Path)
    p.add_argument("runs", type=Path)
    p.add_argument("lock", type=Path)
    p.add_argument("method", choices=sorted(EXECUTABLE_ARMS))
    p.add_argument("seed", type=int, choices=SEEDS)
    p.add_argument("--device", default="cuda:0")
    a = p.parse_args()
    require(torch.cuda.is_available(), "CUDA required for formal test scoring")
    lock = json.loads(a.lock.read_text(encoding="utf-8"))
    check_lock(lock, a.runs)
    path = a.runs / a.method / f"seed{a.seed}"
    require(not (path / "test_receipt.json").exists(), "This test was already sealed")
    checkpoint = path / "best.pt"
    device = torch.device(a.device)
    best = torch.load(checkpoint, map_location=device, weights_only=True)
    require(best["identity"]["method"] == a.method and best["identity"]["seed"] == a.seed
            and best["identity"]["config"] == CONFIG, "Test checkpoint has the wrong identity")
    data = Wikipedia(a.root)
    graph = StrictNeighbors(data)
    TGN = reference(a.backbone)
    model = TGN(graph, data.node, data.edge, device, n_layers=1, n_heads=2, dropout=.1, use_memory=True,
                message_function="identity", memory_dimension=data.node.shape[1],
                n_neighbors=CONFIG["neighbors"]).to(device)
    model.load_state_dict(best["model"])
    model.memory.restore_memory(best["train_end_memory"])
    eval_range(model, graph, data, "validation", reduced=False)
    q, rank, auc, elapsed = eval_range(model, graph, data, "test", reduced=False)
    torch.cuda.synchronize(device)
    tmp = path / "test_ranks.part"
    with tmp.open("wb") as handle:
        np.savez_compressed(handle, event_index=q, src=data.src[q], ranks=rank, auc=auc)
    final = path / "test_ranks.npz"
    tmp.replace(final)
    atomic_json(path / "test_receipt.json", {
        "status": "FORMAL_TEST_COMPLETE", "method": a.method, "seed": a.seed, "queries": len(q),
        "validation_lock_sha256": sha(a.lock), "checkpoint_sha256": sha(checkpoint),
        "ranks_sha256": sha(final), "test_seconds": elapsed,
    })


if __name__ == "__main__":
    main()
