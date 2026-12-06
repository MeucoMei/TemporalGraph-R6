"""Wikipedia input contract and fixed-timestamp batches for the controlled R6 track."""
import argparse
import csv
import hashlib
import json
from pathlib import Path

import numpy as np

from verify_r6_candidates import verify


METHODS = ("random", "static_degree", "ens_linear", "curnm", "atnsf",
           "fixed_50pct", "activity_capacity", "activity_historical_gain")
SEEDS = (0, 1, 2)
K = 8
BACKBONE = "d55bbe678acabb9fc3879c408fd1f2e15919667c"
PINS = {
    "protocol/r6_candidates/Wikipedia/all_positive_events.npz": "316beed120ff17518c07cc511504b700ba863b4e7e123829d8ce20e253c8d618",
    "protocol/r6_candidates/Wikipedia/metadata.json": "3be02f6422790753c99ce4e7406d787e9842234c59a78aa01c7a1717aee36c95",
    "data/wikipedia/ml_wikipedia.csv": "291b44d59abe3d28c744ba6ae74d246699dc5fee334028d8140a28a13103eecf",
    "data/wikipedia/ml_wikipedia.npy": "cb36f4746e148e63a5754152046f40f7deb256143cd1a0058e26f799f71962e1",
    "data/wikipedia/ml_wikipedia_node.npy": "e44f2ee337c69ab3e00ea7e0f73b6343ac69d202d2ca3def097989559eee006d",
}


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def atomic_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".part")
    tmp.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    tmp.replace(path)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def ranges(ts, first, last, size):
    """Never split a timestamp across model-memory or optimizer updates."""
    while first < last:
        stop = min(first + size, last)
        if stop < last:
            stop = int(np.searchsorted(ts, ts[stop - 1], side="right"))
        yield slice(first, stop)
        first = stop


class Wikipedia:
    def __init__(self, root):
        for key, expected in PINS.items():
            require(sha(root / key) == expected, f"SHA-256 mismatch: {key}")
        self.candidates = root / "protocol/r6_candidates/Wikipedia"
        self.meta = json.loads((self.candidates / "metadata.json").read_text(encoding="utf-8"))
        p = root / "data/wikipedia"
        with np.load(self.candidates / "all_positive_events.npz", allow_pickle=False) as record:
            self.src = record["src"]
            self.dst = record["dst"]
            self.ts = record["timestamp"]
            self.split = record["split"]
        self.train_end, self.val_end, self.test_end = np.cumsum(self.meta["split_counts"])
        require(np.array_equal(self.split, np.repeat(np.arange(3), self.meta["split_counts"])),
                "Event split moved")
        self.node = np.load(p / "ml_wikipedia_node.npy", mmap_mode="r", allow_pickle=False)
        self.edge = np.load(p / "ml_wikipedia.npy", mmap_mode="r", allow_pickle=False)
        require(self.edge.shape[0] == len(self.ts) + 1 and self.node.shape[0] > max(self.src.max(), self.dst.max()),
                "Feature arrays do not cover all frozen IDs")
        require(not self.node[0].any() and not self.edge[0].any(), "Index zero is reserved for padding")
        with (p / "ml_wikipedia.csv").open("r", encoding="utf-8", newline="") as stream:
            n = 0
            for n, row in enumerate(csv.DictReader(stream), start=1):
                if n > len(self.ts) or (int(row["u"]), int(row["i"]), float(row["ts"]), int(row["idx"])) != (
                        self.src[n - 1], self.dst[n - 1], self.ts[n - 1], n):
                    raise ValueError(f"Event-to-feature identity mismatch at row {n}")
            require(n == len(self.ts), "CSV truncated")

    def candidates_for(self, split):
        path = self.candidates / f"{split}_candidates.npz"
        expect = self.meta["candidate_summary"][split]
        require(sha(path) == expect["sha256"], f"Frozen candidates changed: {split}")
        with np.load(path, allow_pickle=False) as data:
            query = data["event_index"]
            require(len(query) == len(np.unique(query)) == expect["eligible_queries"]
                    and np.all(np.diff(self.ts[query]) >= 0),
                    f"Invalid query order or count: {split}")
            for key, value in (("src", self.src), ("dst", self.dst), ("timestamp", self.ts)):
                require(np.array_equal(value[query], data[key]), f"Candidate {key} mismatch: {split}")
            return query, np.stack((data["ordinary"], data["difficult"]), axis=1)


def gate_choices(demand, auc_full, auc_reduced, diag_random, diag_mixed):
    """Use validation-only aggregates. The two policies select an existing fitted arm."""
    ordinary_random, hard_random = diag_random
    ordinary_mixed, hard_mixed = diag_mixed
    require(ordinary_random > 0, "Undefined relative ordinary MRR change")
    capacity = auc_full - auc_reduced
    hard_gain = hard_mixed - hard_random
    ordinary_relative = ordinary_mixed / ordinary_random - 1
    return {
        "D": demand, "M": capacity, "difficult_mrr_gain": hard_gain,
        "ordinary_relative": ordinary_relative,
        "activity_capacity": "fixed_50pct" if demand >= .05 and capacity >= .005 else "random",
        "activity_historical_gain": "fixed_50pct" if demand >= .05 and hard_gain >= .005
        and ordinary_relative >= -.02 else "random",
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("--receipt", type=Path, required=True)
    args = p.parse_args()
    data = Wikipedia(args.root)
    audit = verify(data.candidates)
    batches = list(ranges(data.ts, 0, data.train_end, 200))
    require(sum(b.stop - b.start for b in batches) == data.train_end, "Missing training positives")
    require(all(data.ts[b.stop - 1] < data.ts[b.stop] for b in batches), "Split timestamp")
    result = {
        "status": "INPUT_CONTRACT_PASS",
        "backbone_commit": BACKBONE,
        "methods": METHODS, "seeds": SEEDS, "train_negatives": K,
        "train_batches": len(batches), "max_batch": max(b.stop - b.start for b in batches),
        "inputs": PINS, "candidate_verification": audit,
        "scores_read": False,
    }
    atomic_json(args.receipt, result)
    print(json.dumps(result))


if __name__ == "__main__":
    main()
