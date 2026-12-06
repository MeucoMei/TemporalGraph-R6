"""Verify returned CurNM and ATNSF archives and read their native test metrics."""
import csv
import hashlib
import math
import re
import tarfile


SEEDS = (0, 1, 2)
METHODS = {"curnm": "CurNM", "atnsf": "ATNSF"}
DATASETS = {"wiki": ("wikipedia", 157474), "reddit": ("reddit", 672447), "lastfm": ("lastfm", 1293103)}
CUR_TESTS = {"rand": ("random", ""), "hist": ("historical", "hist_"),
             "half_hist": ("half_historical", "half_hist_"), "indu": ("inductive", "indu_")}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def archive_text(archive, path):
    with archive.extractfile(path) as stream:
        return stream.read().decode("utf-8")


def native_result(method, dataset, seed, candidate, group, ap, auc, model_hash, **extra):
    ap, auc = float(ap), float(auc)
    require(all(0 <= metric <= 1 for metric in (ap, auc)), f"Invalid {method} test AP or AUC")
    return {"track": "official_native_tgn", "dataset": DATASETS[dataset][0], "method": method,
            "arm": "TGN", "seed": seed, "phase": "test", "candidate": candidate,
            "group": group, "average_precision": ap, "roc_auc": auc,
            "model_sha256": model_hash, "status": "PASS", **extra}


def cur_test_rows(archive, dataset, seed, model_hash):
    label = dataset.upper()
    identity = f"{label}-TGN_R6_seed{seed}"
    path = f"official/CurNM/saved_results/{identity}.csv"
    records = list(csv.DictReader(archive_text(archive, path).splitlines()))
    require(len(records) == 1, f"Expected one result for {identity}")
    result = records[0]
    require((result["dataset"], result["method"], result["train_neg"], result["params"]) ==
            (label, f"TGN_R6_seed{seed}", "CurNM", f"seed={seed}"), f"Wrong identity in {path}")
    logs = [member for member in archive.getmembers() if member.isfile()
            and member.name.startswith(f"official/CurNM/logs/{identity}-CurNM-") and member.name.endswith(".log")]
    require(len(logs) == 1, f"Expected one source log for {identity}")
    log = archive_text(archive, logs[0])
    require("Loading model at epoch " in log, f"No validation-selected model load for {identity}")
    for prefix, (sampler, log_prefix) in CUR_TESTS.items():
        for group, tag in (("all_nodes", "test"), ("new_nodes", "ntest")):
            scores = tuple(result[f"{prefix}_{tag}_{metric}"] for metric in ("ap", "auc"))
            log_metrics = re.findall(rf"\b{log_prefix}{tag}_ap: (\d\.\d{{4}}), "
                                     rf"{log_prefix}{tag}_auc: (\d\.\d{{4}})", log)
            require(log_metrics == [scores], f"Result and source log disagree for {identity} {sampler} {group}")
            yield native_result("CurNM", dataset, seed, sampler, group, *scores, model_hash)


def atnsf_test_row(log, dataset, seed, model_hash):
    history = 0.5 if dataset == "lastfm" else 0.1
    identity = (f"prefix='R6_seed{seed}'", f"seed={seed}", f"data='{dataset}'", "epochs=100", "bsize=200",
                "patience=20", "eval_negative_sample_strategy='legacy'", "eval_history_ratio=0.5",
                f"train_history_ratio={history}", "loss_type='softmax'", "test_only=False")
    args = re.findall(r"(?m)^Namespace\((.+)\)$", log)
    require(len(args) == 1 and set(identity).issubset(args[0].split(", ")), f"Wrong ATNSF configuration for seed {seed}")
    samples = re.findall(r"(?m)^num edges: (\d+)$", log)
    edges = DATASETS[dataset][1]
    require(samples == [str(edges)], f"Wrong ATNSF test dataset size for {dataset} seed {seed}")
    test = re.findall(r"(?m)^\s*test: AP:(\d\.\d{4}) AUC:(\d\.\d{4})$", log)
    require(len(test) == 1 and "loading saved checkpoint and testing model..." in log,
            f"Missing ATNSF checkpoint test for seed {seed}")
    epochs = re.findall(r"(?m)^epoch (\d+) \(async pipeline\):$", log)
    times = re.findall(r"(?m)^  train epoch time: (\d+\.\d+)s$", log)
    require(epochs == list(map(str, range(len(times)))) and 0 < len(times) <= 100,
            f"Missing or unordered ATNSF training timings for seed {seed}")
    return native_result("ATNSF", dataset, seed, "legacy_half_historical", "all_nodes", *test[0], model_hash,
                         queries=edges - math.ceil(edges * (0.70 + 0.15)),
                         train_seconds=round(sum(map(float, times)), 2))


def verify_seed_receipt(archive, key, dataset, seed):
    method = METHODS[key]
    label = dataset.upper() if key == "curnm" else dataset
    receipt = f"checkpoints/linux_native/{method}_{label}_seed{seed}.done"
    entries = {}
    for line in archive_text(archive, receipt).splitlines():
        match = re.fullmatch(r"([0-9a-f]{64})  /native/(.+)", line)
        require(match is not None, f"Malformed hash entry in {receipt}")
        expected, path = match.groups()
        require(path not in entries, f"Repeated entry in {receipt}: {path}")
        with archive.extractfile(path) as stream:
            require(hashlib.file_digest(stream, "sha256").hexdigest() == expected, f"Artifact hash mismatch: {path}")
        entries[path] = expected
    log = [path for path in entries if re.fullmatch(rf"logs/{method}_TGN_{label}_seed{seed}_\d{{8}}_\d{{6}}\.log", path)]
    require(len(log) == 1, f"Missing seed log in {receipt}")
    if key == "curnm":
        model = [path for path in entries if re.fullmatch(
            rf"official/CurNM/saved_models/{label}_CurNM_TGN_R6_seed{seed}_\d+\.\d+\.pth", path)]
        require(len(model) == 1, f"Missing CurNM model in {receipt}")
        return list(cur_test_rows(archive, dataset, seed, entries[model[0]]))
    model = f"official/ATNSF/models/tgn-async/R6_seed{seed}-{dataset}"
    require(model + ".pt" in entries, f"Missing ATNSF model in {receipt}")
    if model + "-mem.pt" in archive.getnames():
        require(model + "-mem.pt" in entries, f"Unverified optional ATNSF graph memory in {receipt}")
    return [atnsf_test_row(archive_text(archive, log[0]), dataset, seed, entries[model + ".pt"])]


def read_archive(root, path, key, dataset):
    tokens = path.with_suffix(".tar.sha256").read_text(encoding="ascii").split()
    require(len(tokens) == 2 and tokens[1] == path.name, f"Wrong SHA-256 sidecar for {path.name}")
    with path.open("rb") as stream:
        require(hashlib.file_digest(stream, "sha256").hexdigest() == tokens[0], f"Bad archive hash for {path.name}")
    with tarfile.open(path, "r:") as archive:
        stage = key if dataset == "wiki" else f"{key}_{dataset}"
        terminal = archive_text(archive, f"environment/{stage}_lab_terminal_state.txt").splitlines()
        method = METHODS[key]
        label = dataset.upper() if key == "curnm" else dataset
        receipts = set(archive.getnames())
        seeds = [seed for seed in SEEDS if f"checkpoints/linux_native/{method}_{label}_seed{seed}.done" in receipts]
        rows = [row for seed in seeds for row in verify_seed_receipt(archive, key, dataset, seed)]
    require(f"checked_completion_receipts={len(seeds)}" in terminal, f"Incorrect remote receipt count for {stage}")
    completed = seeds == list(SEEDS) and terminal[0].startswith("exited 0 ") and "status=RECEIPTS_READY" in terminal
    return rows, {"status": "PASS" if completed else "INCONCLUSIVE", "verified_seeds": seeds,
                  "archive": path.relative_to(root).as_posix(), "archive_sha256": tokens[0],
                  "terminal_state": terminal[0]}


def collect_native_archives(root):
    """Read archives in place to preserve the Linux logs with colons in their names."""
    rows, audit = [], {}
    for key in METHODS:
        for dataset in DATASETS:
            returns = root / "transfer" / "lab_returns"
            archives = sorted(returns.glob(f"{key}_{dataset}_return_*.tar"))
            if archives:
                require(len(archives) == 1, f"Multiple final returns for {key} {dataset}; verify the authoritative archive")
                results, state = read_archive(root, archives[0], key, dataset)
            else:
                partials = sorted(returns.glob(f"{key}_{dataset}_partial_return_*.tar"))
                if not partials:
                    continue
                results = []
                for path in partials:
                    snapshot, state = read_archive(root, path, key, dataset)
                    require(all(result in snapshot for result in results),
                            f"Completed seeds are missing or changed in {path.name}")
                    results = snapshot
            rows.extend(results)
            audit.setdefault(key, {})[DATASETS[dataset][0]] = state
    return rows, audit
