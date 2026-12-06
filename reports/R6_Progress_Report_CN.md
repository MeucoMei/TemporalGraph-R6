# TemporalGraph R6 正式实验报告

运行于 2026-12-04 启动，本文日期与时间均为新加坡时间。结果表收录实际完成的正式测试，并按轨道核验模型、原始测试文件及可取得的排名或分数文件。

| 项目 | 状态 | 证据 |
|---|---|---|
| 输入及解包完整性 | PASS | 清单 7 项全部通过字节数和 SHA-256 核验。两份 R5 包共 73 个内部清单条目全部通过。 |
| 冻结上游源码 | PASS | 四个指定提交均使用交接包的 `fetch_official.py` 拉取并核对。 |
| Windows 主机环境 | PASS | RTX 5060 Ti，8,151 MiB 显存，驱动 610.88。独立环境的 PyTorch 2.7.1+cu128 支持 sm_120，矩阵乘法实测通过。 |
| Linux 虚拟机检查 | BLOCKED | 此前通过 SSH 核验 Ubuntu VMware 来宾，迁移脚本的 GPU 探测确认 NVIDIA CUDA 不可用。2026-12-06 复查时 SSH 连接超时。 |
| Windows WSL2 CUDA 路径 | BLOCKED | 宿主 CUDA 实算通过，WSL2 未安装。GoogleLocal CRAFT 于 2026-12-05 暂停，种子 0、1 的结果与检查点保留；2026-12-06 已恢复并完成第三个种子。 |
| Wikipedia CRAFT-R 官方轨道 | PASS | 三个种子均完成并核验，官方测试 MRR 均值为 0.885925，样本标准差为 0.000325。 |
| Reddit CRAFT-R 官方轨道 | PASS | 三个种子均完成并核验，官方测试 MRR 均值为 0.894546，样本标准差为 0.000473。 |
| GoogleLocal CRAFT 官方轨道 | PASS | 三个正式种子均完成。逐查询排名与结果文件核验通过，测试 MRR 为 0.626114 ± 0.004446（样本标准差）。 |
| ENS 原方法轨道 | INCONCLUSIVE | Wikipedia `linear` seed 0 已完成 28 轮（最近一轮 362.16 秒）；40 个正式测试组合尚未核验。冻结提交的 TGN 目录仍缺必要模块。 |
| ENS CAW-N 原方法入口 | INCONCLUSIVE | Wikipedia 输入与 Windows 训练、测试命令入口已核验。CUDA 正式训练和测试尚未开始。 |
| CurNM 原方法 GPU 轨道 | INCONCLUSIVE | Wikipedia seed 0、1 的八项原生负采样/查询组测试均通过回执核验（2/3）；seed 2 于 05:20 UTC 日志到 Epoch 9。Reddit、LastFM 尚未完成。 |
| ATNSF 原方法 GPU 轨道 | INCONCLUSIVE | Wikipedia 三种子测试 PASS；Reddit seed 0 于 05:21 UTC 日志到 epoch 27，LastFM 尚未完成。回执见 `audit.json`。 |
| R6 八方法受控轨道 | BLOCKED | Wikipedia、Reddit、GoogleLocal 和 LastFM 的共同候选已冻结。权重、损失、采样预算和时间边界的完整跨方法对照尚未获得。 |
| CRAFT 共同候选评分 | PASS | 3 个数据集、9 个已核验权重，完成验证和测试的两类候选，共 36 行指标。 |
| R4 冻结判据复核 | PASS | Wikipedia、Reddit、GoogleLocal、MovieLens 100K 和 LastFM 各六相位，共 540 次拟合。Wikipedia 6,840 条查询的两类候选与 R5 存档逐项一致。 |
| LastFM 的 R4 D1 外部判据复核 | PASS | 两个模型、六相位、三种子、三训练臂共 108 次实际拟合。两种准入规则均零覆盖，漏掉 LightGBM 的两个测试成功相位。 |
| LastFM 的 R6 正式八方法外部对照 | BLOCKED | 全量正例和两类共同候选已核验，仍需同骨干和同预算的八方法训练结果。 |

## CRAFT 官方复现配置

使用 R5 的 `prepare_craft_wiki.py` 完整读取 Wikipedia 的 157,474 条交互和 172 维边特征。官方时间划分训练 110,232 条、验证 23,621 条、测试 23,621 条。按原项目 README 与论文表 8 核对 R5 的 `run_official_craft.sh`，在 Windows 启动脚本中保留训练参数，种子为 0、1、2，每种子独立进程。优化器 Adam，BPR 损失，学习率 0.0001，批量 200，训练上限 200 轮，按 100 负例验证 MRR 以耐心值 15 早停。Wiki 和 Reddit 使用论文的 CRAFT-R 重复计数项，GoogleLocal 使用论文的 CRAFT 配置。 [论文](https://proceedings.neurips.cc/paper_files/paper/2025/file/036912a83bdbb1fd792baf6532f102d8-Paper-Conference.pdf) · [官方源代码](https://github.com/luyi256/CRAFT/tree/81590a78dddf1f0f589bc710fec2effd83f6cd5a)

本地补丁加入恢复、性能记录和逐查询排名导出。多负例评估的严格历史查找采用批量实现。204,204 次实际 Wikipedia 查找与原始按行查找逐值一致，包括查询时间恰为交互时间及填充节点的情形。评估仍调用官方排名及 MRR 计算，运行器从导出排名重建指标。每轮恢复文件记录最新权重、最佳验证权重、优化器、早停状态和随机状态。

| Wikipedia 种子 | 最佳验证轮次 | 结束轮次 | 官方测试 MRR | 官方首次连边子组 MRR | 共同普通候选 MRR | 共同困难候选 MRR |
|---|---:|---:|---:|---:|---:|---:|
| 0 | 44 | 59 | 0.885662 | 0.161314 | 0.211366 | 0.166981 |
| 1 | 45 | 60 | 0.885825 | 0.153019 | 0.193428 | 0.157938 |
| 2 | 33 | 48 | 0.886288 | 0.160672 | 0.204345 | 0.158602 |

官方测试集有 23,621 条查询，首次连边和共同候选子组均包含 1,632 条查询。共同候选结果来自同一官方权重的单模型诊断，仍需受控训练的各方法结果。种子 0 的训练段累计 1,421.05 秒，其中负采样 701.62 秒。该进程包括数据加载、训练、验证和测试在内共 1,695.34 秒，期间有短暂 ENS 并行负载。正式种子 1 和 2 也曾并行运行，逐种子的实际耗时和峰值显存见结果表。

论文报告的 Wikipedia CRAFT-R MRR 为 0.8825 ± 0.0026。本次三种子均值高 0.00343。 [论文](https://proceedings.neurips.cc/paper_files/paper/2025/file/036912a83bdbb1fd792baf6532f102d8-Paper-Conference.pdf)

### Reddit CRAFT-R 官方复现

BenchTemp 发布的边和节点特征均通过发布源 MD5 核验。全量时间划分为训练 470,713 条、验证 100,867 条、测试 100,867 条。三个种子均按冻结的验证早停规则退出。官方测试含 6,957 条两端已出现的首次连边。

| Reddit 种子 | 最佳验证轮次 | 结束轮次 | 官方测试 MRR | 官方首次连边子组 MRR | 共同普通候选 MRR | 共同困难候选 MRR |
|---|---:|---:|---:|---:|---:|---:|
| 0 | 59 | 74 | 0.894521 | 0.220878 | 0.329271 | 0.256867 |
| 1 | 59 | 74 | 0.894086 | 0.216633 | 0.327665 | 0.253629 |
| 2 | 82 | 97 | 0.895032 | 0.222553 | 0.329084 | 0.260745 |

三种子官方测试 MRR 为 0.894546 ± 0.000473，比论文表 3 的 0.8933 ± 0.0011 高 0.00125。三个正式进程部分重叠，计算成本反映当时的主机负载。官方与共同候选的逐查询排名、Hits@K、采样时间与模型哈希见结果表。 [论文](https://proceedings.neurips.cc/paper_files/paper/2025/file/036912a83bdbb1fd792baf6532f102d8-Paper-Conference.pdf)

### GoogleLocal CRAFT 官方复现

全量数据有 1,913,967 条事件。官方切分训练 1,802,833 条、验证 67,588 条、测试 43,546 条，每条官方测试查询带有发布的 100 个负候选。三个种子均按验证早停规则完成，模型、排名和结果文件的 SHA-256 均已核验。R6 于 2026-12-05 按用户请求暂停，2026-12-06 恢复并完成第三个正式种子（程序种子 2）。

| GoogleLocal 种子 | 最佳验证轮次 | 结束轮次 | 官方测试 MRR | Hits@1 | Hits@3 | Hits@10 |
|---:|---:|---:|---:|---:|---:|---:|
| 0 | 127 | 142 | 0.622062 | 0.483443 | 0.719125 | 0.869632 |
| 1 | 131 | 146 | 0.625409 | 0.487691 | 0.723947 | 0.868392 |
| 2 | 159 | 174 | 0.630871 | 0.491917 | 0.731319 | 0.873467 |

三个种子的官方测试 MRR 为 0.626114 ± 0.004446（样本标准差）。第三个种子累计训练 30,914.81 秒，其中采样 89.74 秒，训练和验证的峰值已分配显存为 766.8 MiB。各个种子的真实数据见 `GoogleLocal_Official_Snapshot.csv`。GoogleLocal 共享候选评分在三个种子完成后串行结束。

共同候选测试每个种子评估 43,546 条查询，验证每个种子评估 67,588 条。模型哈希、冻结候选哈希、事件顺序、源节点和秩值范围均已核对。

| GoogleLocal 程序种子 | 共同普通候选 MRR | 共同困难候选 MRR |
|---:|---:|---:|
| 0 | 0.624501 | 0.627376 |
| 1 | 0.627724 | 0.629711 |
| 2 | 0.632602 | 0.634522 |

## CurNM 与 ATNSF TGN 原方法测试结果

AP 与 ROC AUC 来自各发布方法的原生采样、验证选模和聚合规则。CurNM seed 0 的四类测试负采样分别评估全节点和新节点；ATNSF 使用发布入口的 legacy half-historical 负采样。共同候选的 MRR、Hits@K 和逐查询秩留待受控轨道评估。

| 数据集 | 方法 | 种子 | 测试负采样 | 查询组 | AP | ROC AUC |
|---|---|---:|---|---|---:|---:|
| wikipedia | CurNM | 0 | random | all_nodes | 0.9743 | 0.9722 |
| wikipedia | CurNM | 0 | random | new_nodes | 0.9226 | 0.9295 |
| wikipedia | CurNM | 0 | historical | all_nodes | 0.8871 | 0.8525 |
| wikipedia | CurNM | 0 | historical | new_nodes | 0.7860 | 0.7820 |
| wikipedia | CurNM | 0 | half_historical | all_nodes | 0.9202 | 0.9026 |
| wikipedia | CurNM | 0 | half_historical | new_nodes | 0.8556 | 0.8592 |
| wikipedia | CurNM | 0 | inductive | all_nodes | 0.8762 | 0.8348 |
| wikipedia | CurNM | 0 | inductive | new_nodes | 0.7873 | 0.7824 |
| wikipedia | ATNSF | 0 | legacy_half_historical | all_nodes | 0.9014 | 0.8963 |
| wikipedia | ATNSF | 1 | legacy_half_historical | all_nodes | 0.9044 | 0.8983 |
| wikipedia | ATNSF | 2 | legacy_half_historical | all_nodes | 0.9082 | 0.9015 |

## 受控协议和外部确认

R6 共同候选将事件时间、原始节点 ID 和样本预算固化为逐查询文件。每种候选 100 个互异目的节点，要求节点在查询前已出现，排除源的历史直接关系和同时间戳真实目标。Wikipedia 共同验证和测试查询分别为 1,345 和 1,632，Reddit 为 7,724 和 6,957，GoogleLocal 为 67,588 和 43,546，LastFM 为 19,648 和 18,000。Reddit 在 R5 已使用。

独立脚本从全量事件重新计算节点和节点对的首次出现时间，核验了 166,440 条验证或测试查询及 33,288,000 个负候选位置。审计涵盖查询身份、时间段严格隔离、目的节点此前已出现、负候选互异和无历史或同时间戳直接边。 对照 TGL 发布文件的同序号事件，Wikipedia、Reddit 的节点 ID 一致，LastFM 的 TGL 节点 ID 比 BenchTemp 小 1。三个数据集的同时间戳分组与发布切分标签逐项一致。Reddit 有 159,378 个时间值存在浮点尾数差异，最大为 4.66 × 10⁻¹⁰ 秒，共同候选始终使用冻结的 BenchTemp 事件时钟。

LastFM 在本轮模型运行前登记为外部数据集。R6 的全量共同候选沿用 Wikipedia 和 Reddit 的 70/15/15 时间分位规则及完整时间戳分组。全量 1,293,103 条事件，训练、验证、测试分别为 905,172、193,965、193,966 条。候选生成和独立核验分别在 VMware 和 Windows 完成，文件哈希一致。此次候选冻结沿用先前的外部数据选择和抽样规则，各项 R6 对照模型仍未训练。 BenchTemp 发布的事件、边特征与节点特征均通过发布方 MD5，边特征为 1,293,104 × 2，节点特征为 1,981 × 172。 [BenchTemp 发布记录](https://zenodo.org/records/8267758)R4 的候选配置沿用 7 段、6 相位、600/220/320 查询上限、训练 8 个负例和评估 100 个负例。阈值为 D ≥ 0.05、M ≥ 0.005、困难诊断 MRR 增量 ≥ 0.005、普通诊断 MRR 相对损失 ≤ 2%、动态匹配比例 50%。D 来自训练查询的正例近一日活动分位秩变化。M 来自使用相同随机训练候选重训的原模型和历史或拓扑消融模型，两者在困难诊断候选上的逐查询 AUC 差值。

### LastFM 的 R4 D1 实测结果

以下为固定 50% 动态匹配相对随机训练的变化。同一测试查询的差值先在三个种子间求均值，再对 659 个源节点簇重复抽样 3,000 次。每个模型和候选类包含 1,920 条测试查询。四项比较统一执行 Holm 校正。

| 模型 | 候选 | MRR 差值 | 95% 区间 | Holm p |
|---|---|---:|---:|---:|
| CRAFTCore | 普通 | −0.001476 | [−0.004202, 0.001332] | 1.000 |
| CRAFTCore | 困难 | +0.000190 | [−0.002497, 0.002947] | 1.000 |
| LightGBM | 普通 | +0.002252 | [−0.006105, 0.010353] | 1.000 |
| LightGBM | 困难 | +0.003482 | [−0.005442, 0.012115] | 1.000 |

六个相位的最高 D 为 0.020104。两种准入规则对两个模型均零覆盖，精确率的分母均为零。CRAFTCore 固定混合的 0/6 个相位满足测试成功条件，两个准入规则的准确率均为 100%，召回率未定义。LightGBM 固定混合的 2/6 个相位满足测试成功条件，两个准入规则均漏掉这两个相位，准确率为 66.7%，召回率为 0%。LightGBM 沿用原 R4 的 CPU 拟合，CRAFTCore 沿用六轮并使用 CUDA。本次两个模型均采用 11、22、33 三个种子。原 R4 计划列明 LightGBM 一次拟合及 CRAFTCore 两个种子，重复数的扩展未改变查询预算、D/M 定义或验收阈值。正式 CRAFT-R 同期在同一 GPU 运行，记录的耗时反映本机实际并行负载。

### 五个数据集的描述性汇总

共 60 个模型相位，其中 16 个满足冻结测试成功条件。汇总包含四个已用数据集和 LastFM，区分各数据集的结果见 CSV。20 个配对比较均按数据集内对两模型、两候选集的四项比较做 Holm 校正。

| 判据 | 启用次数 | 正确启用 | 漏掉成功相位 | 准确率 | 精确率 | 召回率 | 覆盖率 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 活动偏差 + 模型能力 | 18 | 10 | 6 | 76.7% | 55.6% | 62.5% | 30.0% |
| 活动偏差 + 历史收益 | 13 | 7 | 9 | 75.0% | 53.8% | 43.8% | 21.7% |

## 文件与可复核证据

- `all_results.csv` 为已核验的逐种子、评估候选组和查询组结果，通过轨道字段识别 R4 D1 与 CRAFT 官方结果。
- `paired_statistics.csv` 收录已具备配对源节点秩的 Bootstrap 区间和多重比较。
- `gate_metrics.csv` 收录训练期 D、相位判据及准确率等汇总。模型字段留空代表该条件尚未评估。
- `audit.json`、`integrity_sha256.csv`、`environment/`、`logs/`、`scripts/`、`checkpoints/` 分别记录审计、完整性、环境、运行、复现与模型状态。
- ENS 第一次启动缺少日志目录。已补建目录并保留失败日志。第二次启动进入原课程训练，随后因资源争用调度为串行。补建 ENS 官方测试需要的日志子目录。ENS 的逐轮恢复和测试原始分数导出已通过独立的合成张量读写核验。该核验未训练模型。Ubuntu 虚拟机上 ATNSF 的 Python 下载曾因连接中断而失败，重试已安装 CPython 3.12.10。
- Wikipedia ENS TGAT 在 2026-12-06 09:08 启动正式串行运行。`linear` 课程的程序种子 0 首轮含验证耗时 1,392.96 秒。首轮权重和恢复状态的 SHA-256 与 ZIP 校验记录见 `logs/ens_tgat_wikipedia_first_epoch_verified_20261206.json`。机房服务器已启动归档等待器，容器退出后会保存实际测试回执、日志和检查点，并生成传回校验和。
- 2026-12-06 10:59（新加坡时间），`linear` 的程序种子 0 转到机房 RTX 3090，从程序编号 `epoch 4` 继续。远端复核了冻结源码、三份数据文件和当前恢复检查点的哈希，并在实际 GPU 上恢复了权重、优化器及随机状态。远端为 Linux、Python 3.11.11、PyTorch 2.6.0+cu124，本机前四轮使用 Windows、Python 3.12.10、PyTorch 2.7.1+cu128。硬件和运行环境变化应计入耗时解释。完整的切换回执见 `environment/ens_lab_server_handoff_20261206.json`。
- 机房服务器上，CurNM 采用 PyTorch 2.3.1 与 DGL 2.3.0+cu121，冻结 C++ 采样器为 Python 3.10 重编后完成 128 条真实查询的严格历史核验。ATNSF 采用 Python 3.12.10、PyTorch 2.6.0+cu124 与 CUDA Toolkit 12.4 编译并加载冻结扩展。两个原方法轨道分别使用独立的 RTX 3090，正式配置按各自官方入口执行。启动证据与环境差异见 `environment/lab_native_training_start_20261206.json`。
- CurNM Wikipedia TGN seed 0 已完成正式测试。发布原始结果记录 random、historical、half-historical、inductive 四类负采样在全节点和新节点组的 AP/AUC，最佳模型日志标记 Epoch 20，训练日志最后记录 Epoch 109；模型、原始日志与 seed 完成回执哈希一致。seed 1 随后开始训练，当前日志已到 Epoch 11。完整证据见 `results/CurNM_Wikipedia_Seed0_Verification.json`。
- 2026-12-06 12:41（新加坡时间）机房只读快照：ENS Wikipedia `linear` seed 0 已完成 21 轮、第 22 轮运行中；CurNM Wikipedia seed 1 日志到 Epoch 48；ATNSF Reddit seed 0 日志到 epoch 11。三项容器均运行且 `OOMKilled=false`。三张 RTX 3090 GPU 利用率为 29%、10%、38%，显存占用为 8,013/5,411/19,351 MiB。R6 仍按冻结标准执行；详情见 `results/R6_Lab_Live_Status_20261206_044102.json`，连续采样见 `results/Lab_GPU_Samples_20261206.csv`。
- ATNSF 的 Wikipedia TGN 三个正式种子均完成测试并通过完整归档、模型、日志和完成回执 SHA-256 核验。种子 0/1/2 分别早停于 30/23/24 轮，最佳验证轮次为 9/3/4；AP 为 0.9014/0.9044/0.9082，ROC AUC 为 0.8963/0.8983/0.9015。完整归档退出码为 0，Wikipedia 数据集状态 PASS；ATNSF Reddit seed 0 已启动训练。详细证据见 `results/ATNSF_Wikipedia_ThreeSeed_Verification.json`。
- Reddit 的 ENS TGAT 全量输入和两个原方法使用的 TGL Reddit、LastFM 全量输入均通过机房端校验。后续原方法作业等待各自前序数据集完成并保存正式测试回执。LastFM 的原方法入口沿用各自的发布特征加载器。TGL 缺少特征张量时，这两个加载器自行生成随机特征。受控数据使用已核验的 BenchTemp 特征。排队和校验回执见 `environment/lab_followup_queue_20261206.json`。
- ENS 恢复入口沿用 `scripts/start_ens_after_craft.ps1`。主机意外重启或控制器退出后，确认原进程已停止即可从保存状态继续。续跑前复核启动参数、冻结上游版本、模型代码与输入哈希。每个课程配置按原五种子规模执行，两种官方测试采样器各评估全体测试和新节点两组。
- ENS 冻结实现按验证 AP 早停，耐心值为 3，相对改善阈值为 0.001。首轮以后的改进会将从 1 开始的计数记作 `best_epoch`，而权重文件使用从 0 开始的编号。早停时直接用 `best_epoch` 找文件，可能加载实际取得最佳验证 AP 之后一轮的权重。正式复现采用该冻结行为，来源和运行证据见 `environment/ens_tgat_selection_index_audit_20261206.json`。
- ENS TGAT 按冻结源码生成 81,029 条训练记录、23,621 条全体测试记录和 11,715 条新节点测试记录。训练及官方评估的切片均以 `样本数 − 1` 为排他上界，各自跳过末尾一条记录。独立重建的官方测试导出应有 23,620 条全体测试查询和 11,714 条新节点测试查询。收集器将逐项比对事件 ID、正例端点和时间戳，预检见 `environment/ens_tgat_test_event_preflight_20261206.json`。
- ENS CAW-N 冻结测试入口使用 POSIX 文件描述符上限接口。Windows 兼容补丁仅在支持该接口的平台执行上限设置。训练和测试命令的导入检查通过；Wikipedia 输入的节点、特征、边索引和 110,232/23,621/23,621 时间划分均已核验。预检证据见 `environment/ens_caw_windows_preflight_20261206.json`。
- `WSL2_CUDA_Assessment_CN.md` 记录宿主复查、CUDA 软件栈的兼容条件以及 Linux 迁移入口。种子 0、1 与种子 2 装载的本地源码版本分别留档，索引记录了按修改记录复原的版本和直接拷贝的版本。
- TGL Reddit 和 LastFM 的事件与发布方索引已按 S3 分段 ETag 与 SHA-256 核验，另行核对了时间顺序、切分计数和邻接索引范围。LastFM 的 TGL 下载清单没有特征张量。两个原方法各自的发布代码处理该情况，受控数据另有已核验的 BenchTemp 特征。Linux 迁移脚本包含这些发布数据的核验及两个方法的运行种子记录。Wikipedia 的初版迁移路径此前已在虚拟机上实测，新增数据路径和种子钩子已通过脚本及源码编译核查。
- GoogleLocal 实时进度见 `GoogleLocal_Live_Status.md`。逐轮训练耗时和训练进程显存峰值见 `GoogleLocal_Epoch_Telemetry.csv`，每 30 秒的整卡利用率和显存见 `GoogleLocal_GPU_Telemetry.csv`。设备采样从 2026-12-05 14:20 开始，早期轮的整卡统计留空。
- LastFM 的正式入口、三种基线的 CUDA 复查与排程见 `LastFM_CUDA_Entrypoints_CN.md`。
- 2026-12-05 15:45 Windows 重启。GoogleLocal 的第二个正式种子已从第 76 轮检查点恢复，原配置与六个训练源码文件的哈希均通过核对。恢复文件的 SHA-256 和系统事件见 `logs/googlelocal_host_recovery_20261205_155014.json`。重启期间的 GPU 采样有间隔，滚动耗时估计排除了该间隔。
- 独立运行目录与输入材料分离；原始交接包保持未修改。运行证据保存在日志、检查点和审计清单中。


## 机房运行进度（2026-12-06 05:22 UTC）

CurNM Wikipedia seed 0、1 已由发布版训练回执、模型、日志和回传归档校验通过；seed 2 正式训练中。ENS Wikipedia linear seed 0 已完成 28 轮，最近一轮 362.16 秒；ATNSF Reddit seed 0 日志到 epoch 27。05:21 UTC 三项容器均为 RUNNING，且 OOMKilled=false。R6 仍未完成，冻结验收标准不变。

05:21:11 UTC 三张 RTX 3090 的利用率为 25%、17%、57%，显存为 8,013、5,345、21,463 MiB。基于 05:22:18 UTC 前最近一小时采样，平均利用率为 46.3%、15.9%、42.5%，平均显存为 8,013、5,268、14,824 MiB。30 秒采样文件为 [CSV](../results/Lab_GPU_Samples_Server_20261206_052248Z.csv)，SHA-256 为 `6d7783c868476ffa31a42c4233a199cde183202334b8d946d3242dabb77bf2ca`；结构化状态见 [JSON](../results/R6_Lab_Live_Status_20261206_052248.json)。
