# R10 正式外部泛化验证：run05 causal

**状态：完成。** 2026-12-13（新加坡时间）完成锁定测试评估、冻结统计分析及完整性核验。实验仅包含正式登记的 `sx-askubuntu` 和 `sx-superuser`，保留原 R10 冻结方法、标定、特征、参数、候选预算和验收标准。

## 完成情况与判定

- 6/6 次正式 TGN 拟合完成，6/6 验证导出通过精确排名复放；共 77 个训练 epoch。
- 22/22 次 CPU 轻量读出拟合完成，保留纯历史统计对照 H_B、H_D。
- 两数据集验证锁封存后完成 6/6 次锁定测试；测试未参与模型选择，锁定后拟合次数为 0。Ask Ubuntu 测试查询 45,284 条，Super User 77,512 条。
- 132 行逐种子、逐方法、逐候选池指标完整；20 个冻结联合统计端点全部通过（20/20）。`B_base`、`D_complete`、`D_recent_increment` 三项预登记主张均通过；结论为 **SUPPORTED**。
- 原 R9-D2 结论保留为 **NOT_SUPPORTED_6_OF_8_UNCHANGED**。本 R10 是预登记的外部程序验证，不是 zero-shot 结果。

下表为主要 arm 测试 MRR 的三种子均值 ± 标准差；其余 arm 以及 AUC、NLL、Hits@1/3/10 均在逐种子 CSV 中保留。

| 数据集、候选池、arm | 测试 MRR（均值 ± SD） |
|---|---|---|
| sx-askubuntu, difficult, A | 0.468010 ± 0.001725 |
| sx-askubuntu, difficult, B | 0.588015 ± 0.002045 |
| sx-askubuntu, difficult, D | 0.633998 ± 0.001315 |
| sx-askubuntu, difficult, H_B | 0.522885 ± 0.000000 |
| sx-askubuntu, difficult, H_D | 0.610909 ± 0.000000 |
| sx-askubuntu, ordinary, A | 0.511617 ± 0.003449 |
| sx-askubuntu, ordinary, B | 0.621030 ± 0.000778 |
| sx-askubuntu, ordinary, D | 0.660016 ± 0.000848 |
| sx-askubuntu, ordinary, H_B | 0.560103 ± 0.000000 |
| sx-askubuntu, ordinary, H_D | 0.634171 ± 0.000000 |
| sx-superuser, difficult, A | 0.448523 ± 0.006375 |
| sx-superuser, difficult, B | 0.550030 ± 0.001430 |
| sx-superuser, difficult, D | 0.618310 ± 0.003674 |
| sx-superuser, difficult, H_B | 0.472461 ± 0.000000 |
| sx-superuser, difficult, H_D | 0.595430 ± 0.000000 |
| sx-superuser, ordinary, A | 0.488561 ± 0.001763 |
| sx-superuser, ordinary, B | 0.583385 ± 0.001335 |
| sx-superuser, ordinary, D | 0.642228 ± 0.002178 |
| sx-superuser, ordinary, H_B | 0.507266 ± 0.000000 |
| sx-superuser, ordinary, H_D | 0.616340 ± 0.000000 |
## 统计和工件

- [完整逐种子指标 CSV](../results/R10_Causal_Run05_20261213/metrics.csv)（132 行）
- [冻结联合统计 JSON](../results/R10_Causal_Run05_20261213/joint.json) 与 [20 项对比 CSV](../results/R10_Causal_Run05_20261213/contrasts.csv)，包含普通/困难候选、配对效应、置信区间、Holm 校正及全部端点状态。
- [逐种子成本](../results/R10_Causal_Run05_20261213/costs.json)、[测试释放锁](../results/R10_Causal_Run05_20261213/release.json) 和公开包 SHA-256 清单一并保存。
- [完整公开审计工件包](../audit/R10_Causal_Run05_20261213/R10_run05_causal_verified_public.tar.gz)，含 126 项公开文件、审计日志、冻结源码、回执与逐文件 SHA-256；不含原始测试候选、测试排名、logits 或模型权重。

锁文件 SHA-256：`84072c9c32b677761c0b2fb19ee7e26845ca03b4296555cfabe1640b1e551d25`。公开包清单 SHA-256：`252be7a619437f58775ea023bdc5808edebbb0a5d2dae4c69797f583d464d577`。归档 SHA-256：`94285c08c7440a881723395a59b33d42b850ad064d389811ed0c57bb85a8a927`。

## 执行审计与恢复说明

正式队列于 2026-12-13 10:47（+08:00）在最后的 CPU `evaluate` 阶段因容器未挂载 `pandas` 而退出。六次拟合、22 次读出和六次锁定测试当时均已完成。原停止记录及哈希已保留：`5ced0eb8f27669a6ff4916978f8194684f257279d5d53e23cbbeb35a97495a63`。

恢复时未改动冻结源码或原镜像；对 R9-D1 已核验的 pandas 2.2.3 依赖目录按只读挂载，SHA-256 清单为 `3766985a676e226027c2faaf580fe07ae2155cdde4c0284b00ccad56256ea903`。容器复核 Python 3.11.11、PyTorch 2.6.0+cu124、NumPy 1.26.4、SciPy 1.17.1 均未改变，CUDA 设备数为 0。随后只完成两次冻结 CPU evaluate 和一次冻结 analyze；没有重新拟合 TGN、没有再次推理或更改判据。原队列停止文件以 `.original` 路径原样留存，续跑记录和失败日志均包含在审计包中。

两个独立校验器均通过：6 个锁定测试回执与 24 个锁链哈希复核通过；公开包 126 项文件与清单一致。

