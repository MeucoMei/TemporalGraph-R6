# TemporalGraph R6

面向未见关系时序图链路预测的正式基线复现、冻结判据验证和公平对照。

**当前状态：R6 已于 2026-12-06（新加坡时间）恢复。** CRAFT 三个数据集的九个正式种子及共同候选评分均通过核验。Wikipedia ENS TGAT 已迁移至 Linux GPU 服务器，从 Windows 第 4 轮结束时的检查点接续。2026-12-06 11:18（新加坡时间）核验到 `linear` 配置第一个种子已完成第 7 轮，第 8 轮运行中。

## 当前实验进度

| 轨道 | 状态 | 已核验结果 |
|---|---|---|
| Wikipedia CRAFT-R | PASS | 三个正式种子完成，官方测试 MRR 0.885925 ± 0.000325 |
| Reddit CRAFT-R | PASS | 三个正式种子完成，官方测试 MRR 0.894546 ± 0.000473 |
| GoogleLocal CRAFT | PASS | 三个正式种子完成，官方测试 MRR 0.626114 ± 0.004446 |
| R4 冻结判据复核 | PASS | 五个数据集共 540 次拟合；LastFM 外部复核 108 次拟合 |
| CRAFT 共同候选评分 | PASS | 三个数据集、九个检查点完成普通与困难候选评分 |
| Wikipedia ENS TGAT | INCONCLUSIVE | 已从本机第 4 轮的检查点迁移至 RTX 3090，正式测试待完成 |
| CurNM、ATNSF 原方法 CUDA 轨道 | BLOCKED | 机房 GPU 可用，冻结源码及 Wikipedia 数据已上传核验。CUDA DGL 和 ATNSF 扩展运行环境仍在核验 |
| ENS TGN | BLOCKED | 冻结提交缺少运行所需模块 |
| LastFM R6 八方法公平对照 | BLOCKED | 候选与数据已核验，正式模型训练尚未完成 |

所有冻结阈值、训练规模和测试候选保持原定设置。没有将未完成实验计入 PASS。

## 报告与结果

- [R6 阶段性实验报告](reports/R6_Progress_Report_CN.md)
- [ENS 服务器迁移与进度快照](results/ENS_Wikipedia_Migration_Status.json)
- [R6 暂停与恢复记录](reports/R6_Pause_Record_CN.md)
- [LastFM 入口与 CUDA 环境核查](reports/LastFM_CUDA_Entrypoints_CN.md)
- [WSL2 CUDA 可行性评估](reports/WSL2_CUDA_Assessment_CN.md)
- [已核验结果表](results/all_results.csv)
- [GoogleLocal 三种子正式测试结果](results/GoogleLocal_Official_Snapshot.csv) · [逐轮遥测](results/GoogleLocal_Epoch_Telemetry.csv) · [GPU 遥测](results/GoogleLocal_GPU_Telemetry.csv)
- [配对统计](results/paired_statistics.csv) · [冻结判据指标](results/gate_metrics.csv) · [结构化审计](results/audit.json)
- [CRAFT 阶段的 SHA-256 完整性清单](results/integrity_sha256.csv)

## 复现脚本

- Windows CRAFT 串行运行、检查点恢复和实时遥测脚本位于 `scripts/windows/`。
- 结果收集器位于 `scripts/common/collect_r6.py`。
- CurNM、ATNSF 的 Linux GPU 迁移与运行入口位于 `scripts/linux/`。

## 数据与大文件

原始数据、第三方仓库副本、虚拟环境、完整训练日志和模型检查点保留在独立实验工作区，本仓库不托管这些大文件。SHA-256 清单记录相应本地工件的相对路径、大小和哈希；提交内容包括汇总结果、审计、协议状态和迁移脚本。上传原始数据前仍需逐项核对发布许可。

原始交接文件：[CODEX_TASK_CN.md](CODEX_TASK_CN.md) · [README_START_CN.md](README_START_CN.md) · [SHA256.json](SHA256.json)
