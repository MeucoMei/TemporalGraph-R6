# R13 TemporalGraph Completion 进度与阶段结果

快照时间为 2026-12-21 14:09（UTC+08:00）。当前总体状态为 **IN_PROGRESS**。

## R13-A 冻结输入与时间邻接核验

Wikipedia 与 LastFM 均为 `PASS_BOTH_EXACT`。两套数据的旧版与修复版邻接索引逐项相同，所有索引数组完全相等，未发现受排序缺陷影响的查询。

| 数据集 | 事件数 | 旧版未排序节点 | 变化节点 | 邻接数组一致 | 结论 |
|---|---:|---:|---:|---|---|
| Wikipedia | 157,474 | 0 | 0 | 是 | NO_EFFECT_FOR_ALL_QUERIES |
| LastFM | 1,293,103 | 0 | 0 | 是 | NO_EFFECT_FOR_ALL_QUERIES |

该审计未读取评分、未加载模型，也未写入输入文件。冻结事件输入的 SHA-256 及完整审计结果见结构化快照。

## R13-B 开发结果

Time-decay PPR 的 24 组配置和 Base3 的 6 组配置均已完成开发验证。表中指标来自完整验证集，两个 MRR 数值按冻结候选张量的 pool 顺序保留。

| 方法 | 数据集 | 选中配置 | 验证查询 | MRR pool 0 / pool 1 | 用时 |
|---|---|---|---:|---:|---:|
| Time-decay PPR | Ask Ubuntu | 7 天半衰期，last 聚合，3 步，restart 0.15 | 46,890 | 0.515424 / 0.499328 | 2.76 小时 |
| Time-decay PPR | Super User | 7 天半衰期，last 聚合，3 步，restart 0.15 | 79,345 | 0.463430 / 0.445807 | 6.86 小时 |
| Base3 | Ask Ubuntu | 配置索引 1，K=1000，multi_conf | 46,890 | 0.492340 / 0.478241 | 0.73 小时 |
| Base3 | Super User | 配置索引 0，K=100，multi_conf | 79,345 | 0.480150 / 0.476513 | 1.15 小时 |

DyGFormer-R10 的 10 个并行分片中，8 份正式拟合回执已完成并核验，2 个分片仍在运行。Ask Ubuntu 配置 1、seed 2 最近完成到 epoch 18，Super User 配置 0、seed 1 最近完成到 epoch 17。另有两份 serial seed 0 交接记录仍标记为 `SERIAL_BOUNDARY_REACHED_PENDING_FULL_VERIFY`，暂不计为通过完整核验的拟合。

8 份完成回执均注明未打开测试数组，配置选择未使用测试数据。逐分片验证指标、耗时和回执 SHA-256 见[结构化阶段结果](../results/R13_Development_Progress_20261221_1409.json)。

## 后续门控

当前尚无统一验证锁或锁定测试回执，锁定测试和联合统计尚未开始。本报告中的 PPR、Base3 与 DyGFormer 指标全部属于开发验证结果，不构成锁定测试结果或最终科学结论。

截至快照，并行队列记录为 8 份回执、2 个运行任务、0 个待启动任务和 0 个失败任务。服务器资源样本、队列状态、R13-A 逐数据集结果及开发验证回执摘要保存在[结构化阶段结果](../results/R13_Development_Progress_20261221_1409.json)。

公开文件只含汇总指标、运行状态与回执哈希。原始事件、候选、排名数组和模型权重均未上传。
