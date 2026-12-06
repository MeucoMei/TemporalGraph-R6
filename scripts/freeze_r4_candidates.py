"""Freeze strict R4 D1 candidate lists and measure training-only D."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd


def load_events(path):
    if path.suffix == ".npy":
        return np.load(path)
    if path.name == "u.data":
        csv = pd.read_csv(path, sep="\t", header=None, usecols=[0, 1, 3], names=["u", "i", "ts"])
    else:
        csv = pd.read_csv(path)
    src, dst, ts = ("src", "dst", "time") if "split" in csv.columns else ("u", "i", "ts")
    if not np.isfinite(csv[ts]).all() or csv[ts].abs().max() > 1e11:
        raise ValueError(f"Unexpected seconds timestamp in {path}")
    times = csv[ts].to_numpy(dtype=np.float64)
    cols = [pd.factorize(csv[src])[0], pd.factorize(csv[dst])[0], times - times.min()]
    if "split" in csv.columns:
        cols.append(csv["split"].to_numpy())
    return np.column_stack(cols)[np.argsort(times, kind="stable")]


class EventHistory:
    def __init__(self, events):
        self.src = events[:, 0].astype(np.int32)
        self.dst = events[:, 1].astype(np.int32)
        self.time = events[:, 2] / 86400
        assert self.time[0] == 0 and np.all(self.time[:-1] <= self.time[1:])
        self.target_count = int(self.dst.max()) + 1
        self.first_src = self.node_first(self.src, int(self.src.max()) + 1)
        self.first_dst = self.node_first(self.dst, self.target_count)
        self.pair_keys, self.pair_first_index = np.unique(
            self.src.astype(np.int64) * self.target_count + self.dst, return_index=True
        )
        self.first_pair = self.time[self.pair_first_index]
        order = np.argsort(self.first_pair, kind="stable")
        self.query_src = (self.pair_keys[order] // self.target_count).astype(np.int32)
        self.query_dst = (self.pair_keys[order] % self.target_count).astype(np.int32)
        self.query_time = self.first_pair[order]
        self.event_index = self.pair_first_index[order]
        self.visible_order = np.argsort(self.first_dst, kind="stable")
        self.visible_times = self.first_dst[self.visible_order]
        train_end = (self.time[events[:, 3] == 1].min() if events.shape[1] == 4
                     else self.time[int(0.7 * len(events))])
        self.reference_time = 7.0 if 7.0 < train_end and (self.first_dst < 7.0).sum() >= 100 else train_end / 2
        sort_by_dst = np.argsort(self.dst, kind="stable")
        self.history_times = self.time[sort_by_dst]
        self.history_offsets = np.r_[0, np.cumsum(np.bincount(self.dst, minlength=self.target_count))]
        visible_at_reference = np.flatnonzero(self.first_dst < self.reference_time)
        self.activity_scale = np.maximum(0.1, self.activity(self.reference_time, visible_at_reference).std(axis=0))
        assert np.isfinite(self.activity_scale).all()

    def node_first(self, ids, size):
        first = np.full(size, np.inf)
        np.minimum.at(first, ids, self.time)
        return first

    def first_pair_times(self, src, candidates):
        keys = np.int64(src) * self.target_count + candidates
        positions = np.searchsorted(self.pair_keys, keys)
        valid = positions < len(self.pair_keys)
        valid[valid] = self.pair_keys[positions[valid]] == keys[valid]
        result = np.full(len(candidates), np.inf)
        result[valid] = self.first_pair[positions[valid]]
        return result

    def activity(self, time, destinations):
        result = np.empty((len(destinations), 3))
        for index, destination in enumerate(destinations):
            left, right = self.history_offsets[destination:destination + 2]
            target_times = self.history_times[left:right]
            visible = np.searchsorted(target_times, time)
            one_day = (visible - np.searchsorted(target_times[:visible], time - 1)) / min(time, 1)
            thirty_days = (visible - np.searchsorted(target_times[:visible], time - 30)) / min(time, 30)
            result[index] = (
                np.log1p(one_day), np.log1p(thirty_days), np.log((one_day + 0.05) / (thirty_days + 0.05))
            )
        return result

    def draw(self, src, time, count, rng):
        end = np.searchsorted(self.visible_times, time)
        eligible = self.visible_order[:end]
        if end <= 4096:
            pool = eligible[self.first_pair_times(src, eligible) > time]
            return rng.choice(pool, min(count, len(pool)), replace=False)

        picked, seen = [], set()
        for _ in range(20):
            number = min(end, max(128, 2 * (count - len(picked))))
            tested = eligible[rng.choice(end, number, replace=False)]
            valid = tested[self.first_pair_times(src, tested) > time]
            for destination in valid:
                if destination not in seen:
                    picked.append(destination)
                    seen.add(destination)
                    if len(picked) == count:
                        return np.asarray(picked, dtype=np.int32)
        pool = eligible[self.first_pair_times(src, eligible) > time]
        pool = pool[~np.isin(pool, picked)]
        picked.extend(rng.choice(pool, min(count - len(picked), len(pool)), replace=False).tolist())
        return np.asarray(picked, dtype=np.int32)

    def build(self, query_ids, rng, training):
        width, pool_size = (8, 128) if training else (100, 512)
        rows, normal_set, hard_set, mix_set, demand = [], [], [], [], []
        for query in query_ids:
            src, dst, time = self.query_src[query], self.query_dst[query], self.query_time[query]
            negatives = self.draw(src, time, pool_size, rng)
            if len(negatives) < width:
                continue
            candidates = np.r_[dst, negatives]
            activity = self.activity(time, candidates)
            distance = np.linalg.norm((activity[1:] - activity[0]) / self.activity_scale, axis=1)
            order = np.argsort(distance, kind="stable")
            normal, hard = np.arange(width), order[:width]
            mix = np.r_[normal[:4], order[~np.isin(order, normal[:4])][:4]] if training else hard
            assert self.first_src[src] < time and self.first_dst[dst] < time
            assert self.first_pair_times(src, candidates)[0] == time
            assert np.all(self.first_pair_times(src, negatives) > time) and np.all(self.first_dst[negatives] < time)
            assert len(np.unique(negatives)) == len(negatives)
            ranks = (activity[0, 0] > activity[1:, 0]) + 0.5 * (activity[0, 0] == activity[1:, 0])
            demand.append(ranks[normal].mean() - ranks[hard].mean())
            rows.append((self.event_index[query], src, dst, time))
            normal_set.append(negatives[normal])
            hard_set.append(negatives[hard])
            mix_set.append(negatives[mix])
        return {
            "queries": np.asarray(rows, dtype=np.float64).reshape(-1, 4),
            "ordinary": np.asarray(normal_set, dtype=np.int32).reshape(-1, width),
            "difficult": np.asarray(hard_set, dtype=np.int32).reshape(-1, width),
            "mixed": np.asarray(mix_set, dtype=np.int32).reshape(-1, width),
            "d_by_query": np.asarray(demand),
        }


def prepare(input_path, output_dir):
    graph = EventHistory(load_events(input_path))
    keep = ((graph.first_src[graph.query_src] < graph.query_time)
            & (graph.first_dst[graph.query_dst] < graph.query_time)
            & (graph.query_time >= graph.reference_time))
    ids = np.flatnonzero(keep)
    split_indices = np.arange(7) * len(ids) // 7
    cuts = np.r_[graph.query_time[ids[split_indices]], np.nextafter(graph.query_time[ids[-1]], np.inf)]
    rng = np.random.default_rng(81379)
    output_dir.mkdir(parents=True, exist_ok=True)
    metadata = {"eligible_queries": len(ids), "reference_time_days": graph.reference_time,
                "activity_scale": graph.activity_scale.tolist(), "cut_days": cuts.tolist(), "phases": []}
    for phase in range(6):
        start, test_start, stop = cuts[phase : phase + 3]
        previous = ids[(graph.query_time[ids] >= start) & (graph.query_time[ids] < test_start)]
        diagnosis_start = graph.query_time[previous[3 * len(previous) // 4]]
        roles = {
            "train": (previous[graph.query_time[previous] < diagnosis_start], 600),
            "diagnosis": (previous[graph.query_time[previous] >= diagnosis_start], 220),
            "test": (ids[(graph.query_time[ids] >= test_start) & (graph.query_time[ids] < stop)], 320),
        }
        arrays, phase_audit = {}, {"phase": phase, "diagnosis_start_days": diagnosis_start}
        for role, (query_ids, limit) in roles.items():
            sample = np.sort(rng.choice(query_ids, min(limit, len(query_ids)), replace=False))
            part = graph.build(sample, rng, role == "train")
            if len(part["queries"]) == 0:
                raise RuntimeError(f"Phase {phase} has no valid {role} queries")
            phase_audit[role] = {"selected": len(sample), "valid": len(part["queries"])}
            arrays.update({f"{role}_{name}": values for name, values in part.items() if name != "d_by_query"})
            if role == "train":
                arrays["train_d_by_query"] = part["d_by_query"]
                phase_audit["D"] = float(part["d_by_query"].mean())
        assert arrays["train_queries"][:, 3].max() < arrays["diagnosis_queries"][:, 3].min()
        assert arrays["diagnosis_queries"][:, 3].max() < arrays["test_queries"][:, 3].min()
        target = output_dir / f"phase_{phase}.npz"
        np.savez_compressed(target, **arrays)
        with target.open("rb") as stream:
            phase_audit["sha256"] = hashlib.file_digest(stream, "sha256").hexdigest()
        metadata["phases"].append(phase_audit)
        print(json.dumps(phase_audit), flush=True)
    with input_path.open("rb") as stream:
        metadata["input_sha256"] = hashlib.file_digest(stream, "sha256").hexdigest()
    metadata["format"] = "queries = [stable row index, factorized src, factorized dst, relative time in days]"
    (output_dir / "metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    prepare(args.input, args.output)

