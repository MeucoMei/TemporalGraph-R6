# TemporalGraph R6

面向未见关系时序图链路预测的正式基线复现、冻结判据验证和公平对照。

**当前状态：Wikipedia 八方法受控核心实验已完成，R6 其他轨道尚未全部完成。** 18/18 直接拟合与验证、3/3 匹配诊断及 24/24 方法-种子结果已核验；冻结 fixed-mix 判据通过。固定 50% 相对静态度匹配的配对差未建立独立优势证据，因此暂不扩展到其他数据集。冻结标准与负面结果均保留。

## R13-P3 反向关系共同对照与独立外部验证（2026-12-28）

完成 3 次外部图模型拟合、64 次 CPU 读出、两把验证锁及 24 项统计。共享反向关系、最近时间和日接收率后，图评分在困难池的 MRR 增益为 Ask Ubuntu +0.014606、Super User +0.014466、Bitcoin Alpha −0.002224。外部区间跨零。问答双站 15/16、外部 5/8，两个家族均未全部达标。

[独立登记](protocol/R13_P3_20261228_CN.md) · [完整结果与审计](results/R13_P3_20261228/) · [双站](results/R13_P3_20261228/public/old/screen.csv) · [外部](results/R13_P3_20261228/public/new/screen.csv) · [公开复核脚本](results/R13_P3_20261228/verify_public.py)

## R13-P2 共同特征补充分析（2026-12-28）

在 Ask Ubuntu 和 Super User 上完成 48 次 CPU 轻量拟合，复核 122,796 条查询。独立事后评估 23/24 项达标。Ask Ubuntu 困难池的 DR−BR 为 +0.003478，低于 0.005。原 R13 配对入口仍为 BLOCKED，其他冻结判定保持不变。

[结果、统计及审计说明](results/R13_P2_20261228/) · [24 项完整结果](results/R13_P2_20261228/results/screen.csv) · [内部登记](results/R13_P2_20261228/analysis/protocol.md) · [运行记录](results/R13_P2_20261228/audit/)

## R13-C 事后配对补充分析（2026-12-28）

两个原始指标包和十份锁定基线排名通过核验。12/12 项满足补充协议，包含普通池 6 项非劣效和困难池 6 项增益。困难池相对 Time-decay PPR 的 MRR 增益在 Ask Ubuntu 为 +0.142135，在 Super User 为 +0.155356。原 R13 六份排名入口仍为 BLOCKED，R10 和 R9-D2 原结论保持不变。

[完整结果与投稿评估](reports/R13C_Paired_20261228_CN.md) · [公平性与局限](reports/R13C_Fairness_20261228_CN.md) · [登记协议](protocol/R13C_20261228_CN.md) · [统计表](results/R13C_20261228/paired.csv) · [审计记录](audit/R13C_20261228)

## R13 最终进展（2026-12-28）

旧索引全量核验通过。六项锁定测试已完成，R10 D 相对三种基线的 12 项 MRR 描述性差值均为正。缺少 D 逐种子测试排名的原始哈希，配对统计受阻，尚未满足配对验收条件。

[中文报告与全部差值](reports/R13_Final_20261228_CN.md) · [指标](results/R13_20261228) · [源码和审计](audit/R13_20261228)

### R13 历史快照（2026-12-21）

**状态：IN_PROGRESS。** R13-A 的 Wikipedia 与 LastFM 时间邻接核验均为 PASS_BOTH_EXACT，未发现对任何查询有影响。R13-B 的 Time-decay PPR 24 组配置与 Base3 6 组配置已完成开发验证；DyGFormer 10 个并行分片中 8 份回执已核验，2 个分片运行中。统一验证锁和锁定测试尚未开始。

- [R13 中文进度报告](reports/R13_Progress_20261221_CN.md) · [结构化结果、验证指标与审计摘要](results/R13_Development_Progress_20261221_1409.json)

## R8 FRA-TAM 冻结对照（2026-12-08，已完成）

**状态：NOT_SUPPORTED；12 项预登记联合验收端点 0 项通过，6/6 正式拟合和 6/6 锁定测试完成；R8-A 双数据集采样器/机制准入六项均 PASS。** 困难候选差和非劣端点的正负证据均已保留；FRA-TAM 未达到冻结优势判据，本轮不构成独立泛化确认。R6/R7、冻结方法、参数与验收标准均未修改。

- [最终中文报告](reports/R8_FirstLink_Alignment_Final_CN.md) · [联合判定 JSON](results/R8_FirstLink_Alignment_Combined_20261208.json) · [逐种子 MRR/Hits@K](results/R8_FirstLink_Alignment_Metrics_20261208.csv) · [12 项配对统计与 Holm 校正](results/R8_FirstLink_Alignment_Paired_Contrasts_20261208.csv)
- [普通候选原始差异](results/R8_FirstLink_Alignment_Ordinary_Raw_Differences_20261208.csv) · [逐种子计算成本](results/R8_FirstLink_Alignment_Cost_20261208.csv) · [Wikipedia 验证锁](results/R8_FirstLink_Alignment_Wikipedia_Validation_Lock_20261208.json) · [LastFM 验证锁](results/R8_FirstLink_Alignment_LastFM_Validation_Lock_20261208.json) · [测试释放记录](results/R8_FirstLink_Alignment_Test_Release_20261208.json)
- [执行审计 JSON](audit/R8_FirstLink_Execution_Audit_20261208.json) · [公开审计工件包](audit/R8_FirstLink_Public_Audit_20261208.tar.gz) · [公开包清单](audit/R8_FirstLink_Public_Export_Manifest_20261208.json) · [SHA-256](audit/R8_FirstLink_Public_Audit_20261208.tar.gz.sha256)
- [2026-12-08 进度快照](reports/R8_FirstLink_Alignment_Progress_20261208_CN.md) · [R8-A 准入回执](results/R8_FirstLink_Alignment_R8A_Gate_20261207.json) · [冻结协议](protocol/R8_FirstLink_Alignment_Protocol_CN.md) · [R8-A 原始日志包](audit/R8_A_Public_Artifacts_20261207.tar.gz)

公开包保存冻结源码、逐轮训练日志、CPU/GPU 遥测、验证锁、拟合/测试回执、统计和审计哈希；不包含原始数据、模型权重或原始排名数组。

## R9 Recent Activity CPU 诊断（2026-12-08）

**原 R9 LastFM 补齐完成：21/21 轻量拟合收敛，Wikipedia、Reddit、LastFM 三数据集 24 项联合 Holm 统计完成（10/24 端点通过）。Wikipedia 与 LastFM 的 CT-C 诊断准入通过，Reddit 未通过。**

- [R9 完整中文报告](reports/R9_Recent_Activity_Continuation_20261208_CN.md) · [完整结果与审计工件包](audit/R9_Recent_Activity_Continuation_20261208/package/README.md)
- [24 项联合统计](audit/R9_Recent_Activity_Continuation_20261208/package/results/contrasts.csv) · [LastFM 三种子拟合回执](audit/R9_Recent_Activity_Continuation_20261208/package/results/LastFM/fit_receipts.json) · [工件 SHA-256 清单](audit/R9_Recent_Activity_Continuation_20261208/package/COMPLETION_SHA256SUMS.txt)

条件性 R9-D 在 Wikipedia seed 0 的冻结 CPU 重放中，普通/困难池精确排名一致率为 99.405%/99.331%，低于冻结 99.9% 准入阈值，按协议技术停止；未开始读出拟合或运行其余种子。无测试排名读取、GPU 运算或旧模型训练。

## R7 CP-TAM 冻结对照（2026-12-07）

**状态：NOT_SUPPORTED；12 项联合 Holm 验收端点 0 项通过。** Wikipedia 与 LastFM 六个正式拟合、两份验证锁、六次锁定测试和预登记统计分析已完成。冻结判据、算法和参数未改，所有负面结果保留；本轮是开发性验证，不构成独立泛化确认。

- [R7 CP-TAM 正式结果报告](reports/R7_CP_TAM_Final_Report_CN.md)
- [联合判定 JSON](results/R7_CP_TAM/combined.json) · [Wikipedia 完整统计](results/R7_CP_TAM/Wikipedia_statistics.json) · [LastFM 完整统计](results/R7_CP_TAM/LastFM_statistics.json)
- [执行审计 JSON](audit/R7_CP_TAM/Execution_Audit_20261207.json) · [GPU/CPU 排程审计](audit/R7_CP_TAM/Parallel_CPU_Schedule_20261207.md) · [文件哈希清单](audit/R7_CP_TAM/Artifact_Manifest_20261207.json)
- [完整可审计工件包](audit/R7_CP_TAM/Audit_Package_20261207.tar.gz) · [公开包校验清单](audit/R7_CP_TAM/Public_Export_Manifest_20261207.json)

工件包保留逐轮训练回执、测试回执、日志、资源时间序列、验证锁和冻结源码；原始排名数组与模型权重留在机房目录，回执仍含其 SHA-256。

## 当前实验进度

| 轨道 | 状态 | 已核验结果 |
|---|---|---|
| Wikipedia CRAFT-R | PASS | 三个正式种子完成，官方测试 MRR 0.885925 ± 0.000325 |
| Reddit CRAFT-R | PASS | 三个正式种子完成，官方测试 MRR 0.894546 ± 0.000473 |
| GoogleLocal CRAFT | PASS | 三个正式种子完成，官方测试 MRR 0.626114 ± 0.004446 |
| R4 冻结判据复核 | PASS | 五个数据集共 540 次拟合；LastFM 外部复核 108 次拟合 |
| CRAFT 共同候选评分 | PASS | 三个数据集、九个检查点完成普通与困难候选评分 |
| Wikipedia 八方法公平对照（共同 TGN） | PASS（冻结判据） | 18/18 直接拟合与测试、3/3 匹配诊断、24/24 方法-种子及 48/48 候选行均已核验；冻结 fixed-mix 判据通过。相对静态度匹配的困难候选差 +0.008001，95% CI 跨 0，Holm p=0.3449；独立优势尚未建立。 |
| R8 FRA-TAM（Wikipedia + LastFM） | NOT_SUPPORTED | 6/6 正式拟合与锁定测试完成；联合 Holm 12 项 0 项通过。困难比较的点估计均为负，LastFM/static_degree 普通 2% 非劣效应虽为正，但一致性与交叉区间未通过。正负结果和成本均已归档。 |
| Wikipedia static_degree vs fixed_50pct 分组诊断 | EXPLORATORY | 六份原始排名 SHA-256 与查询身份核验通过。所有分组比较均为事后探索性；中活动变化组困难候选差 +0.021885（95% 簇 Bootstrap CI [0.008716, 0.036118]，Holm p=0.021326）；高−低增益差均未显示差异。冻结判据不变。 |
| Wikipedia ENS TGAT | INCONCLUSIVE | `linear` seed 0 完成 21 轮，第 22 轮运行中；最近完整轮 360.65 秒，正式测试尚未开始 |
| CurNM 原方法 CUDA 轨道 | INCONCLUSIVE | Wikipedia seed 0 八项原生测试及回执已核验；seed 1 日志到 epoch 48，其余种子和数据集继续 |
| ATNSF 原方法 CUDA 轨道 | INCONCLUSIVE | Wikipedia 三种子测试已通过；Reddit seed 0 日志到 epoch 11，LastFM 待排队 |
| Reddit 与 LastFM 原方法后续作业 | INCONCLUSIVE | ATNSF Reddit seed 0 正在训练；CurNM Reddit/LastFM 与 ATNSF LastFM 仍排队，全量输入已校验 |
| ENS TGN | BLOCKED | 冻结提交缺少运行所需模块 |
| 跨数据集八方法扩展（Reddit、GoogleLocal、LastFM） | DEFERRED | Wikipedia 固定混合冻结判据通过，但与静态度匹配的配对检验未建立独立优势证据；按预登记扩展条件暂不启动。 |

所有冻结阈值、训练规模和测试候选保持原定设置。没有将未完成实验计入 PASS。

## 报告与结果

- [R6 阶段性实验报告](reports/R6_Progress_Report_CN.md)
- [Wikipedia 八方法受控结果与统计解释](reports/R6_Wikipedia_Controlled_Results_CN.md)
- [Wikipedia 测试指标 48 行](results/Wikipedia_Controlled_Test_Metrics_20261206.csv) · [全部配对统计](results/Wikipedia_Controlled_Paired_Statistics_20261206.csv)
- [冻结验收结果](results/Wikipedia_Controlled_Frozen_Outcome_20261206.json) · [门控诊断](audit/R6_Wikipedia_Gate_Diagnosis_20261206.json) · [验证锁](audit/R6_Wikipedia_Validation_Lock_20261206.json)
- [Wikipedia 八方法完成进度与哈希审计](audit/R6_Wikipedia_Fit_Progress_20261206.json)
- [ENS 服务器迁移与进度快照](results/ENS_Wikipedia_Migration_Status.json)
- [ATNSF Wikipedia 三种子正式测试核验](results/ATNSF_Wikipedia_ThreeSeed_Verification.json) · [CurNM Wikipedia seed 0 原方法测试核验](results/CurNM_Wikipedia_Seed0_Verification.json) · [机房最新训练与显存快照](results/R6_Lab_Live_Status_20261206_044102.json) · [机房 GPU 时间序列](results/Lab_GPU_Samples_20261206.csv) · [前一快照](results/R6_Lab_Live_Status_20261206_042201.json) · [后续作业队列](results/R6_Followup_Queue_Status.json)
- [R6 暂停与恢复记录](reports/R6_Pause_Record_CN.md)
- [LastFM 入口与 CUDA 环境核查](reports/LastFM_CUDA_Entrypoints_CN.md)
- [WSL2 CUDA 可行性评估](reports/WSL2_CUDA_Assessment_CN.md)
- [已核验结果表](results/all_results.csv)
- [GoogleLocal 三种子正式测试结果](results/GoogleLocal_Official_Snapshot.csv) · [逐轮遥测](results/GoogleLocal_Epoch_Telemetry.csv) · [GPU 遥测](results/GoogleLocal_GPU_Telemetry.csv)
- [配对统计](results/paired_statistics.csv) · [冻结判据指标](results/gate_metrics.csv) · [结构化审计](results/audit.json)
- [CRAFT 阶段的 SHA-256 完整性清单](results/integrity_sha256.csv)

- **事后探索性诊断（不改变冻结判据）**：[中文报告](reports/R6_Static_Dynamic_Exploratory_Diagnostic_CN.md) · [Bootstrap 与 Holm 统计表](results/Wikipedia_Static_Dynamic_Exploratory_Group_Statistics_20261206.csv) · [逐种子组别指标](results/Wikipedia_Static_Dynamic_Exploratory_Seed_Metrics_20261206.csv) · [完整审计](audit/R6_Static_Dynamic_Exploratory_20261206.json) · [脚本输出审计](audit/R6_Static_Dynamic_Exploratory_Script_Output_20261206.json) · [运行日志](audit/R6_Static_Dynamic_Exploratory_Run_Log_20261206.txt) · [分析脚本](scripts/diagnostics/analyze_rank_groups_static_dynamic_20261206.py)。不发布原始 `test_ranks.npz`。

## R6 P0/P1 专项研究

- **Wikipedia 活动方向分解（EXPLORATORY）** 六份冻结排名及检查点通过核验。困难高组的方向点估计异号，下降子群只作描述。18 格全部公开。[方向统计](results/R6_P0P1/wiki_signed_rank_diagnostics.csv) · [专项报告与 RP-NS 原创性比较](reports/R6_P0P1_Research_CN.md) · [执行审计](audit/R6_P0P1/execution_audit.json)
- **LastFM 两臂独立确认（NOT_CONFIRMED）** 六次正式拟合和六次各 18,000 查询的锁定测试完成；六份测试收据均绑定正式验证锁。主要困难中组动态减静态 MRR 差 +0.002615，2/3 种子为正，源簇 95% CI [−0.003274, 0.008489] 与交叉敏感性区间 [−0.017108, 0.020801] 均跨 0，故预登记主要判据未确认；次级与负面结果全部保留，未启动跨数据集扩展。[预登记](reports/R6_P0P1_LastFM_Protocol_CN.md) · [结果报告](reports/R6_P0P1_LastFM_Results_CN.md) · [统计表](results/R6_P0P1/LastFM/paired_rank_diagnostics.csv) · [验证锁与审计](audit/R6_P0P1/LastFM/validation_lock.json) · [完整结果归档](results/R6_P0P1/LastFM/LastFM_R6_P0P1_Full_Results.tar.gz)

## 复现脚本

- Windows CRAFT 串行运行、检查点恢复和实时遥测脚本位于 `scripts/windows/`。
- 结果收集器位于 `scripts/common/collect_r6.py`。
- CurNM、ATNSF 的 Linux GPU 迁移与运行入口位于 `scripts/linux/`。

## 数据与大文件

原始数据、第三方仓库副本、虚拟环境、完整训练日志和模型检查点保留在独立实验工作区，本仓库不托管这些大文件。SHA-256 清单记录相应本地工件的相对路径、大小和哈希；提交内容包括汇总结果、审计、协议状态和迁移脚本。上传原始数据前仍需逐项核对发布许可。

原始交接文件：[CODEX_TASK_CN.md](CODEX_TASK_CN.md) · [README_START_CN.md](README_START_CN.md) · [SHA256.json](SHA256.json)
