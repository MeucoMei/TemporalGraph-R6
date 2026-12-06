"""Align supplied Wikipedia feature rows to an already sealed ranking identity."""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--features", required=True, type=Path)
    parser.add_argument("--previous-groups", required=True, type=Path)
    parser.add_argument("--reference-ranks", required=True, type=Path)
    parser.add_argument("--frozen-candidates", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    features = pd.read_csv(args.features).query("split == 'test'").set_index("event_index",
                                                                         verify_integrity=True)
    previous = pd.read_csv(args.previous_groups).set_index("event_index", verify_integrity=True)
    with np.load(args.reference_ranks, allow_pickle=False) as ranks:
        events, source = ranks["event_index"], ranks["src"]
    assert len(events) == len(set(events)) == 1632
    assert set(features.index) == set(previous.index) == set(events)
    moved = np.flatnonzero(features.index.to_numpy() != events)
    original = features.index.to_numpy()
    features = features.loc[events]
    previous = previous.loc[events]
    np.testing.assert_array_equal(features["src"], source)
    np.testing.assert_array_equal(features.group + "_abs_trend", previous.trend_group)
    np.testing.assert_array_equal(features.signed_trend, previous.activity_log_trend)
    with np.load(args.frozen_candidates, allow_pickle=False) as frozen:
        fields = ("src", "dst", "timestamp")
        candidate = pd.DataFrame({key: frozen[key] for key in fields}, index=frozen["event_index"])
        assert candidate.index.is_unique and set(candidate.index) == set(events)
        candidate = candidate.loc[events]
        for key in fields:
            np.testing.assert_array_equal(features[key], candidate[key])
            np.testing.assert_array_equal(features[key], previous[key])
    rows = args.features.read_bytes().splitlines(keepends=True)
    by_event = {int(line.split(b",", 1)[0]): line for line in rows[1:]}
    assert len(by_event) == len(rows) - 1
    with args.out.open("xb") as out:
        out.write(rows[0] + b"".join(by_event[int(event)] for event in events))
    print(json.dumps({"test_rows": len(events), "moved_rows": [
        {"index": int(i), "input_event_index": int(original[i]), "rank_event_index": int(events[i])}
        for i in moved]}))


if __name__ == "__main__":
    main()
