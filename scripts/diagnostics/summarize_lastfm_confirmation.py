"""Apply the registered LastFM decision rules to the completed sealed analysis."""
import argparse
import csv
import json
from pathlib import Path

from r6_lastfm_control import ARMS, PROTOCOL_COMMIT, SEEDS, atomic_json, require, sha


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    root = args.root
    runs = root / "lastfm_runs"
    lock = runs / "lastfm_validation_lock.json"
    group_path = root / "lastfm_groups/test_activity_group_receipt.json"
    analysis_path = root / "lastfm_confirm/paired_rank_diagnostics.json"
    group, analysis = read(group_path), read(analysis_path)
    locked_hash = sha(lock)
    require(analysis["mode"] == "external" and analysis["lock_hash"] == locked_hash
            and group["validation_lock_sha256"] == locked_hash
            and group["group_sha256"] == analysis["group_hash"]
            and read(lock)["run_scope"]["preregistration_commit"] == PROTOCOL_COMMIT, "Unbound evidence")
    rows = {r["label"]: r for r in analysis["rows"]}
    require(len(rows) == 9, "Expected one primary plus eight secondary contrasts")
    primary = rows["difficult_mid_primary"]
    middle = group["counts"]["mid"]
    require(primary["queries"] == [middle["queries"]]
            and primary["source_counts"] == [middle["sources"]], "Mid-group coverage mismatch")
    adequate = middle["queries"] >= 300 and middle["sources"] >= 200
    primary_ok = (adequate and primary["status"] == "OK" and primary["positive_seeds"] == 3
                  and primary["source_ci"][0] > 0 and primary["crossed_ci"][0] > 0)
    margin = rows["ordinary_mid_margin_2pct"]
    ordinary_ok = adequate and margin["status"] == "OK" and margin["source_ci"][0] > 0
    superiority = all(rows[label]["status"] == "OK" and rows[label]["effect"] > 0
                      and rows[label]["p_source_holm"] < .05
                      for label in ("difficult:mid-minus-low", "difficult:mid-minus-high"))
    receipts = []
    for arm in ARMS:
        for seed in SEEDS:
            path = runs / arm / f"seed{seed}"
            fit_path, test_path = path / "fit_receipt.json", path / "test_receipt.json"
            fit, test = read(fit_path), read(test_path)
            require(sha(fit_path) == read(lock)["methods"][arm][str(seed)]["fit_receipt_sha256"]
                    and test["ranks_sha256"] == analysis["rank_hashes"][f"{arm}/{seed}"]
                    and test["status"] == "FORMAL_TEST_COMPLETE", f"Sealed receipts changed: {arm}/{seed}")
            receipts.append({"arm": arm, "seed": seed, "epochs": len(fit["epochs"]),
                "first_epoch_train_s": fit["epochs"][0]["train_s"],
                "first_epoch_validation_s": fit["epochs"][0]["validation_s"],
                "training_s": sum(e["train_s"] for e in fit["epochs"]),
                "validation_s": sum(e["validation_s"] for e in fit["epochs"]),
                "max_peak_bytes": max(e["peak_bytes"] for e in fit["epochs"]),
                "best_epoch": fit["best_epoch"], "checkpoint_sha256": fit["checkpoint_sha256"],
                "fit_receipt_sha256": sha(fit_path), "test_receipt_sha256": sha(test_path),
                "test_ranks_sha256": test["ranks_sha256"], "test_seconds": test["test_seconds"]})
    out = root / "lastfm_confirm"
    with (out / "fit_timing_and_artifacts.csv").open("w", encoding="utf-8", newline="") as stream:
        table = csv.DictWriter(stream, fieldnames=list(receipts[0]))
        table.writeheader()
        table.writerows(receipts)
    atomic_json(out / "registered_outcome.json", {
        "status": "CONFIRMED" if primary_ok else ("NOT_CONFIRMED" if adequate else "INCONCLUSIVE_COVERAGE"),
        "preregistration_commit": PROTOCOL_COMMIT,
        "coverage": middle, "coverage_adequate": adequate, "primary": primary,
        "ordinary_mid_margin_supported": ordinary_ok, "ordinary_mid_margin": margin,
        "mid_superior_to_both_flanks_supported": superiority,
        "timing_and_artifacts": receipts, "validation_lock_sha256": locked_hash,
        "group_receipt_sha256": sha(group_path), "analysis_sha256": sha(analysis_path)})


if __name__ == "__main__":
    main()
