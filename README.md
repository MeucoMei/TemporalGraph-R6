# TemporalGraph R6

面向未见关系时序图链路预测的正式基线复现、冻结判据验证和公平对照。

**当前状态：R6 继续运行。** CRAFT 三个数据集的九个正式种子及共同候选评分已通过核验。ATNSF 已取得首个 Wikipedia TGN 原方法测试结果。ENS TGAT 和 CurNM 也在服务器上继续训练。

## 当前实验进度

| 轨道 | 状态 | 已核验结果 |
|---|---|---|
| Wikipedia CRAFT-R | PASS | 三个正式种子完成，官方测试 MRR 0.885925 ± 0.000325 |
| Reddit CRAFT-R | PASS | 三个正式种子完成，官方测试 MRR 0.894546 ± 0.000473 |
| GoogleLocal CRAFT | PASS | 三个正式种子完成，官方测试 MRR 0.626114 ± 0.004446 |
| R4 冻结判据复核 | PASS | 五个数据集共 540 次拟合；LastFM 外部复核 108 次拟合 |
| CRAFT 共同候选评分 | PASS | 三个数据集、九个检查点完成普通与困难候选评分 |
| Wikipedia ENS TGAT | INCONCLUSIVE | `linear` 程序种子 0 已完成 13 轮，正式测试待完成 |
| CurNM 原方法 CUDA 轨道 | INCONCLUSIVE | CUDA DGL 与采样器核验通过，Wikipedia TGN 训练中 |
| ATNSF 原方法 CUDA 轨道 | INCONCLUSIVE | Wikipedia TGN 程序种子 0 的原方法正式测试 AP 0.9014、ROC AUC 0.8963，剩余两种子继续 |
| Reddit 与 LastFM 原方法后续作业 | INCONCLUSIVE | 所需全量输入已校验，按方法等待前序数据集完成 |
| ENS TGN | BLOCKED | 冻结提交缺少运行所需模块 |
| LastFM R6 八方法公平对照 | BLOCKED | 候选与数据已核验，正式模型训练尚未完成 |

所有冻结阈值、训练规模和测试候选保持原定设置。没有将未完成实验计入 PASS。

## 报告与结果

- [R6 阶段性实验报告](reports/R6_Progress_Report_CN.md)
- [ENS 服务器迁移与进度快照](results/ENS_Wikipedia_Migration_Status.json)
- [ATNSF Wikipedia 首种子验证](results/ATNSF_Wikipedia_Seed0_Verification.json) · [后续作业验证与排队记录](results/R6_Followup_Queue_Status.json)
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
