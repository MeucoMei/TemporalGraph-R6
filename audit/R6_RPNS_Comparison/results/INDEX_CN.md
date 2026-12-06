# RP-NS 专项对照结果

本目录归档 Wikipedia 与 LastFM 上 RP-NS90（global）和 RP-NS50（pool）的正式结果；每个数据集、方法均含三个独立种子，共 12 次正式训练及 12 次锁后测试评分。

- [完整中文报告](REPORT_CN.md)：MRR、Hits@K、种子变异、配对统计、Holm 校正、成本及解释边界。
- [跨数据集汇总](combined.json)、[逐种子指标](per_seed_metrics.csv)、[汇总指标](metric_summary.csv)、[计算成本](compute_cost.csv)。
- [执行审计](execution_audit.json)、[测试释放门记录](test_release_gate.json)、两个数据集各自的验证锁、合同及统计 JSON。
- [详细审计压缩包](audit/rpns_detailed_audit.tar.gz)：拟合/评分回执、训练/评分/调度日志、CPU/GPU 采样、输入预检文件；不含 test_ranks.npz、原始数据或检查点。
- [服务器 SHA-256 清单](SERVER_SHA256SUMS.txt)；运行入口与统计代码在 [source](source/)。
- 原始预登记和冻结输入说明仍保留在[上级目录](../README_CN.md)。

两个验证锁均在评分前封存，测试释放门记录确认锁哈希与拟合回执后才允许评分。RP-NS 是在冻结 R6/TGN 入口上的受控适配，不声称是官方原生训练管线的逐项复刻。所有预登记指标和种子结果均保留。

LastFM 历史结论仍为 `NOT_CONFIRMED`，原文件未纳入本次新增文件集：[历史结论](../../../results/R6_P0P1/LastFM/registered_outcome.json)。本次 RP-NS 对照不会覆盖该结论，也不启动其他扩展。
