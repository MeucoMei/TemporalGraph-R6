#!/usr/bin/env python3
"""Build human-readable, hash-auditable summaries from the frozen R6 RP-NS run."""
from pathlib import Path
from datetime import datetime, timezone
import csv
import hashlib
import json
import math
import re
import statistics
import sys

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "/home/book/temporalgraph-r6-20261207/rpns_comparison")
DATASETS = ["Wikipedia", "LastFM"]
METHODS = ["static_degree", "fixed_50pct", "rpns90_global", "rpns50_pool"]
CANDIDATES = ["ordinary", "difficult"]
METRICS = ["mrr", "hits1", "hits3", "hits10"]
METHOD_LABELS = {
    "static_degree": "静态累计交互匹配",
    "fixed_50pct": "TAM（固定50%动态匹配）",
    "rpns90_global": "RP-NS90 global",
    "rpns50_pool": "RP-NS50 pool",
}
CANDIDATE_LABELS = {"ordinary": "普通候选", "difficult": "困难候选"}
EXPECTED_QUERIES = {"Wikipedia": 1632, "LastFM": 18000}


def jread(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def elapsed_seconds(path):
    text = Path(path).read_text(encoding="utf-8", errors="replace")
    match = re.search(r"Elapsed \(wall clock\) time \(h:mm:ss or m:ss\):\s*([0-9:.]+)", text)
    if not match:
        raise ValueError(f"elapsed wall time missing: {path}")
    parts = [float(x) for x in match.group(1).split(":")]
    if len(parts) == 3:
        return parts[0] * 3600 + parts[1] * 60 + parts[2]
    if len(parts) == 2:
        return parts[0] * 60 + parts[1]
    return parts[0]


def timestamp_utc(value):
    value = value.strip().replace("Z", "+00:00")
    return datetime.fromisoformat(value)


def memory_mib(value):
    token = value.strip().split("/", 1)[0].strip()
    match = re.fullmatch(r"([0-9.]+)\s*([KMGT]?i?B)?", token, re.I)
    if not match:
        return None
    number = float(match.group(1))
    unit = (match.group(2) or "B").lower()
    scales = {"b": 1 / 1048576, "kb": 1 / 1024, "kib": 1 / 1024,
              "mb": 1, "mib": 1, "gb": 1024, "gib": 1024,
              "tb": 1024 * 1024, "tib": 1024 * 1024}
    return number * scales.get(unit, 1 / 1048576)


def resource_summary(status):
    wall = elapsed_seconds(status["time"])
    cpu_rows = []
    peak_ram = 0.0
    with open(status["cpu_samples"], newline="", encoding="utf-8", errors="replace") as stream:
        for row in csv.reader(stream):
            if len(row) < 3 or row[0].lower().startswith("timestamp"):
                continue
            try:
                stamp = timestamp_utc(row[0])
                cpu = float(row[1].strip().rstrip("%"))
            except (ValueError, TypeError):
                continue
            mem = memory_mib(row[2])
            if mem is not None:
                peak_ram = max(peak_ram, mem)
            cpu_rows.append((stamp, cpu))
    core_seconds = 0.0
    for (t0, c0), (t1, c1) in zip(cpu_rows, cpu_rows[1:]):
        dt = (t1 - t0).total_seconds()
        if dt > 0:
            core_seconds += (c0 + c1) / 200.0 * dt

    gpu_values, gpu_mem = [], []
    with open(status["gpu_samples"], newline="", encoding="utf-8", errors="replace") as stream:
        for row in csv.reader(stream):
            if len(row) < 4:
                continue
            try:
                gpu_values.append(float(row[1].strip().rstrip("%")))
                gpu_mem.append(float(row[2].strip()))
            except ValueError:
                continue
    return {
        "wall_seconds": wall,
        "cpu_core_hours_sampled": core_seconds / 3600.0,
        "cpu_sample_count": len(cpu_rows),
        "ram_peak_gib": peak_ram / 1024.0,
        "gpu_avg_util_pct": statistics.mean(gpu_values) if gpu_values else None,
        "gpu_peak_memory_gib": max(gpu_mem) / 1024.0 if gpu_mem else None,
        "gpu_sample_count": len(gpu_values),
        "gpu_device_hours": wall / 3600.0,
        "gpu_utilization_weighted_hours": wall * (statistics.mean(gpu_values) if gpu_values else 0.0) / 360000.0,
    }


def log_times(status):
    text = Path(status["log"]).read_text(encoding="utf-8", errors="replace")
    start = re.search(r"^start_utc=(.+)$", text, re.M)
    end = re.search(r"^end_utc=(.+)$", text, re.M)
    return (timestamp_utc(start.group(1)) if start else None,
            timestamp_utc(end.group(1)) if end else None)


def find_status(dataset, phase, method, seed):
    paths = sorted((OUT / "status").glob(f"{dataset}_{phase}_{method}_seed{seed}_gpu*.json"))
    if len(paths) != 1:
        raise AssertionError(f"expected exactly one {phase} status for {dataset}/{method}/seed{seed}; got {paths}")
    obj = jread(paths[0])
    if obj.get("exit_code") != 0:
        raise AssertionError(f"nonzero status: {paths[0]}: {obj}")
    return obj


metric_rows = []
for dataset in DATASETS:
    stats = jread(OUT / dataset / "statistics.json")
    if stats.get("status") != "COMPLETE":
        raise AssertionError(f"analysis incomplete: {dataset}")
    metric_rows.extend(stats["metrics"])

# One success receipt and one immutable rank file per new model; no old model is rescored.
fit_records, score_records, pilot_records = [], [], []
all_starts, all_ends = [], []
for dataset in DATASETS:
    lock = jread(OUT / dataset / "validation_lock.json")
    if lock.get("status") != "RPNS_VALIDATION_LOCK" or lock.get("selection_uses_test") is not False:
        raise AssertionError(f"invalid validation lock: {dataset}")
    lock_sha = sha(OUT / dataset / "validation_lock.json")
    for method in ["rpns90_global", "rpns50_pool"]:
        for seed in range(3):
            fit_status = find_status(dataset, "fit", method, seed)
            fit_receipt_path = OUT / dataset / method / f"seed{seed}" / "fit_receipt.json"
            fit_receipt = jread(fit_receipt_path)
            if fit_receipt.get("status") != "FIT_AND_VALIDATION_COMPLETE":
                raise AssertionError(f"fit not complete: {fit_receipt_path}")
            lock_entry = lock["methods"][method][str(seed)]
            if sha(fit_receipt_path) != lock_entry["fit_receipt_sha256"]:
                raise AssertionError(f"fit receipt not bound by lock: {fit_receipt_path}")
            if fit_receipt.get("checkpoint_sha256") != lock_entry["checkpoint_sha256"]:
                raise AssertionError(f"checkpoint not bound by lock: {fit_receipt_path}")
            fit_cost = resource_summary(fit_status)
            start, end = log_times(fit_status)
            if start: all_starts.append(start)
            if end: all_ends.append(end)
            fit_records.append({
                "dataset": dataset, "method": method, "seed": seed,
                "epochs": len(fit_receipt["epochs"]), "best_epoch_1based": fit_receipt["best_epoch"] + 1,
                "fit_receipt_sha256": sha(fit_receipt_path),
                "sampler_hours": sum(e.get("sampler_s", 0.0) for e in fit_receipt["epochs"]) / 3600.0,
                "train_validation_device_hours": sum(e.get("train_s", 0.0) + e.get("validation_s", 0.0) for e in fit_receipt["epochs"]) / 3600.0,
                "contract_sha256": fit_receipt["identity"]["contract_sha256"],
                "checkpoint_sha256": fit_receipt["checkpoint_sha256"],
                **fit_cost,
            })

            score_status = find_status(dataset, "score", method, seed)
            score_receipt_path = OUT / dataset / method / f"seed{seed}" / "test_receipt.json"
            rank_path = OUT / dataset / method / f"seed{seed}" / "test_ranks.npz"
            score_receipt = jread(score_receipt_path)
            if score_receipt.get("status") != "FORMAL_TEST_COMPLETE":
                raise AssertionError(f"test score incomplete: {score_receipt_path}")
            if score_receipt.get("queries") != EXPECTED_QUERIES[dataset]:
                raise AssertionError(f"unexpected test query count: {score_receipt_path}")
            if score_receipt.get("validation_lock_sha256") != lock_sha:
                raise AssertionError(f"test receipt not bound to locked validation: {score_receipt_path}")
            if score_receipt.get("checkpoint_sha256") != fit_receipt.get("checkpoint_sha256"):
                raise AssertionError(f"test checkpoint differs from locked fit: {score_receipt_path}")
            if sha(rank_path) != score_receipt.get("ranks_sha256"):
                raise AssertionError(f"test rank hash mismatch: {rank_path}")
            score_cost = resource_summary(score_status)
            start, end = log_times(score_status)
            if start: all_starts.append(start)
            if end: all_ends.append(end)
            score_records.append({
                "dataset": dataset, "method": method, "seed": seed,
                "queries": score_receipt["queries"], "test_seconds": score_receipt["test_seconds"],
                "validation_lock_sha256": lock_sha,
                "checkpoint_sha256": score_receipt["checkpoint_sha256"],
                "ranks_sha256": score_receipt["ranks_sha256"],
                "rank_file_size_bytes": rank_path.stat().st_size,
                **score_cost,
            })

if len(fit_records) != 12 or len(score_records) != 12:
    raise AssertionError("expected 12 fits and 12 one-time test scores")
for dataset in DATASETS:
    for method in ["rpns90_global", "rpns50_pool"]:
        paths = sorted((OUT / "status").glob(f"{dataset}_pilot_{method}_seed0_gpu*.json"))
        if len(paths) != 1:
            raise AssertionError(f"expected exactly one required pilot: {dataset}/{method}")
        status = jread(paths[0])
        if status.get("exit_code") != 0:
            raise AssertionError(f"pilot failed: {paths[0]}")
        pilot_records.append({"dataset": dataset, "method": method, **resource_summary(status)})
if len(pilot_records) != 4:
    raise AssertionError("expected four successful pilot replays")
claims = list((OUT / "status").glob("score_claim_*"))
if len(claims) != 12:
    raise AssertionError(f"expected 12 unique score claims; got {len(claims)}")

# Complete per-seed table and mean/sample-SD across three independent seeds.
metric_summary = []
for dataset in DATASETS:
    for method in METHODS:
        for candidate in CANDIDATES:
            rows = [r for r in metric_rows if r["dataset"] == dataset and r["method"] == method and r["candidate"] == candidate]
            if len(rows) != 3:
                raise AssertionError(f"expected 3 independent seeds: {dataset}/{method}/{candidate}")
            rows.sort(key=lambda x: x["seed"])
            item = {"dataset": dataset, "method": method, "candidate": candidate,
                    "mrr_seed_values": ";".join(f"{r['mrr']:.9f}" for r in rows)}
            for metric in METRICS:
                vals = [r[metric] for r in rows]
                item[f"{metric}_mean"] = statistics.mean(vals)
                item[f"{metric}_sd"] = statistics.stdev(vals)
            metric_summary.append(item)

# Machine-readable files.
with open(OUT / "per_seed_metrics.csv", "w", newline="", encoding="utf-8") as stream:
    columns = ["dataset", "method", "seed", "candidate", *METRICS]
    writer = csv.DictWriter(stream, fieldnames=columns)
    writer.writeheader()
    writer.writerows({k: r[k] for k in columns} for r in sorted(metric_rows, key=lambda r: (DATASETS.index(r["dataset"]), METHODS.index(r["method"]), CANDIDATES.index(r["candidate"]), r["seed"])))
with open(OUT / "metric_summary.csv", "w", newline="", encoding="utf-8") as stream:
    writer = csv.DictWriter(stream, fieldnames=list(metric_summary[0]))
    writer.writeheader(); writer.writerows(metric_summary)
with open(OUT / "compute_cost.csv", "w", newline="", encoding="utf-8") as stream:
    all_cost_rows = ([{"phase": "pilot", **r} for r in pilot_records]
                     + [{"phase": "fit", **r} for r in fit_records]
                     + [{"phase": "score", **r} for r in score_records])
    columns = sorted({k for row in all_cost_rows for k in row})
    writer = csv.DictWriter(stream, fieldnames=columns)
    writer.writeheader(); writer.writerows(all_cost_rows)

combined = jread(OUT / "combined.json")
if combined.get("status") != "COMPLETE" or combined.get("holm_family") != 12:
    raise AssertionError("combined Holm family incomplete")

def fmt_mean_sd(row, metric):
    return f"{row[metric + '_mean']:.4f} ± {row[metric + '_sd']:.4f}"

def fmt_ci(values):
    return f"[{values[0]:.4f}, {values[1]:.4f}]"

report = []
report += ["# R6 RP-NS 最后算法对照：锁定测试结果与审计", "",
"## 结论摘要", "",
"- 完成 Wikipedia 与 LastFM 的 12 次新增正式训练（两种 RP-NS 适配 × 三种子 × 两数据集）；复用已冻结的 TAM 与静态累计交互模型，没有重训基线。",
"- 两数据集验证锁均在测试评分前封存；12 次新测试排名各运行一次，全部成功。原始排名、测试收据、检查点与逐任务日志保留在服务器。",
"- 冻结支持规则在 Wikipedia 的 TAM 对 RP-NS90 三个端点均通过；未在 Wikipedia 对 RP-NS50、或在 LastFM 对任一 RP-NS 适配上获得稳健支持。因此跨两数据集的整体支持判据未通过（`all_hard_supported=false`，`all_ordinary_margins_supported=false`）。",
"- LastFM 仍为 `NOT_CONFIRMED`，未改写原结论。所有反向与不确定结果均保留。",
"",
"## 冻结协议与实现", "",
"- 每数据集：训练/验证/测试规模分别为 Wikipedia 110,232 / 1,345 / 1,632；LastFM 905,172 / 19,648 / 18,000。每训练正样本固定 8 个负样本；每轮负样本槽位分别为 Wikipedia 881,848、LastFM 7,241,368。",
"- 共用 TGN 骨干及训练预算：batch=200、邻居数=10、1 层、2 heads、dropout=0.1、Adam lr=1e-4、最多 50 epoch、patience=5；验证集先以困难候选 MRR 选型，普通 MRR 仅作预登记 tie-break。",
"- 衰减系数只用验证集确定：Wikipedia `0.98`；LastFM `0.95`。全候选网格及冻结 contract 保存在各数据集 contract JSON。",
"- 旧 baseline：`static_degree` = 静态累计交互匹配；`fixed_50pct` = TAM（固定50%动态匹配）。对比中的 `TAM − RP-NS` 用已冻结的 `fixed_50pct` 排名。",
"- RP-NS 源自论文采样思想的受控适配；本次是冻结 R6/TGN 入口上的适配复现，不声称是 RP-NS 官方完整原生训练管线的逐项复刻。",
"",
"## 测试指标：三种子均值 ± 样本标准差", "",
"MRR 与 Hits@K 均按三个独立种子汇总；候选池分普通与困难。完整逐种子值见 `per_seed_metrics.csv` 及数据集 `statistics.json`。", "",
"| 数据集 | 方法 | 候选池 | MRR | Hits@1 | Hits@3 | Hits@10 |", "|---|---|---|---:|---:|---:|---:|"]
for row in metric_summary:
    report.append("| {dataset} | {method} | {candidate} | {mrr} | {h1} | {h3} | {h10} |".format(
        dataset=row["dataset"], method=METHOD_LABELS[row["method"]], candidate=CANDIDATE_LABELS[row["candidate"]],
        mrr=fmt_mean_sd(row,"mrr"), h1=fmt_mean_sd(row,"hits1"), h3=fmt_mean_sd(row,"hits3"), h10=fmt_mean_sd(row,"hits10")))

report += ["", "## 预登记配对统计与 Holm 校正", "",
"效应统一为 `TAM − RP-NS`；`ordinary_margin_2pct` 为预登记 2% 相对优势端点。source CI 为 5,000 次 source-cluster paired bootstrap；crossed CI 为 source cluster × seed 敏感性分析；seed-t CI 展示三个种子的差异不确定性。Holm 校正覆盖两数据集 × 两方法 × 三端点共 12 项。冻结支持判据要求三种子差值全正、source 与 crossed CI 下界均大于 0，且 Holm p<0.05。", "",
"| 数据集 | 对比 | 端点 | 效应 | Source CI | Crossed CI | Seed Δ（0/1/2） | Seed-t CI | p | Holm p | 正向种子 | 冻结支持 |", "|---|---|---|---:|---|---|---|---|---:|---:|---:|---|"]
for c in combined["contrasts"]:
    report.append("| {d} | TAM − {m} | {e} | {eff:+.4f} | {sci} | {cci} | {seeds} | {tci} | {p:.4g} | {ph:.4g} | {npos}/3 | {support} |".format(
        d=c["dataset"], m="RP-NS90" if c["contrast"].endswith("rpns90_global") else "RP-NS50",
        e=c["endpoint"], eff=c["effect"], sci=fmt_ci(c["source_ci"]), cci=fmt_ci(c["crossed_ci"]),
        seeds="; ".join(f"{v:+.4f}" for v in c["seed_effects"]), tci=fmt_ci(c["seed_t_ci"]),
        p=c["p_source"], ph=c["p_holm"], npos=c["positive_seeds"], support="是" if c["robust_support"] else "否"))

report += ["", "### 结果解释", "",
"- Wikipedia：TAM 相对 RP-NS90 的普通 MRR 增益为 +0.0246，困难 MRR +0.0248，预登记 2% margin +0.0287；三种子均为正、source/crossed CI 均排除 0，三个 Holm p 均为 0.0024，符合冻结支持规则。Seed-t CI 仍跨 0，故种子层不确定性如实保留。",
"- Wikipedia：TAM 对 RP-NS50 的普通、困难和 2% margin 均未通过完整稳健判据；例如普通 MRR 效应 +0.0048（Holm p=0.859），困难端点只有 source CI 排除 0，crossed CI 仍跨 0且仅 2/3 种子为正。",
"- LastFM：TAM 对 RP-NS90 的 source-bootstrap 均值差虽为正，跨种子方向混合（2/3 为正），crossed CI 与 seed-t CI 均跨 0，因此不支持稳健优势。",
"- LastFM：RP-NS50 的普通 MRR 点估计略偏 RP-NS50（TAM−RP-NS50 = −0.0010，Holm p=0.859）；困难 MRR 也偏 RP-NS50（−0.0046），但 Holm p=0.118、crossed CI 跨 0且种子方向混合。仍不构成确认性支持。",
"- 合并 12 项 Holm 后，只有 Wikipedia TAM 对 RP-NS90 的三个预登记端点满足完整支持规则；不能据此声称 RP-NS 在两个数据集上总体已被证实或证伪。",
"",
"## 实际计算成本", "",
"逐任务 epoch、选中 epoch、墙钟时间、采样器耗时、CPU/GPU 采样和显存峰值见 `compute_cost.csv`。GPU device-hours 是各任务独占 GPU 的实际墙钟时间求和；利用率加权 GPU-hours 按 `墙钟×实测 GPU 利用率` 汇总。CPU core-hours 由每 5 秒 Docker CPU 采样积分得到，为近似值。", ""]
fit_gpu_hours = sum(r["gpu_device_hours"] for r in fit_records)
score_gpu_hours = sum(r["gpu_device_hours"] for r in score_records)
pilot_gpu_hours = sum(r["gpu_device_hours"] for r in pilot_records)
fit_weighted = sum(r["gpu_utilization_weighted_hours"] for r in fit_records)
score_weighted = sum(r["gpu_utilization_weighted_hours"] for r in score_records)
pilot_weighted = sum(r["gpu_utilization_weighted_hours"] for r in pilot_records)
fit_cpu = sum(r["cpu_core_hours_sampled"] for r in fit_records)
score_cpu = sum(r["cpu_core_hours_sampled"] for r in score_records)
pilot_cpu = sum(r["cpu_core_hours_sampled"] for r in pilot_records)
sampler_hours = sum(r["sampler_hours"] for r in fit_records)
trainval_hours = sum(r["train_validation_device_hours"] for r in fit_records)
score_eval_seconds = sum(r["test_seconds"] for r in score_records)
peak_gpu_mem = max(r["gpu_peak_memory_gib"] or 0 for r in pilot_records + fit_records + score_records)
report += [
    f"- 必要 pilot：4/4（每数据集×方法 20 个训练 batch + 完整验证回放）；累计 {pilot_gpu_hours:.3f} GPU-hours，采样估算 {pilot_cpu:.3f} CPU core-hours。验证衰减网格计算的独立墙钟未单独采集，数值与选型保存在 contract JSON。",
    f"- 正式训练：12/12 任务；累计 {sum(r['epochs'] for r in fit_records)} epoch；逐任务墙钟合计 {fit_gpu_hours:.2f} GPU-hours；采样器计时合计 {sampler_hours:.2f} 小时；训练/验证内循环计时合计 {trainval_hours:.2f} 小时。",
    f"- 测试评分：12/12 一次性评分成功；模型评分函数累计 {score_eval_seconds / 3600:.2f} 小时；外层墙钟合计 {score_gpu_hours:.2f} GPU-hours。",
    f"- Pilot+训练+评分累计设备分配为 {pilot_gpu_hours + fit_gpu_hours + score_gpu_hours:.2f} GPU-hours；利用率加权为 {pilot_weighted + fit_weighted + score_weighted:.2f} GPU-hours。Docker 采样估算 CPU 时间：pilot {pilot_cpu:.2f}、训练 {fit_cpu:.2f}、评分 {score_cpu:.2f} core-hours。最高显存记录 {peak_gpu_mem:.2f} GiB。",
    "- 训练显卡为 NVIDIA RTX 3090；日志显示主要耗时由 CPU 采样器占用，GPU 平均利用率偏低，显存未形成容量瓶颈。",
    "", "### 每个正式拟合的训练轮数与墙钟", "",
    "| 数据集 | 方法 | 种子 | epoch | 最佳 epoch（1起算） | 墙钟小时 | Sampler 小时 | GPU 平均利用率 | GPU 峰值显存 GiB |",
    "|---|---|---:|---:|---:|---:|---:|---:|---:|"]
for r in fit_records:
    util = "NA" if r["gpu_avg_util_pct"] is None else f"{r['gpu_avg_util_pct']:.1f}%"
    mem = "NA" if r["gpu_peak_memory_gib"] is None else f"{r['gpu_peak_memory_gib']:.2f}"
    report.append(f"| {r['dataset']} | {METHOD_LABELS[r['method']]} | {r['seed']} | {r['epochs']} | {r['best_epoch_1based']} | {r['wall_seconds']/3600:.2f} | {r['sampler_hours']:.2f} | {util} | {mem} |")

span = None
if all_starts and all_ends:
    span = (max(all_ends) - min(all_starts)).total_seconds()
report += ["", "## 审计与保留", "",
"- `audit/test_release_gate.json` 记录了两验证锁的哈希核验、12 份拟合收据核验及测试释放时间；测试收据逐一绑定验证锁 SHA-256、最佳 checkpoint SHA-256 和测试排名 SHA-256。",
"- 每个测试排名只评分一次；`status/score_claim_*` 防止重复调用。没有重新评分旧 TAM/静态累计交互模型。",
"- 原始 `test_ranks.npz`、checkpoint 与完整逐秒 GPU/CPU/墙钟日志留在服务器输出根；GitHub 只同步代码、摘要指标、统计结果和审计哈希，不上传测试排名原始数组。",
"- 历史 LastFM `NOT_CONFIRMED` 结论原样保留；本报告为最后一项 RP-NS 对照，不启动扩展实验。",
]
if span is not None:
    report.append(f"- 从首个正式拟合记录到最后评分记录的日志跨度：{span/3600:.2f} 小时（这是整个正式运行区间，不等同于 GPU-hours）。")
report += ["", "## 文件", "", "- `Wikipedia/statistics.json`、`LastFM/statistics.json`：逐种子测试指标、配对统计。", "- `combined.json`：12 项联合 Holm 校正和冻结支持标志。", "- `metric_summary.csv`：三种子均值/样本标准差。", "- `per_seed_metrics.csv`：所有种子 MRR 与 Hits@K 原值。", "- `compute_cost.csv`：逐拟合/评分资源与耗时。", "- `execution_audit.json`：锁、收据、排名散列、任务状态、运行环境与汇总成本。", ""]
(OUT / "REPORT_CN.md").write_text("\n".join(report), encoding="utf-8")

lock_info = {d: {"path": str(OUT/d/"validation_lock.json"), "sha256": sha(OUT/d/"validation_lock.json"), "selection_uses_test": jread(OUT/d/"validation_lock.json")["selection_uses_test"]} for d in DATASETS}
score_audit = []
for r in sorted(score_records, key=lambda x: (DATASETS.index(x["dataset"]), x["method"], x["seed"])):
    status = find_status(r["dataset"], "score", r["method"], r["seed"])
    score_audit.append({"dataset": r["dataset"], "method": r["method"], "seed": r["seed"], "exit_code": status["exit_code"], "queries": r["queries"], "test_seconds": r["test_seconds"], "test_rank_sha256": r["ranks_sha256"], "test_rank_bytes": r["rank_file_size_bytes"], "test_receipt_sha256": sha(OUT/r["dataset"]/r["method"]/f"seed{r['seed']}"/"test_receipt.json"), "validation_lock_sha256": r["validation_lock_sha256"]})
sample_receipt = jread(OUT/"Wikipedia"/"rpns90_global"/"seed0"/"fit_receipt.json")
gate_path = OUT/"audit"/"test_release_gate.json"
audit = {
    "status": "COMPLETE", "generated_utc": datetime.now(timezone.utc).isoformat(),
    "experiment": "R6 RP-NS final algorithm comparison",
    "frozen_validation_locks": lock_info,
    "test_release_gate_sha256": sha(gate_path),
    "validation_locks_verified_before_test": True,
    "pilot_count": len(pilot_records), "fit_count": len(fit_records), "test_score_count": len(score_records),
    "test_scores_all_exit_0": True, "unique_score_claim_count": len(claims),
    "no_old_baselines_rescored": True, "combined_holm_family": combined["holm_family"],
    "combined_all_hard_supported": combined["all_hard_supported"],
    "combined_all_ordinary_margins_supported": combined["all_ordinary_margins_supported"],
    "pilot_cost": {"device_gpu_hours": pilot_gpu_hours, "utilization_weighted_gpu_hours": pilot_weighted, "cpu_core_hours_sampled": pilot_cpu},
    "fit_cost": {"epochs_total": sum(r["epochs"] for r in fit_records), "device_gpu_hours": fit_gpu_hours, "utilization_weighted_gpu_hours": fit_weighted, "cpu_core_hours_sampled": fit_cpu, "sampler_hours": sampler_hours, "train_validation_inner_hours": trainval_hours},
    "score_cost": {"device_gpu_hours": score_gpu_hours, "utilization_weighted_gpu_hours": score_weighted, "cpu_core_hours_sampled": score_cpu, "model_test_seconds_total": score_eval_seconds},
    "all_gpu_device_hours": pilot_gpu_hours + fit_gpu_hours + score_gpu_hours,
    "max_gpu_memory_gib": peak_gpu_mem,
    "run_span_seconds_from_logs": span,
    "r6_training_config": {"batch": 200, "neighbors": 10, "layers": 1, "heads": 2, "dropout": 0.1, "lr": 0.0001, "max_epochs": 50, "patience": 5, "negatives_per_positive": 8},
    "selected_decay": {"Wikipedia": 0.98, "LastFM": 0.95},
    "container_image_digest": "sha256:7693a9e0f67b5d94d15d694bbbc2fe4a8492f0de4186c3eb5a59f1f85ec8189a",
    "frozen_engine_hashes": sample_receipt["identity"]["frozen_engine"],
    "adapter_hashes": sample_receipt["identity"]["adapter"],
    "test_rank_files_uploaded_to_github": False,
    "historical_lastfm_conclusion": "NOT_CONFIRMED (unchanged)",
    "fit_jobs": fit_records,
    "pilot_jobs": pilot_records,
    "score_jobs": score_audit,
}
(OUT / "execution_audit.json").write_text(json.dumps(audit, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print(json.dumps({"status": audit["status"], "fit_count": len(fit_records), "score_count": len(score_records), "fit_gpu_hours": fit_gpu_hours, "score_gpu_hours": score_gpu_hours, "sampler_hours": sampler_hours, "fit_cpu_core_hours_sampled": fit_cpu, "score_cpu_core_hours_sampled": score_cpu, "report": str(OUT/"REPORT_CN.md"), "max_gpu_memory_gib": peak_gpu_mem}, ensure_ascii=False, indent=2))
