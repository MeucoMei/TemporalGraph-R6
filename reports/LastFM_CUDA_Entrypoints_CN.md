
# LastFM 正式入口与 CUDA 阻塞核查

## LastFM 正式入口

- CRAFT 冻结仓库的 `train_link_prediction.py` 支持 `--dataset_name lastfm`，从同一数据目录读取 BenchTemp 的事件、边特征和节点特征。论文表 3 和表 8 对应 CRAFT-R、120 个邻居、64 维嵌入、1 层交叉注意力、批量 200，隐藏层、注意力和嵌入 dropout 均为 0.1。沿用原入口的 BPR、重复次数编码与验证选模。当前 Windows 排程只登记 Wikipedia、Reddit 和 GoogleLocal，LastFM 的原方法入口未启动。 数据加载器会将 LastFM 的两维边特征补齐至 172 维。补齐结果按 float64 约占 1.66 GiB，拼接期间还会保留约 1.64 GiB 的补零数组。该数值由发布数组尺寸和加载源码计算。 [CRAFT 论文与配置表](https://proceedings.neurips.cc/paper_files/paper/2025/file/036912a83bdbb1fd792baf6532f102d8-Paper-Conference.pdf)
- R6 外部统一对照已核验 LastFM 全量 1,293,103 条事件、905,172 条训练正例、19,648 条验证查询与 18,000 条测试查询。普通和困难候选各 100 个。完整的同骨干八方法训练入口仍为 **BLOCKED**。已完成的 LastFM R4 D1 判据复核记录在独立轨道。 [BenchTemp 发布记录](https://zenodo.org/records/8267758)
- ENS TGAT 的官方 `learn_edge.py` 与测试入口有 LastFM 数据兼容分支，现有 Windows 封装仅配置 Wikipedia 和 Reddit。CurNM 和 ATNSF 的 Linux 迁移入口已识别 `lastfm`，TGL 原版事件和索引均已校验。LastFM 的 ATNSF TGN 按发布配置采用训练历史比例 0.5。 [ENS 冻结源码](https://github.com/qqaazxddrr/ENS/tree/c28bc9e3fa9de8288bb5d00412200647d529f7f5) · [ATNSF 冻结源码](https://github.com/yongqiu-star/ATNSF/tree/4420ff463edbffa0640812574fa917c13195101c)

## CUDA 状态

| 项目 | 状态 | 核查结果 |
|---|---|---|
| ENS TGAT | INCONCLUSIVE | 独立 Windows 环境的 PyTorch 2.7.1+cu128 已识别 RTX 5060 Ti 并通过 CUDA 矩阵计算。CRAFT 九个官方运行及对应的共同候选评分均已完成，Wikipedia 的 ENS TGAT 已进入串行运行阶段。 |
| ENS TGN | BLOCKED | 冻结提交有训练入口，但缺少该入口导入的 `model/tgn.py`、`evaluation/evaluation.py`、`utils/utils.py` 和 `utils/data_processing.py`。 |
| CurNM | BLOCKED | 发布版采样器需要 Linux x86-64 与 CPython 3.9 ABI，并需要能在当前 sm_120 GPU 与所选 PyTorch/CUDA 上运行的 DGL CUDA 构建。VMware 来宾的采样器预检已通过，来宾 GPU 与 CUDA DGL 消息传递仍受阻。 |
| ATNSF | BLOCKED | 原 CUDA 扩展需要 Linux、Python 3.12 和匹配的 Toolkit 编译器。迁移环境选用 CUDA 13.0，当前 Windows 没有 WSL2，也未检测到 `nvcc`。已检查的 VMware 来宾仅枚举虚拟显示适配器，无法运行 NVIDIA CUDA。 |

Windows 宿主机 nvidia-smi 可识别 RTX 5060 Ti。只读复查见 environment/windows_wsl2_googlelocal_seed2_recheck.json。标准 WSL 安装需要管理员权限与重启；GoogleLocal 第三个正式种子于 2026-12-06 恢复并完成。

GoogleLocal 正式种子 1、2（程序参数 --seed 0、--seed 1）已完成并核验；第二个种子结束于第 146 轮，测试 MRR 为 0.62540892。第三个正式种子（--seed 2）于第 174 轮早停，采用第 159 轮权重，测试 MRR 为 0.63087072。每轮训练和 GPU 采样记录保留在 GoogleLocal_Epoch_Telemetry.csv 与 GoogleLocal_GPU_Telemetry.csv，暂停状态及恢复校验见 R6_Pause_Record_CN.md。
