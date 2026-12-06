"""LastFM input, fit, validation lock and scoring for the registered two-arm study."""
import argparse
import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import time

import numpy as np
import torch

from r6_wiki_control_contract import BACKBONE, K, SEEDS, Wikipedia, atomic_json, ranges, require, sha
from r6_wiki_control_samplers import Samplers, StrictNeighbors
from r6_wiki_control_train import CONFIG, SOURCE_FILES, eval_range, reference, seed_all, train
from verify_r6_candidates import verify


ARMS = ("static_degree", "fixed_50pct")
TRAIN_POSITIVES = 905172
SPLITS = [TRAIN_POSITIVES, 193965, 193966]
PROTOCOL_COMMIT = "0ea95f6078b49e69711b2b1b92a31b5ae1e2708d"
PINS = {
    "data/lastfm/ml_lastfm.csv": "220d935d5810ff597a9904aba4e01c45af853374dfbd14c098a6de4209180c3b",
    "data/lastfm/ml_lastfm.npy": "99e06b93e08bc8cbc723aa37d511f75e4f9c2d8b38747e28b04b5c9a7718b64a",
    "data/lastfm/ml_lastfm_node.npy": "b768cf09733a244e1474fc6f08334cc3374e40cbdc18f4464e1e2c3c21259a01",
    "protocol/r6_candidates/LastFM/all_positive_events.npz": "ae7ed620795d178941a0dba8e638ce77b132551ddeed0aaca8e5255b39f48318",
    "protocol/r6_candidates/LastFM/metadata.json": "ab215d845793ddce34cded207944ec75d5b2acf17922264bfdf013ecb43478e9",
    "protocol/r6_candidates/LastFM/validation_candidates.npz": "196a0076709289cacd2238109d4348463b61ac64aa319d126daca916bd16cf96",
    "protocol/r6_candidates/LastFM/test_candidates.npz": "833880f701867a5cc14926203075f3c97deb250c1a20d571e8657c8fc9c6d192",
}


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


class LastFM(Wikipedia):
    """Reuse the frozen common candidate loader with LastFM event and feature pins."""
    def __init__(self, root):
        for key, expected in PINS.items():
            require(sha(root / key) == expected, f"SHA-256 mismatch: {key}")
        self.candidates = root / "protocol/r6_candidates/LastFM"
        self.meta = read(self.candidates / "metadata.json")
        require(self.meta["split_counts"] == SPLITS, "Frozen split counts changed")
        with np.load(self.candidates / "all_positive_events.npz", allow_pickle=False) as data:
            self.src, self.dst, self.ts, self.split = (
                data[k] for k in ("src", "dst", "timestamp", "split"))
        self.train_end, self.val_end, self.test_end = np.cumsum(SPLITS)
        require(np.array_equal(self.split, np.repeat(np.arange(3), SPLITS)), "Event split moved")
        require(self.ts[0] == 0 and np.all(np.diff(self.ts) >= 0), "Expected ordered relative seconds")
        features = root / "data/lastfm"
        self.node = np.load(features / "ml_lastfm_node.npy", mmap_mode="r", allow_pickle=False)
        self.edge = np.load(features / "ml_lastfm.npy", mmap_mode="r", allow_pickle=False)
        require(self.edge.shape[0] == len(self.ts) + 1
                and self.node.shape[0] > max(self.src.max(), self.dst.max()),
                "Frozen IDs exceed features")
        require(not self.node[0].any() and not self.edge[0].any(), "Padding row changed")
        with (features / "ml_lastfm.csv").open(encoding="utf-8", newline="") as stream:
            n = 0
            for n, row in enumerate(csv.DictReader(stream), 1):
                require(n <= len(self.ts) and
                        (int(row["u"]), int(row["i"]), float(row["ts"]), int(row["idx"]))
                        == (self.src[n - 1], self.dst[n - 1], self.ts[n - 1], n),
                        f"Event-to-feature mismatch at row {n}")
        require(n == len(self.ts), "CSV truncated")


def scope(root, scripts, preflight):
    return {"dataset": "LastFM", "backbone": BACKBONE, "config": CONFIG, "pins": PINS,
            "preregistration_commit": PROTOCOL_COMMIT, "preflight_sha256": sha(preflight),
            "scripts": {p: sha(scripts / p) for p in SOURCE_FILES},
            "adapter_sha256": sha(Path(__file__))}


def coverage(preflight):
    rec = read(preflight)
    middle = rec["counts"]["mid"]
    require(rec["dataset"] == "LastFM" and rec["status"] == "ADEQUACY_SCREEN_PASS"
            and rec["stage"] == "preflight" and rec["outcome_scores_read"] is False
            and rec["cutoffs"] == [0.6132838414745158, 1.601321772257461]
            and rec["candidate_sha256"] == PINS["protocol/r6_candidates/LastFM/validation_candidates.npz"]
            and rec["events_sha256"] == PINS["protocol/r6_candidates/LastFM/all_positive_events.npz"]
            and middle["queries"] >= 300 and middle["sources"] >= 200, "Preflight mismatch")


def input_contract(args, data, identity):
    audit = verify(data.candidates)
    batches = list(ranges(data.ts, 0, data.train_end, CONFIG["batch"]))
    require(sum(b.stop - b.start for b in batches) == TRAIN_POSITIVES
            and all(data.ts[b.stop - 1] < data.ts[b.stop] for b in batches), "Invalid training batches")
    end = np.searchsorted(data.ts, 604800., side="left")
    visible = np.unique(data.dst[:end]).size
    require(end < data.train_end and visible >= 4, "Insufficient pre-calibration target history")
    scale = Samplers(data, 0, 0, "fixed_50pct", CONFIG["epochs"]).scale
    require(np.isfinite(scale).all() and (scale >= .1).all(), "Invalid activity calibration")
    reference(args.backbone)
    atomic_json(args.contract, {"status": "INPUT_CONTRACT_PASS", "scope": identity,
                 "first_seven_days": {"events": int(end), "visible_targets": int(visible),
                                      "scale": scale.tolist(), "floor": 0.1},
                 "train_batches": len(batches), "max_batch": max(b.stop-b.start for b in batches),
                 "train_negatives": K, "candidate_verification": audit, "scores_read": False})


def checked_runs(runs, run_scope):
    methods = {}
    budget = None
    for arm in ARMS:
        methods[arm] = {}
        for seed in SEEDS:
            path = runs / arm / f"seed{seed}"
            receipt = path / "fit_receipt.json"
            fit = read(receipt)
            info, epochs = fit["identity"], fit["epochs"]
            require(fit["status"] == "FIT_AND_VALIDATION_COMPLETE" and info["method"] == arm
                    and info["seed"] == seed and info["scope"] == run_scope and info["config"] == CONFIG
                    and 0 <= fit["best_epoch"] < len(epochs) <= CONFIG["epochs"], f"Invalid fit {arm}/{seed}")
            for index, epoch in enumerate(epochs):
                slots = epoch["loss_negative_slots"]
                if budget is None:
                    budget = slots
                require(epoch["epoch"] == index and epoch["positive_count"] == TRAIN_POSITIVES
                        and slots == budget, f"Epoch/budget mismatch {arm}/{seed}/{index}")
            require(sha(path / "best.pt") == fit["checkpoint_sha256"]
                    and sha(path / "validation_ranks.npz") == fit["validation_rank_sha256"],
                    f"Unsealed checkpoint or validation artifact {arm}/{seed}")
            methods[arm][str(seed)] = {
                "source_method": arm, "formal_fit_verified": True, "epochs": len(epochs),
                "checkpoint_sha256": fit["checkpoint_sha256"], "fit_receipt_sha256": sha(receipt),
                "validation_rank_sha256": fit["validation_rank_sha256"],
            }
    return methods, budget


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("contract", "pilot", "fit", "lock", "score"))
    parser.add_argument("root", type=Path)
    parser.add_argument("backbone", type=Path)
    parser.add_argument("runs", type=Path)
    parser.add_argument("--preflight", type=Path, required=True)
    parser.add_argument("--contract", type=Path, required=True)
    parser.add_argument("--method", choices=ARMS)
    parser.add_argument("--seed", type=int, choices=SEEDS)
    args = parser.parse_args()
    import r6_wiki_control_train
    scripts = Path(r6_wiki_control_train.__file__).parent
    coverage(args.preflight)
    identity = scope(args.root, scripts, args.preflight)
    if args.command == "contract":
        require(not args.contract.exists(), "Contract already exists")
        input_contract(args, LastFM(args.root), identity)
        return
    contract = read(args.contract)
    require(contract["status"] == "INPUT_CONTRACT_PASS" and contract["scope"] == identity,
            "Input contract changed")
    identity["input_contract_sha256"] = sha(args.contract)
    lock = args.runs / "lastfm_validation_lock.json"
    if args.command == "lock":
        require(not lock.exists(), "LastFM validation lock already exists")
        methods, budget = checked_runs(args.runs, identity)
        atomic_json(lock, {"status": "REVIEWED_VALIDATION_LOCK", "scope": "LastFM",
                    "registered_utc": datetime.now(timezone.utc).isoformat(),
                    "selection_uses_test": False, "method_seed_choices": 6,
                    "loss_negative_slots_per_epoch": budget, "run_scope": identity, "methods": methods})
        return
    require(args.method is not None and args.seed is not None and torch.cuda.is_available(),
            "Select a registered arm/seed and CUDA GPU")
    is_pilot = args.command == "pilot"
    path = args.runs / args.method / f"seed{args.seed}"
    if is_pilot:
        path = args.runs / "pilot" / args.method / f"seed{args.seed}"
        require(not path.exists(), "Pilot already exists")
    if args.command in ("fit", "pilot"):
        require(not lock.exists() and not (path / "fit_receipt.json").exists(), "Fit already sealed")
    else:
        plan = read(lock)
        methods, budget = checked_runs(args.runs, identity)
        require(plan["status"] == "REVIEWED_VALIDATION_LOCK" and plan["run_scope"] == identity
                and plan["selection_uses_test"] is False and plan["methods"] == methods
                and plan["loss_negative_slots_per_epoch"] == budget, "Invalid LastFM validation lock")
        require(not (path / "test_receipt.json").exists(), "Official test already sealed")
    started = time.perf_counter()
    device = torch.device("cuda:0")
    seed_all(args.seed)
    data = LastFM(args.root)
    graph = StrictNeighbors(data)
    TGN = reference(args.backbone)
    model = TGN(graph, data.node, data.edge, device, n_layers=1, n_heads=2, dropout=.1, use_memory=True,
                message_function="identity", memory_dimension=data.node.shape[1],
                n_neighbors=CONFIG["neighbors"]).to(device)
    if args.command in ("fit", "pilot"):
        if args.method == "fixed_50pct":
            scale = Samplers(data, args.seed, 0, args.method, CONFIG["epochs"]).scale
            require(np.array_equal(scale, contract["first_seven_days"]["scale"]), "Calibration mismatch")
        path.mkdir(parents=True, exist_ok=True)
        info = {"scope": identity, "seed": args.seed, "method": args.method,
                "backbone": BACKBONE, "config": CONFIG,
                "environment": {"torch": str(torch.__version__), "cuda": torch.version.cuda,
                                "gpu": torch.cuda.get_device_name(device)}}
        result = train(model, graph, data, path, args.method, args.seed, info, 20 if is_pilot else None)
        if is_pilot:
            # Replay full validation from the partial pilot state to exercise the common scorer.
            # The pilot has a separate path and is ineligible for selection.
            q, _, _, val_s = eval_range(model, graph, data, "validation", reduced=False)
            result.update(validation_queries=len(q), validation_seconds=val_s, identity=info,
                          elapsed_seconds=time.perf_counter()-started)
            atomic_json(path / "pilot.json", result)
            print(json.dumps(result), flush=True)
        return
    checkpoint = path / "best.pt"
    best = torch.load(checkpoint, map_location=device, weights_only=True)
    require(best["identity"] == read(path / "fit_receipt.json")["identity"],
            "Checkpoint identity differs from fit receipt")
    model.load_state_dict(best["model"])
    model.memory.restore_memory(best["train_end_memory"])
    eval_range(model, graph, data, "validation", reduced=False)
    q, rank, auc, elapsed = eval_range(model, graph, data, "test", reduced=False)
    torch.cuda.synchronize(device)
    tmp, final = path / "test_ranks.part", path / "test_ranks.npz"
    with tmp.open("wb") as stream:
        np.savez_compressed(stream, event_index=q, src=data.src[q], ranks=rank, auc=auc)
    tmp.replace(final)
    atomic_json(path / "test_receipt.json", {
        "status": "FORMAL_TEST_COMPLETE", "method": args.method, "seed": args.seed, "queries": len(q),
        "validation_lock_sha256": sha(lock), "checkpoint_sha256": sha(checkpoint),
        "ranks_sha256": sha(final), "test_seconds": elapsed})


if __name__ == "__main__":
    main()
