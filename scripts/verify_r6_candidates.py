"""Independently verify identities and strict time boundaries of frozen R6 candidates."""
import hashlib
import json
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parent.parent


def digest(path):
    with path.open("rb") as data:
        return hashlib.file_digest(data, "sha256").hexdigest()


def verify(dataset):
    meta = json.loads((dataset / "metadata.json").read_text(encoding="utf-8"))
    full_path = dataset / "all_positive_events.npz"
    with np.load(full_path) as events:
        src, dst, time, split = (events[key] for key in ("src", "dst", "timestamp", "split"))
    assert np.all(time[1:] >= time[:-1])
    assert np.bincount(split).tolist() == meta["split_counts"]
    assert time[split == 0].max() < time[split == 1].min()
    assert time[split == 1].max() < time[split == 2].min()
    src_catalog, src_index = np.unique(src, return_inverse=True)
    dst_catalog, dst_index = np.unique(dst, return_inverse=True)
    src_first, dst_first = np.full(len(src_catalog), np.inf), np.full(len(dst_catalog), np.inf)
    np.minimum.at(src_first, src_index, time)
    np.minimum.at(dst_first, dst_index, time)
    width = len(dst_catalog)
    keys, first = np.unique(src_index * width + dst_index, return_index=True)
    seen_sources = src_first[src_index[first]] < time[first]
    seen_targets = dst_first[dst_index[first]] < time[first]
    first_times = time[first]
    report = {"dataset": dataset.name, "positive_event_sha256": digest(full_path),
              "events": len(src), "split_counts": meta["split_counts"], "splits": []}

    for label, code in (("validation", 1), ("test", 2)):
        path = dataset / f"{label}_candidates.npz"
        expected = meta["candidate_summary"][label]
        assert digest(path) == expected["sha256"]
        assert int(np.count_nonzero(seen_sources & seen_targets & (split[first] == code))) == expected["eligible_queries"]
        with np.load(path) as candidates:
            queries, candidate_time = candidates["event_index"], candidates["timestamp"]
            assert len(queries) == len(np.unique(queries)) == expected["queries_with_100_distinct_negatives"]
            np.testing.assert_array_equal(candidates["src"], src[queries])
            np.testing.assert_array_equal(candidates["dst"], dst[queries])
            np.testing.assert_array_equal(candidate_time, time[queries])
            assert np.all(split[queries] == code)
            m, n = src_index[queries], dst_index[queries]
            stored_first_times = first_times[np.searchsorted(keys, m * width + n)]
            assert np.all(src_first[m] < candidate_time)
            assert np.all(dst_first[n] < candidate_time)
            assert np.all(stored_first_times == candidate_time)
            for name in ("ordinary", "difficult"):
                destinations = candidates[name]
                assert destinations.shape == (len(queries), 100)
                for start in range(0, len(queries), 1024):
                    rows = slice(start, start + 1024)
                    selected = destinations[rows]
                    assert np.all(np.diff(np.sort(selected, axis=1), axis=1) != 0)
                    indices = np.searchsorted(dst_catalog, selected)
                    assert np.all(indices < width) and np.all(dst_catalog[indices] == selected)
                    assert np.all(dst_first[indices] < candidate_time[rows, None])
                    candidate_keys = m[rows, None] * width + indices
                    pos = np.searchsorted(keys, candidate_keys)
                    hit = pos < len(keys)
                    hit[hit] = keys[pos[hit]] == candidate_keys[hit]
                    now = np.broadcast_to(candidate_time[rows, None], selected.shape)
                    assert np.all(first_times[pos[hit]] > now[hit])
        report["splits"].append({"split": label, "queries": len(queries),
                                 "candidate_slots_checked": len(queries) * 200,
                                 "candidate_sha256": expected["sha256"], "status": "PASS"})
        print(dataset.name, label, len(queries), "verified", flush=True)
    return report


def main():
    reports = [verify(path.parent) for path in sorted((ROOT / "protocol" / "r6_candidates").glob("*/metadata.json"))]
    assert reports
    result = {"status": "PASS", "datasets": reports,
              "queries": sum(split["queries"] for dataset in reports for split in dataset["splits"]),
              "negative_slots": sum(split["candidate_slots_checked"] for dataset in reports for split in dataset["splits"])}
    (ROOT / "protocol" / "r6_candidate_independent_audit.json").write_text(json.dumps(result, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()

