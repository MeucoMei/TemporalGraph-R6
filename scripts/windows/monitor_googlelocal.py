
"""Read the official GoogleLocal logs and sample board-wide NVIDIA metrics."""
import argparse
from bisect import bisect_right
import csv
from datetime import datetime, timedelta
import json
from pathlib import Path
import re
import statistics
import subprocess
import time

ROOT = Path(__file__).resolve().parent.parent
LOGS = ROOT / "official" / "CRAFT" / "logs" / "GoogleLocal" / "CRAFT"
CHECKPOINTS = ROOT / "checkpoints" / "craft" / "GoogleLocal" / "CRAFT"
GPU_SAMPLES = ROOT / "GoogleLocal_GPU_Telemetry.csv"
EPOCHS = ROOT / "GoogleLocal_Epoch_Telemetry.csv"
STATUS = ROOT / "GoogleLocal_Live_Status.md"
STAMP_FORMAT = "%Y-%m-%d %H:%M:%S,%f"
EPOCH_PATTERN = re.compile(
    r"R6 epoch=(\d+) train_seconds=([\d.]+) sampling_seconds=([\d.]+) "
    r"peak_allocated_bytes=(\d+) peak_reserved_bytes=(\d+)"
)
MIB = 1024 ** 2
LIMIT, PATIENCE = 200, 15


def replace(path, produce):
    temporary = path.with_suffix(".tmp")
    with temporary.open("w", encoding="utf-8", newline="") as stream:
        produce(stream)
    for attempt in range(3):
        try:
            temporary.replace(path)
            return
        except PermissionError:
            if attempt == 2:
                raise
            time.sleep(0.2)


def epoch_records(seed):
    records = {}
    for path in sorted(LOGS.glob(f"r6_CRAFT_seed{seed}_*/*.log")):
        validation = None
        saved = False
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            if " - validate mrr, " in line:
                validation = float(line.rsplit(", ", 1)[1])
                saved = False
            elif " - save model " in line:
                saved = True
            elif match := EPOCH_PATTERN.search(line):
                raw_epoch, train, sampling, allocated, reserved = match.groups()
                end = datetime.strptime(line[:23], STAMP_FORMAT).astimezone()
                records[int(raw_epoch)] = (end, float(train), float(sampling), validation, saved,
                                           int(allocated) / MIB, int(reserved) / MIB)
    return sorted(records.items())


def read_samples():
    if not GPU_SAMPLES.is_file():
        return []
    with GPU_SAMPLES.open(encoding="utf-8", newline="") as stream:
        return [(datetime.fromisoformat(row["sampled_at"]), int(row["device_utilization_pct"]),
                 int(row["device_used_mib"]), int(row["device_total_mib"])) for row in csv.DictReader(stream)]


def sample_gpu():
    command = ["nvidia-smi", "-i", "0", "--query-gpu=utilization.gpu,memory.used,memory.total",
               "--format=csv,noheader,nounits"]
    result = subprocess.check_output(command, text=True, timeout=6,
                                     creationflags=subprocess.CREATE_NO_WINDOW)
    sample = (datetime.now().astimezone(), *map(int, next(csv.reader(result.splitlines()))))
    with GPU_SAMPLES.open("a", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        if stream.tell() == 0:
            writer.writerow(("sampled_at", "device_utilization_pct", "device_used_mib", "device_total_mib"))
        writer.writerow(sample)
    return sample


def complete_seeds():
    seeds = set()
    for path in CHECKPOINTS.glob("*/complete.json"):
        seed = int(re.search(r"CRAFT_seed(\d+)_", path.parent.name)[1])
        try:
            record = json.loads(path.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError):
            continue
        if record.get("exit_code") == 0 and record.get("status") == "PASS":
            seeds.add(seed)
    return seeds


def export_epochs(all_runs, samples):
    stamps = [item[0] for item in samples]

    def write(stream):
        writer = csv.writer(stream)
        writer.writerow(("run_number", "cli_seed", "epoch", "finished_at", "train_seconds",
                         "sampling_seconds", "previous_to_current_wall_seconds", "validation_mrr",
                         "best_checkpoint_updated", "training_peak_allocated_mib", "training_peak_reserved_mib",
                         "gpu_sample_count", "device_mean_utilization_pct", "device_peak_used_mib"))
        for seed, records in all_runs.items():
            previous = None
            for epoch, record in records:
                end, train, sampling, validation, saved, allocated, reserved = record
                wall = (end - previous).total_seconds() if previous else None
                if wall is not None and (wall <= 0 or wall >= max(600, train * 3)):
                    wall = None
                start = previous if wall is not None else end - timedelta(seconds=train)
                sampled = samples[bisect_right(stamps, start):bisect_right(stamps, end)]
                writer.writerow((seed + 1, seed, epoch, end.isoformat(), train, sampling, wall, validation, saved,
                                 allocated, reserved, len(sampled),
                                 round(statistics.mean(row[1] for row in sampled), 2) if sampled else None,
                                 max(row[2] for row in sampled) if sampled else None))
                previous = end
    replace(EPOCHS, write)


def status_text(runs, complete, sample):
    current = next((seed for seed in range(3) if seed not in complete), None)
    lines = ["# GoogleLocal CRAFT 实时监测", "",
             f"更新于 {datetime.now().astimezone().isoformat(timespec='seconds')}，按新加坡时间显示。",
             "种子 1、2、3 分别对应程序参数 `--seed 0`、`--seed 1`、`--seed 2`。",
             "GPU 数值为整卡采样。训练进程自身的显存峰值见逐轮 CSV。",
             "", f"{sample[0].strftime('%H:%M:%S')} 采样的 GPU 利用率 **{sample[1]}%**，显存 **{sample[2]:,} / {sample[3]:,} MiB**。", "",
             "| 正式顺序 | 程序种子 | 已验证轮数 | 最近轮训练秒数 | 最佳验证权重轮次 | 正式测试完成标记 |",
             "|---:|---:|---:|---:|---:|---|"]
    for seed, epochs in runs.items():
        best = max((epoch for epoch, values in epochs if values[4]), default=None)
        latest = f"{epochs[-1][1][1]:.1f}" if epochs else "待首轮"
        lines.append(f"| {seed + 1} | {seed} | {epochs[-1][0] if epochs else 0} | {latest} | {best or '—'} | {'已写入' if seed in complete else '待完成'} |")
    if current is not None and runs[current]:
        epochs = runs[current]
        epoch = epochs[-1][0]
        best = max((number for number, values in epochs if values[4]), default=epoch)
        last_records = epochs[-6:]
        intervals = [(after[1][0] - before[1][0]).total_seconds()
                     for before, after in zip(last_records, last_records[1:])
                     if after[0] == before[0] + 1 and 0 < (after[1][0] - before[1][0]).total_seconds() < max(600, after[1][1] * 3)]
        pace = statistics.mean(intervals) if intervals else epochs[-1][1][1]
        lower, upper = min(LIMIT - epoch, PATIENCE - (epoch - best)), LIMIT - epoch
        lines.extend(["", f"种子 {current + 1} 最近至多五轮平均墙钟耗时 **{pace:.1f} 秒/轮**。",
                      f"若验证分数不再刷新，预计还需 **{max(0, lower)} 轮**，按近期速度约 **{max(0, lower) * pace / 60:.0f} 分钟**。最高剩余 **{upper} 轮**，由 200 轮上限决定。"])
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--interval", type=int, default=30)
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()
    samples = read_samples()
    previous = None
    while True:
        try:
            sample = sample_gpu()
        except (OSError, subprocess.SubprocessError, ValueError) as error:
            if not samples:
                raise
            sample = samples[-1]
            print(f"GPU sample skipped: {error}", flush=True)
        else:
            samples.append(sample)
        runs = {seed: epoch_records(seed) for seed in range(3)}
        completed = complete_seeds()
        signature = (tuple(tuple(e for e, _ in epochs) for epochs in runs.values()), tuple(sorted(completed)))
        if signature != previous:
            export_epochs(runs, samples)
            print(sample[0].isoformat(), signature[1], [len(records) for records in runs.values()], flush=True)
            previous = signature
        replace(STATUS, lambda stream: stream.write(status_text(runs, completed, sample)))
        if args.once or completed == {0, 1, 2}:
            return
        time.sleep(max(5, args.interval))


if __name__ == "__main__":
    main()

