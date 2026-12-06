"""Collect verified R6 results and summarize the frozen R4 evaluation separately."""
import csv
from datetime import datetime, timezone
from functools import lru_cache
import hashlib
from itertools import product
import json
from pathlib import Path
import random
import re
from statistics import mean, stdev
import subprocess

import numpy as np

from collect_native_lab import DATASETS as NATIVE_DATASETS, collect_native_archives

ROOT = Path(__file__).resolve().parent.parent
SEEDS = (11, 22, 33)
KIND = ("ordinary", "difficult")
TRACK = "r4_frozen_gate"
ENS_PACINGS = ("linear", "root", "geometric", "random")
ENS_SAMPLERS = ("hist_nre", "induc_nre")
ENS_GROUPS = ("all_nodes", "new_nodes")
ENS_SEEDS = tuple(range(5))
ENS_DATASETS = {"wikipedia": "Wikipedia", "reddit": "Reddit"}
RESULT_FIELDS = (
    "track", "dataset", "method", "arm", "seed", "phase", "candidate", "group", "queries", "mrr",
    "hits_1", "hits_3", "hits_10", "average_precision", "roc_auc", "train_seconds", "sampling_seconds",
    "candidate_generation_seconds", "score_sha256",
    "peak_allocated_bytes", "peak_reserved_bytes", "model_sha256", "ranks_sha256", "status",
)
PAIR_FIELDS = (
    "track", "dataset", "method", "contrast", "candidate", "queries", "source_clusters", "bootstrap_n",
    "mrr_difference", "ci95_lower", "ci95_upper", "p_value", "p_holm", "status",
)
GATE_FIELDS = (
    "track", "dataset", "model", "phase", "policy", "D", "M", "D_pass", "diagnosis_hard_delta",
    "diagnosis_ordinary_relative", "test_hard_delta", "test_ordinary_relative", "enabled", "test_success",
    "eligible_cases", "tp", "fp", "tn", "fn", "accuracy", "precision", "recall", "coverage", "status",
)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def export_csv(name, fields, rows):
    path = ROOT / name
    temporary = path.with_suffix(".tmp")
    with temporary.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fields)
        writer.writeheader()
        writer.writerows(rows)
    temporary.replace(path)


def metrics(ranks):
    assert len(ranks) and np.all(np.isfinite(ranks)) and np.all(ranks >= 1)
    return {
        "queries": len(ranks), "mrr": float(np.reciprocal(ranks.astype(np.float64)).mean()),
        "hits_1": float(np.mean(ranks <= 1)), "hits_3": float(np.mean(ranks <= 3)),
        "hits_10": float(np.mean(ranks <= 10)),
    }


@lru_cache(maxsize=None)
def frozen_craft_queries(dataset, split):
    name = {"wikipedia": "Wikipedia", "reddit": "Reddit", "GoogleLocal": "GoogleLocal"}[dataset]
    directory = ROOT / "protocol" / "r6_candidates" / name
    metadata = read_json(directory / "metadata.json")
    specification = metadata["candidate_summary"][split]
    path = directory / f"{split}_candidates.npz"
    assert digest(path) == specification["sha256"], f"Frozen candidate digest mismatch: {path}"
    with np.load(path) as candidates:
        event_ids, source_ids = candidates["event_index"], candidates["src"]
    expected_count = specification["queries_with_100_distinct_negatives"]
    assert event_ids.shape == source_ids.shape == (expected_count,)
    assert len(np.unique(event_ids)) == expected_count
    return event_ids, source_ids, metadata["negative_budget"]


def official_rows():
    for meta in sorted((ROOT / "checkpoints" / "craft").glob("*/CRAFT/*/complete.json")):
        marker, directory = read_json(meta), meta.parent
        dataset = directory.parent.parent.name
        model = directory / f"{directory.name}.pkl"
        ranks_file = directory / "test_ranks.npz"
        json_file = ROOT / "official" / "CRAFT" / "saved_results" / dataset / "CRAFT" / f"{directory.name}.json"
        hashes = {label: digest(file) for label, file in (("model", model), ("ranks", ranks_file), ("result", json_file))}
        assert marker["exit_code"] == 0
        assert all(marker[f"{label}_sha256"].lower() == value for label, value in hashes.items())
        result = read_json(json_file)
        with np.load(ranks_file) as arrays:
            ranks, unseen = arrays["rank"], arrays["unseen_known_endpoints"]
            assert len(ranks) == len(np.unique(arrays["edge_id"]))
            assert np.isclose(metrics(ranks)["mrr"], float(result["test metrics"]["mrr"]), atol=1e-7, rtol=0)
            for label, subset in (("all", ranks), ("unseen_known_endpoints", ranks[unseen])):
                if not len(subset):
                    continue
                yield {
                    "track": "official_craft", "dataset": dataset, "method": "CRAFT" if dataset == "GoogleLocal" else "CRAFT-R",
                    "seed": result["seed"], "candidate": "official", "group": label,
                    "train_seconds": result["train_seconds"], "sampling_seconds": result["sampling_seconds"],
                    "peak_allocated_bytes": result["peak_allocated_bytes_training_validation"],
                    "peak_reserved_bytes": result["peak_reserved_bytes_training_validation"],
                    "model_sha256": hashes["model"], "ranks_sha256": hashes["ranks"], "status": "PASS",
                    **metrics(subset),
                }
        shared_path = directory / "shared_candidate_diagnostic_ranks.npz"
        if shared_path.is_file():
            ranks_hash = digest(shared_path)
            with np.load(shared_path) as shared:
                assert str(shared["model_sha256"]) == hashes["model"]
                for split in ("validation", "test"):
                    event_ids, source_ids, budget = frozen_craft_queries(dataset, split)
                    np.testing.assert_array_equal(shared[f"{split}_event_index"], event_ids)
                    np.testing.assert_array_equal(shared[f"{split}_sources"], source_ids)
                    for kind in KIND:
                        ranks = shared[f"{split}_{kind}_rank"]
                        assert ranks.shape == event_ids.shape and np.all(ranks <= budget + 1)
                        yield {
                            "track": "official_craft_shared_candidates", "dataset": dataset,
                            "method": "CRAFT" if dataset == "GoogleLocal" else "CRAFT-R",
                            "seed": result["seed"], "candidate": kind,
                            "group": f"{split}_unseen_known_endpoints",
                            "model_sha256": hashes["model"], "ranks_sha256": ranks_hash, "status": "PASS",
                            **metrics(ranks),
                        }


@lru_cache(maxsize=None)
def ens_test_events(dataset):
    import pandas as pd

    path = ROOT / "data" / dataset / f"ml_{dataset}.csv"
    events = pd.read_csv(path)
    sources, destinations, timestamps = events.u.values, events.i.values, events.ts.values
    val_time, test_time = np.quantile(timestamps, [(1 - .15 - .15), (1 - .15)])
    nodes = set(sources) | set(destinations)
    heldout_pool = set(sources[timestamps > val_time]).union(set(destinations[timestamps > val_time]))
    heldout = random.Random(2020).sample(list(heldout_pool), int(.1 * len(nodes)))
    training = (timestamps <= val_time) & ~np.isin(sources, heldout) & ~np.isin(destinations, heldout)
    seen = set(sources[training]) | set(destinations[training])
    new = list(nodes - seen)
    test = timestamps > test_time
    test_new = test & (np.isin(sources, new) | np.isin(destinations, new))
    columns = (events.idx.values, sources, destinations, timestamps)
    # The frozen evaluation routine uses an exclusive slice ending at n - 1.
    return digest(path), {
        label: tuple(values[mask][:-1] for values in columns)
        for label, mask in (("all_nodes", test), ("new_nodes", test_new))
    }


def official_ens_rows():
    receipts = sorted((ROOT / "checkpoints").glob("ens_tgat_*.json"))
    if not receipts:
        return
    from sklearn.metrics import average_precision_score, roc_auc_score

    models = ROOT / "official" / "ENS" / "tgat" / "saved_models"
    for path in receipts:
        marker = read_json(path)
        dataset, pacing, sampler = (marker[key] for key in ("dataset", "pacing", "evaluation"))
        assert dataset in ENS_DATASETS and pacing in ENS_PACINGS and sampler in ENS_SAMPLERS
        prefix = "TGAT" if pacing == "random" else f"TGAT_cl_{pacing}"
        assert path.name == f"ens_tgat_{dataset}_{prefix}_{sampler}.json"
        assert sorted(item["seed"] for item in marker["seeds"]) == list(ENS_SEEDS)
        data_hash, expected_events = ens_test_events(dataset)
        config = read_json((ROOT / "logs" / Path(marker["log"]).name).with_suffix(".config.json"))
        assert config["dataset_sha256"][f"ml_{dataset}.csv"] == data_hash
        positive_fields = ("event_id", "positive_source", "positive_destination", "timestamp")
        for item in marker["seeds"]:
            seed = item["seed"]
            stem = models / f"{prefix}-attn-prod-{dataset}-{seed}"
            model_path = stem.with_suffix(".pth")
            training = read_json(stem.with_suffix(".train.json"))
            scores_path = stem.with_suffix(f".{sampler}.npz")
            evaluation_path = stem.with_suffix(f".{sampler}.json")
            evaluation = read_json(evaluation_path)
            assert evaluation["seed"] == training["seed"] == seed
            assert item["model_sha256"] == training["model_sha256"] == evaluation["model_sha256"] == digest(model_path)
            assert item["score_sha256"] == evaluation["score_sha256"] == digest(scores_path)
            assert item["receipt_sha256"] == digest(evaluation_path)
            with np.load(scores_path) as scores:
                for group in ENS_GROUPS:
                    recorded = evaluation["metrics"][group]
                    for name, expected in zip(positive_fields, expected_events[group], strict=True):
                        np.testing.assert_array_equal(scores[f"{group}_{name}"], expected)
                    ids = scores[f"{group}_event_id"]
                    positive = scores[f"{group}_positive_probability"]
                    negative = scores[f"{group}_negative_probability"]
                    assert len(ids) == len(np.unique(ids)) == len(positive) == len(negative) == recorded["queries"]
                    assert positive.shape == negative.shape == ids.shape
                    assert np.all((positive >= 0) & (positive <= 1)) and np.all((negative >= 0) & (negative <= 1))
                    averages, aucs = [], []
                    for start in range(0, len(ids), 200):
                        batch = slice(start, start + 200)
                        labels = np.r_[np.ones(len(positive[batch])), np.zeros(len(negative[batch]))]
                        predicted = np.r_[positive[batch], negative[batch]]
                        averages.append(average_precision_score(labels, predicted))
                        aucs.append(roc_auc_score(labels, predicted))
                    assert np.isclose(np.mean(averages), recorded["average_precision"], atol=1e-7, rtol=0)
                    assert np.isclose(np.mean(aucs), recorded["roc_auc"], atol=1e-7, rtol=0)
                    yield {
                        "track": "official_ens_tgat", "dataset": dataset,
                        "method": "TGAT" if pacing == "random" else "ENS-TGAT", "arm": pacing, "candidate": sampler,
                        "seed": seed, "phase": "test", "group": group, "queries": len(ids),
                        "average_precision": recorded["average_precision"], "roc_auc": recorded["roc_auc"],
                        "train_seconds": training["train_seconds"], "sampling_seconds": training["sampling_seconds"],
                        "peak_allocated_bytes": training["peak_allocated_bytes"],
                        "model_sha256": item["model_sha256"], "score_sha256": item["score_sha256"], "status": "PASS",
                    }


def ens_matrix_status(ens, dataset):
    keys = [(row["arm"], row["candidate"], row["group"], row["seed"])
            for row in ens if row["dataset"] == dataset]
    expected = set(product(ENS_PACINGS, ENS_SAMPLERS, ENS_GROUPS, ENS_SEEDS))
    return "PASS" if len(keys) == len(expected) and set(keys) == expected else "INCONCLUSIVE"


def ens_report_section(rows, heading):
    lines = [heading, "",
             "官方测试使用历史与归纳两种负采样。AP 和 AUROC 先按官方批次求平均，再按五个种子报告均值 ± 样本标准差。"
             "冻结评估代码每组跳过最后一个事件，各组查询数按实际导出计。"
             "逐种子指标、训练成本、峰值显存和原始分数哈希见 `all_results.csv`。",
             "", "| 配置 | 测试采样器 | 评估组 | 种子数 | AP | AUROC |",
             "|---|---|---|---:|---:|---:|"]
    for pacing, sampler, group in product(ENS_PACINGS, ENS_SAMPLERS, ENS_GROUPS):
        selected = [row for row in rows if (row["arm"], row["candidate"], row["group"]) == (pacing, sampler, group)]
        if sorted(row["seed"] for row in selected) != list(ENS_SEEDS):
            continue
        ap = [row["average_precision"] for row in selected]
        auc = [row["roc_auc"] for row in selected]
        cohort = "全体测试" if group == "all_nodes" else "新节点"
        lines.append(f"| {pacing} | `{sampler}` | {cohort} | {len(selected)} | "
                     f"{mean(ap):.6f} ± {stdev(ap):.6f} | {mean(auc):.6f} ± {stdev(auc):.6f} |")
    return "\n".join(lines) + "\n\n" if len(lines) > 6 else ""


def update_ens_report(ens):
    path = ROOT / "R6_Final_Report.md"
    body = path.read_text(encoding="utf-8-sig")
    status = "PASS" if all(ens_matrix_status(ens, dataset) == "PASS" for dataset in ENS_DATASETS) else "INCONCLUSIVE"
    expected = len(ENS_PACINGS) * len(ENS_SAMPLERS) * len(ENS_SEEDS)
    counts = {dataset: sum(row["dataset"] == dataset and row["group"] == "all_nodes" for row in ens)
              for dataset in ENS_DATASETS}
    coverage = "、".join(f"{label} {counts[dataset]}/{expected}" for dataset, label in ENS_DATASETS.items())
    summary = (f"| ENS 原方法轨道 | {status} | TGAT 正式测试组合已核验 {coverage}。"
               "核验包括全体测试和新节点两组。冻结提交的 TGN 目录缺少必要实现文件。 |")
    body, updated = re.subn(r"(?m)^\| ENS 原方法轨道 \|[^\n]+$", lambda _: summary, body)
    if updated != 1:
        raise ValueError(f"Expected one ENS status row in {path}")
    anchor = "## 受控协议和外部确认"
    for dataset, label in ENS_DATASETS.items():
        heading = f"## {label} ENS TGAT 原方法结果"
        section = ens_report_section([row for row in ens if row["dataset"] == dataset], heading)
        if heading in body:
            body = re.sub(rf"(?ms)^{heading}\n.*?(?=^## |\Z)", lambda _: section, body)
        elif section:
            if anchor not in body:
                raise ValueError(f"Missing R6 protocol heading in {path}")
            body = body.replace(anchor, section + anchor, 1)
    temporary = path.with_suffix(".md.tmp")
    temporary.write_text(body, encoding="utf-8")
    temporary.replace(path)


def source_bootstrap(delta, sources, seed=123, count=3000):
    if len(delta) != len(sources):
        raise ValueError("Results and paired query identities disagree")
    unique, codes = np.unique(sources, return_inverse=True)
    cluster_counts = np.bincount(codes)
    cluster_delta = np.bincount(codes, weights=delta)
    rng = np.random.default_rng(seed)
    results = np.empty(count)
    for row in range(count):
        groups = rng.integers(0, len(unique), size=len(unique))
        results[row] = cluster_delta[groups].sum() / cluster_counts[groups].sum()
    observed = float(delta.mean())
    low, high = np.quantile(results, [0.025, 0.975])
    p_value = (1 + np.count_nonzero(np.abs(results - observed) >= abs(observed))) / (count + 1)
    return {
        "queries": len(delta), "source_clusters": len(unique), "bootstrap_n": count, "mrr_difference": observed,
        "ci95_lower": float(low), "ci95_upper": float(high), "p_value": p_value,
    }


def holm(rows):
    ordered = sorted(rows, key=lambda row: row["p_value"])
    adjusted = 0.0
    for index, row in enumerate(ordered):
        adjusted = min(1, max(adjusted, (len(ordered) - index) * row["p_value"]))
        row["p_holm"] = adjusted


def r4_rows():
    fits, gates, pairs = [], [], []
    metadata_paths = sorted((ROOT / "protocol" / "r4_candidates").glob("*/metadata.json"))
    for metadata_path in metadata_paths:
        dataset = metadata_path.parent.name
        meta = read_json(metadata_path)
        for phase_spec in meta["phases"]:
            phase = phase_spec["phase"]
            phase_file = metadata_path.with_name(f"phase_{phase}.npz")
            assert digest(phase_file) == phase_spec["sha256"]
            with np.load(phase_file) as frozen:
                demand = float(frozen["train_d_by_query"].mean())
            assert np.isclose(demand, phase_spec["D"], atol=1e-12, rtol=0)
            gates.append({"track": TRACK, "dataset": dataset, "phase": phase, "policy": "D_only",
                          "D": demand, "D_pass": demand >= .05, "enabled": demand >= .05, "status": "PASS"})
        dataset_root = ROOT / "checkpoints" / "r4_gate" / dataset
        for model in ("CRAFTCore", "LightGBM"):
            all_deltas = {candidate: [] for candidate in KIND}
            labels, sources, predictions = [], [], {}
            for spec in meta["phases"]:
                phase, demand = spec["phase"], spec["D"]
                arrays = {}
                for seed, arm in product(SEEDS, ("random", "mixed", "reduced")):
                    stem = f"phase_{phase}_{model}_{seed}_{arm}"
                    path = dataset_root / f"{stem}.npz"
                    model_path = dataset_root / (f"{stem}.pt" if model == "CRAFTCore" else f"{stem}.txt")
                    if not (path.is_file() and model_path.is_file()):
                        continue
                    with np.load(path) as loaded:
                        arrays[seed, arm] = dict(loaded)
                    if arm != "reduced":
                        item = arrays[seed, arm]
                        for candidate in KIND:
                            fits.append({
                                "track": TRACK, "dataset": dataset, "method": model, "phase": phase, "seed": seed,
                                "arm": arm, "candidate": candidate, "group": "unseen_known_endpoints",
                                "train_seconds": float(item["train_seconds"]),
                                "candidate_generation_seconds": float(item["candidate_generation_seconds"]),
                                "peak_allocated_bytes": int(item["peak_allocated_bytes"]), "model_sha256": digest(model_path),
                                "ranks_sha256": digest(path), "status": "PASS", **metrics(item[f"test_{candidate}_rank"]),
                            })
                if len(arrays) != len(SEEDS) * 3:
                    continue

                def mrr(split, candidate, arm):
                    key = f"{split}_{candidate}_rank"
                    return np.mean([metrics(arrays[seed, arm][key])["mrr"] for seed in SEEDS])

                def raw_auc(arm):
                    return np.mean([arrays[seed, arm]["diagnosis_difficult_auc"].mean() for seed in SEEDS])

                diag_hard = mrr("diagnosis", "difficult", "mixed") - mrr("diagnosis", "difficult", "random")
                diag_ord = mrr("diagnosis", "ordinary", "mixed") / mrr("diagnosis", "ordinary", "random") - 1
                test_hard = mrr("test", "difficult", "mixed") - mrr("test", "difficult", "random")
                test_ord = mrr("test", "ordinary", "mixed") / mrr("test", "ordinary", "random") - 1
                capacity = raw_auc("random") - raw_auc("reduced")
                success = test_hard >= .005 and test_ord >= -.02
                d_pass = demand >= .05
                capacity_gate = d_pass and capacity >= .005
                historical_gate = d_pass and diag_hard >= .005 and diag_ord >= -.02
                policies = {
                    "fixed_50pct": True, "random": False, "activity_only": d_pass,
                    "activity_capacity": capacity_gate, "activity_historical_gain": historical_gate,
                    "activity_capacity_and_historical_gain": capacity_gate and historical_gate,
                }
                with np.load(metadata_path.with_name(f"phase_{phase}.npz")) as frozen:
                    phase_sources = frozen["test_queries"][:, 1].astype(np.int64)
                sources.append(phase_sources)
                labels.append(success)
                for policy, enabled in policies.items():
                    predictions.setdefault(policy, []).append(enabled)
                    gates.append({
                        "track": TRACK, "dataset": dataset, "model": model, "phase": phase, "policy": policy,
                        "D": demand, "M": capacity, "D_pass": d_pass, "diagnosis_hard_delta": diag_hard,
                        "diagnosis_ordinary_relative": diag_ord, "test_hard_delta": test_hard,
                        "test_ordinary_relative": test_ord, "enabled": enabled, "test_success": success, "status": "PASS",
                    })
                for candidate in KIND:
                    key = f"test_{candidate}_rank"
                    all_deltas[candidate].append(np.mean([
                        np.reciprocal(arrays[seed, "mixed"][key]) - np.reciprocal(arrays[seed, "random"][key])
                        for seed in SEEDS
                    ], axis=0))

            if len(labels) != len(meta["phases"]):
                continue
            truth = np.asarray(labels)
            for policy, results in predictions.items():
                decisions = np.asarray(results)
                tp, fp, tn, fn = (int(mask.sum()) for mask in
                                  (truth & decisions, ~truth & decisions, ~truth & ~decisions, truth & ~decisions))
                gates.append({
                    "track": TRACK, "dataset": dataset, "model": model, "policy": policy, "eligible_cases": len(truth),
                    "tp": tp, "fp": fp, "tn": tn, "fn": fn, "accuracy": (tp + tn) / len(truth),
                    "precision": tp / (tp + fp) if tp + fp else None, "recall": tp / (tp + fn) if tp + fn else None,
                    "coverage": float(decisions.mean()), "status": "PASS",
                })
            family = [
                {"track": TRACK, "dataset": dataset, "method": model, "candidate": candidate,
                 "contrast": "mixed_vs_random", "status": "PASS",
                 **source_bootstrap(np.concatenate(all_deltas[candidate]), np.concatenate(sources))}
                for candidate in KIND
            ]
            pairs.extend(family)
        holm([row for row in pairs if row["dataset"] == dataset])
    return fits, gates, pairs


def write_integrity():
    paths = []
    excluded = {".git", "__pycache__", "prep_pkgs", "tmp", "craft-wheels", "pip-cache", "torch-wheel", "envs"}
    for path in ROOT.rglob("*"):
        relative = path.relative_to(ROOT)
        if any(part in excluded for part in relative.parts) or not path.is_file():
            continue
        if path.name == "integrity_sha256.csv" or path.suffix in {".tmp", ".part", ".assembled"}:
            continue
        try:
            before = path.stat()
            sha = digest(path)
            after = path.stat()
        except OSError:
            continue
        if (before.st_size, before.st_mtime_ns) == (after.st_size, after.st_mtime_ns):
            paths.append({"path": relative.as_posix(), "bytes": before.st_size, "sha256": sha})
    export_csv("integrity_sha256.csv", ("path", "bytes", "sha256"), sorted(paths, key=lambda row: row["path"]))


def save_audit(official, ens, native_audit, gates, pairs):
    status = {}
    shared = [row for row in official if row["track"] == "official_craft_shared_candidates"]
    shared_keys = {(row["dataset"], row["seed"], row["candidate"], row["group"]) for row in shared}
    expected_shared = set(product(
        ("GoogleLocal", "reddit", "wikipedia"), (0, 1, 2), KIND,
        ("validation_unseen_known_endpoints", "test_unseen_known_endpoints"),
    ))
    for dataset in ("wikipedia", "reddit", "GoogleLocal"):
        completed = sorted(row["seed"] for row in official if row["dataset"] == dataset and row["group"] == "all")
        check_dir = ROOT / "checkpoints" / "craft" / dataset / "CRAFT"
        available = sorted(check_dir.glob("*/resume_state.pt"))
        progress = []
        for checkpoint in available:
            match = re.search(r"CRAFT_seed(\d+)_", checkpoint.parent.name)
            if match:
                progress.append({"seed": int(match[1]), "relative_checkpoint": checkpoint.relative_to(ROOT).as_posix()})
        failures = [
            path.relative_to(ROOT).as_posix()
            for path in sorted((ROOT / "logs").glob(f"craft_{dataset}_seed*.exit.json"))
        ]
        status[dataset] = {
            "status": "PASS" if completed == [0, 1, 2] else "INCONCLUSIVE",
            "verified_seeds": completed, "available_resume_checkpoints": progress, "failure_logs": failures,
        }
    revisions = {}
    for name in ("CRAFT", "ENS", "CurNM", "ATNSF"):
        directory = ROOT / "official" / name
        revisions[name] = subprocess.check_output(["git", "-C", str(directory), "rev-parse", "HEAD"], text=True).strip()
    lastfm_fits = ROOT / "checkpoints" / "r4_gate" / "LastFM"
    counts = {method: len(list(lastfm_fits.glob(f"*_{method}_*.npz")))
              for method in ("CRAFTCore", "LightGBM")}
    r4_counts = {dataset.name: len(list(dataset.glob("*.npz")))
                 for dataset in sorted(lastfm_fits.parent.iterdir()) if dataset.is_dir()}
    verified_ens = sorted({(row["dataset"], row["arm"], row["candidate"], row["seed"])
                           for row in ens if row["group"] == "all_nodes"})
    ens_first_epoch_receipt = Path("logs/ens_tgat_wikipedia_first_epoch_verified_20261206.json")
    native_start_record = Path("environment/lab_native_training_start_20261206.json")
    native_start = read_json(ROOT / native_start_record) if (ROOT / native_start_record).is_file() else {}
    atnsf_recovery_record = Path("environment/atnsf_wiki_seed0_verified_20261206.json")
    followup_record = Path("environment/lab_followup_queue_20261206.json")
    report = {
        "audit_snapshot_utc": datetime.now(timezone.utc).isoformat(),
        "upstream_revisions": revisions, "official_craft": status, "r6_controlled_comparison": "BLOCKED",
        "lab_followup_queue": followup_record.as_posix() if (ROOT / followup_record).is_file() else None,
        "official_craft_shared_candidates": {
            "status": "PASS" if len(shared) == len(expected_shared) and shared_keys == expected_shared else "INCONCLUSIVE",
            "scope": "Diagnostic using official CRAFT checkpoints",
            "verified_model_count": len({(row["dataset"], row["seed"]) for row in shared}),
            "verified_candidate_split_rows": len(shared),
            "verified": ["frozen candidate SHA-256", "model SHA-256", "event order", "source IDs", "counts", "rank bounds"],
            "candidate_audit": "protocol/r6_candidate_independent_audit.json",
            "logs": "logs/shared_candidate_queue_resume_20261206_001103.stdout.log",
        },
        "r6_controlled_methods": {
            "random": "INCONCLUSIVE", "static_degree": "INCONCLUSIVE",
            "ENS": "BLOCKED", "CurNM": "BLOCKED", "ATNSF": "BLOCKED",
            "fixed_50pct_dynamic_activity": "INCONCLUSIVE",
            "activity_capacity": "INCONCLUSIVE", "activity_historical_gain": "INCONCLUSIVE",
        },
        "ens_official_tgat": {
            "status": "PASS" if all(ens_matrix_status(ens, dataset) == "PASS" for dataset in ENS_DATASETS) else "INCONCLUSIVE",
            "dataset_status": {dataset: ens_matrix_status(ens, dataset) for dataset in ENS_DATASETS},
            "verified_dataset_curriculum_sampler_seed": verified_ens,
            "preflight_log": "logs/ens_wikipedia_tgat_stage_retry.log",
            "queue": "logs/ens_after_craft_queue_resume_20261206_001103.stdout.log",
            "queue_stderr": "logs/ens_after_craft_queue_resume_20261206_001103.stderr.log",
            "first_epoch_receipt": ens_first_epoch_receipt.as_posix() if (ROOT / ens_first_epoch_receipt).is_file() else None,
            "selection_index_audit": "environment/ens_tgat_selection_index_audit_20261206.json",
            "test_event_preflight": "environment/ens_tgat_test_event_preflight_20261206.json",
            "lab_handoff": "environment/ens_lab_server_handoff_20261206.json",
            "serial_gpu_order": "logs/gpu_stage_serialization.json",
            "local_audit_changes": "scripts/ens_r6_artifact_changes.patch",
        },
        "ens_official_tgn": {"status": "BLOCKED", "reason": "Pinned repository omits TGN runtime modules."},
        "ens_official_caw": {
            "status": "INCONCLUSIVE", "scope": "Wikipedia Windows input and CLI preflight",
            "preflight": "environment/ens_caw_windows_preflight_20261206.json",
        },
        "linux_native": {
            **{key: native_audit.get(key, {}).get("wikipedia", native_start.get(key, {})).get("status", "BLOCKED")
               for key in ("curnm", "atnsf")},
            "lab_launch_evidence": native_start_record.as_posix() if native_start else None,
            "verified_returns": native_audit,
            "atnsf_seed0_wrapper_recovery": (atnsf_recovery_record.as_posix()
                                             if (ROOT / atnsf_recovery_record).is_file() else None),
            "gpu_check": "logs/linux_vm_gpu_passthrough.log", "dataset_hashes": "logs/linux_vm_wikipedia_verified.log",
            "recheck": "environment/linux_gpu_recheck_20261206.json",
            "additional_tgl_sources": "environment/tgl_reddit_lastfm_publisher_verified.json",
            "additional_tgl_structure_check": "environment/tgl_reddit_lastfm_structure_verified.json",
            "seed_hook_source_preflight": "logs/linux_independent_seed_source_preflight.log",
        },
        "lastfm_auxiliary": {
            "status": "PASS" if all(count == 54 for count in counts.values()) and
            sum(row["dataset"] == "LastFM" for row in pairs) == 4 else "INCONCLUSIVE",
            "completed_fits": counts, "scope": "R4 D1 frozen protocol",
        },
        "r4_d_rows_verified": sum(row["policy"] == "D_only" for row in gates),
        "r4_complete_paired_comparisons": len(pairs), "r4_verified_fits_by_dataset": r4_counts,
        "frozen_criteria": {
            "D_min": .05, "M_min": .005, "difficult_mrr_gain_min": .005, "ordinary_relative_loss_max": .02,
            "dynamic_matching_fraction": .5,
        },
        "input_manifest": "environment/input_verification.json",
        "inner_manifests": "environment/inner_verification.json",
        "lastfm_full_candidates": {
            "status": "PASS" if (ROOT / "protocol/lastfm_r6_candidate_vm_audit.json").is_file() else "INCONCLUSIVE",
            "freeze": "protocol/LastFM_R6_Full_Candidate_Freeze.json",
            "independent_verification": "protocol/lastfm_r6_candidate_vm_audit.json",
            "official_feature_verification": "environment/lastfm_benchtemp_verified.json",
            "controlled_training": "BLOCKED",
        },
        "candidate_verification": "protocol/r4_candidate_replay_audit.json",
        "r6_candidate_independent_audit": "protocol/r6_candidate_independent_audit.json",
        "r6_tgl_event_alignment": "protocol/r6_tgl_raw_event_alignment.json",
        "official_source_audit": "baselines/Official_Source_Audit_CN.md",
        "craft_source_snapshots": "scripts/craft_source_snapshots/index.json",
        "windows_wsl2": {
            "windows_cuda": "PASS", "wsl2": "BLOCKED", "gpu": "NVIDIA GeForce RTX 5060 Ti sm_120",
            "recheck": "environment/windows_wsl2_recheck.txt", "assessment": "WSL2_CUDA_Assessment_CN.md",
            "migration_script": "scripts/run_linux_gpu_legacy_baselines.sh",
            "data_and_source_staging": "scripts/stage_r6_to_linux.sh",
            "staging_check": "logs/gpu_migration_staging_script_validation.log",
            "windows_resume_script": "scripts/resume_craft_after_host_restart.ps1",
        },
        "recovery_attempts": [
            {"stage": "CRAFT dependency install", "status": "FAIL", "log": "logs/install_craft_deps.log",
             "recovery": "Built the legacy wheel and installed from the local wheelhouse."},
            {"stage": "CRAFT CUDA download", "status": "PASS", "log": "logs/download_craft_torch_resume_parallel.log",
             "recovery": "Resumed official byte ranges and verified the publisher SHA-256."},
            {"stage": "ENS startup", "status": "FAIL", "log": "logs/ens_tgat_wikipedia_TGAT_training.log",
             "recovery": "Created missing log directory. The retry entered the curriculum training loop."},
            {"stage": "ENS GPU contention", "status": "INCONCLUSIVE", "log": "logs/ens_wikipedia_serialization.json",
             "recovery": "Serialized ENS after the CRAFT GPU stages."},
            {"stage": "Linux ATNSF Python download", "status": "FAIL", "log": "logs/linux_vm_python_envs.log",
             "recovery": "Retried CPython 3.12.10 with native TLS and verified the independent venv."},
            {"stage": "CurNM C++ sampler probe", "status": "FAIL", "log": "logs/linux_vm_curnm_real_sampler_probe.log",
             "recovery": "Parsed integral IDs encoded as decimals and verified strict history on retry."},
            {"stage": "CRAFT shared candidate diagnostic CLI", "status": "PASS",
             "log": "logs/craft_shared_candidate_lookup_recheck.log",
             "recovery": "Converted numeric JSON arguments to CLI strings and replayed the saved ranks."},
        ],
    }
    (ROOT / "audit.json").write_text(json.dumps(report, indent=2), encoding="utf-8")


def update_native_report(native, native_audit):
    if not native_audit:
        return
    path = ROOT / "R6_Final_Report.md"
    body = path.read_text(encoding="utf-8")
    for method in ("CurNM", "ATNSF"):
        states = native_audit.get(method.lower())
        if states is None:
            continue
        labels = {"wikipedia": "Wikipedia", "reddit": "Reddit", "lastfm": "LastFM"}
        counts = "、".join(f"{label} {len(states.get(dataset, {}).get('verified_seeds', []))}/3"
                           for dataset, label in labels.items())
        passed = {dataset for dataset, state in states.items() if state['status'] == 'PASS'}
        status = "PASS" if passed == {name for name, _ in NATIVE_DATASETS.values()} else "INCONCLUSIVE"
        summary = (f"| {method} 原方法 GPU 轨道 | {status} | TGN 正式测试已核验种子 {counts}。"
                   "运行回执见 `audit.json`。 |")
        body, updated = re.subn(rf"(?m)^\| {method} 原方法 GPU 轨道 \|[^\n]+$", lambda _: summary, body)
        if updated != 1:
            raise ValueError(f"Expected one {method} status row in {path}")
    heading = "## CurNM 与 ATNSF TGN 原方法测试结果"
    lines = [heading, "", "AP 与 ROC AUC 来自各发布方法的原生采样、验证选模和聚合规则。",
             "共同候选的 MRR、Hits@K 和逐查询秩留待受控轨道评估。", "",
             "| 数据集 | 方法 | 种子 | 测试负采样 | 查询组 | AP | ROC AUC |",
             "|---|---|---:|---|---|---:|---:|"]
    for row in native:
        lines.append(f"| {row['dataset']} | {row['method']} | {row['seed']} | {row['candidate']} | {row['group']} | "
                     f"{row['average_precision']:.4f} | {row['roc_auc']:.4f} |")
    section = "\n".join(lines) + "\n\n"
    if heading in body:
        body = re.sub(rf"(?ms)^{heading}\n.*?(?=^## |\Z)", lambda _: section, body)
    else:
        body = body.replace("## 受控协议和外部确认", section + "## 受控协议和外部确认", 1)
    path.write_text(body, encoding="utf-8")


if __name__ == "__main__":
    official = list(official_rows())
    ens = list(official_ens_rows())
    native, native_audit = collect_native_archives(ROOT)
    auxiliary, gates, pairs = r4_rows()
    export_csv("all_results.csv", RESULT_FIELDS, [*official, *ens, *native, *auxiliary])
    export_csv("paired_statistics.csv", PAIR_FIELDS, pairs)
    export_csv("gate_metrics.csv", GATE_FIELDS, gates)
    save_audit(official, ens, native_audit, gates, pairs)
    update_ens_report(ens)
    update_native_report(native, native_audit)
    write_integrity()

