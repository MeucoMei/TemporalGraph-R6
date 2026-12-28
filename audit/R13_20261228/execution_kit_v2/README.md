# R13 — 投稿前证据补齐执行包（2026-12-13）

**状态：执行程序与本地合成回归已完成；真实冻结输入核验及新基线正式成绩仍为 BLOCKED / NOT_RUN。** 不得将本地测试数值写入论文性能表。本包未修改 GitHub、原实验服务器、R6–R10 的任何冻结成果。

## 1. 执行范围与原始证据

固定 R10 GitHub 提交 `ebeb93672f29a6f3c3577961a82da9cf8c267d04`，原 R10 决策、20 个联合端点和 R9-D2 NOT_SUPPORTED 不变。

- 原 R6 数据：Wikipedia 157,474 事件；LastFM 1,293,103 事件。`r13_common.py` 保存冻结事件 SHA-256、切分、CSV 身份。`audit_old.py` 直接读取原 NPZ，不读取候选、模型或测试排名。完整比较旧/修复索引的每条事件身份、节点与时间。只有精确数组一致才签发 `NO_EFFECT_FOR_ALL_QUERIES`，并在读取后重验文件 SHA-256；不写原路径。
- R10 两个外部数据：Ask Ubuntu 45,284 测试查询、Super User 77,512 测试查询。四个 NPZ 的 SHA-256 和父回执在每个数据集均固定。执行入口直接调用已冻结的 `r10.load` 与 R10-C 修复适配器，不重新构造候选。
- 当前 ChatGPT 容器的 GPU 数为 0；GitHub `main` 的 544 条树记录不含原 R6 事件 NPZ、R10 `sealed_test` / `dev` 输入或模型权重；连接的 Google Drive 关键词检索未找到这些文件；本地外部下载失败。因此真实执行须在具有原冻结文件的实验服务器或授权运行环境进行。

## 2. 先核验旧数据（只读 CPU，无需训练）

将本目录放在**原冻结目录以外**的新位置。在原服务器设置变量为实际存在的路径，不能把下例变量名当成真实路径。建议以只读挂载提供输入，输出用新目录。

```bash
python audit_old.py --r6-root "$R6_ROOT" --out "$R13_OUT/old_index"
```

期待路径 `$R6_ROOT/protocol/r6_candidates/{Wikipedia,LastFM}/all_positive_events.npz`。输出 `joint.json` 和各数据集 JSON。

- `PASS_BOTH_EXACT`：两数据集哈希、事件数、切分和旧/修复索引全量相等，证明这个邻接排序缺陷对所有查询均不生效。
- `INDEX_DIFF_REVIEW_REQUIRED`：不能把旧实验全部当作严格过去；先检查影响范围，不自动重训、不重解释结果。
- `BLOCKED_OR_INVALID`：缺文件、哈希/协议不符等技术问题；不能改用别的公开数据补造通过结果。

该结论只针对邻接排序缺陷，并非对旧实验所有训练/校准步骤的全面无泄漏证明。

## 3. 基线预固定配置（不得测试后改选）

本扩展是在已知 R10 结果后设计，属于**补充比较**而非独立新验证。所有基线同一真实事件流、同一原始时间分割、相同冻结 query 和 100+100 候选、相同半秩定义。所有真实事件（包括非首次关系）用于历史更新；任何同时间戳事件不能在自己的预测中作为历史。

| 方法 | 配置 | 训练/验证 |
|---|---|---|
| Time-decay PPR | 半衰期 7/30 天、全历史；last/sum 聚合；2/3 步；重启 0.15，共12个配置 | CPU，无训练；前半验证困难 MRR 优先、普通 MRR 次之 |
| Base3-R10 | 作者 Base3.py；multi_conf；原默认衰减0.95、时间窗1,000,000秒、共现权重1；Top-K=100/1000/10000 | CPU；原作者评分函数，严格时间戳组更新，全部验证配置保留 |
| DyGFormer-R10 | 作者 DyGFormer 与 MergeLayer；序列32/64、patch2/4；2层、2头；time_dim100、channel50、dropout0.1；每配置3个种子 | GPU；每正例8个负槽，复用 R10-C 冻结 DirectedTAM，原因果标定、200-event 完整时间组批次、Adam 1e-4、BCE、50轮上限、patience5。128-pair 微批累积一次梯度更新；每种子选早段困难/普通最佳 checkpoint，配置以三个种子早段验证均值选择 |

PPR 为已发表公式的有限步参考实现（严格过去无向加权图；对重复边 max/last 或 sum，行归一化；不剪枝）。它不是作者优化代码的逐字复现，也没有验证其在百万事件真实输入的运行耗时。Base3 使用原生评分，按完整真实时间戳组更新，因此是 R10 适配结果，不冒称 TGB 官方榜单成绩。DyGFormer 使用原网络结构，但固定 patch 对齐补齐宽度并在时间差计算前保留 float64 时间戳，避免原生按批最大长度补齐与 float32 绝对时间戳在 R10 的批依赖、时间分辨率问题；标注 `DyGFormer-R10`。训练微批与官方 dropout 实现的批次轨迹不同，不能声称逐位等价。

选参只用验证前半时间段，与 R10 checkpoint 选取方向一致。试跑64个验证查询（神经模型每配置20批训练并评分64个验证查询）只供技术准入，不进入正式模型选择。锁定后不允许调整配置。实际 Base3 / DyGFormer 作者代码导入、R10 loader 联调、GPU pilot 未在本地运行，**必须先在服务器通过 pilot**；若接口或资源不符，按失败停止并保留日志，不修改原方法后直接进入测试。

## 4. 准备原始运行文件（由原实验服务器提供）

设定：

- `R6_ROOT`：原 R6 工作区。
- `INPUTS_DEV`：R10 dev-only 只读视图，含每个数据集 `input.json`、`dev/events.npz`、`dev/candidates.npz`，不挂载 `sealed_test`。
- `INPUTS_FULL`：原 R10 输入的只读完整视图，**锁定后**才可访问。
- `FROZEN`：原 R10 SX 执行包，含原 `r10.py`、`prepare.py`、协议与替代登记附录。
- `RUNNER`：R10 run05 公共审计包 `public_final/source`，含 `r10c_runner.py`、`calibration.py`。
- `REFERENCE`：同一包 `public_final/reference`，含 `training_contract.json`、准入回执与协议。
- `R6_SCRIPTS`：run05 隔离修复版 R6 scripts（不是旧版未修复的原目录）；需要冻结的 R6 train、contract、samplers 等文件。
- `R13_OUT`：原输入目录以外的新结果目录。保留完整失败日志，不覆盖已生成的 claim、receipt 或测试结果。

作者仓库准备（已有冻结 checkout 可直接使用）：

```bash
git clone https://github.com/ekmpa/Base3.git "$BASE3"
git -C "$BASE3" checkout --detach f3b0d95efd844a4494c49893125f472633394598
git clone https://github.com/yule-BUAA/DyGLib.git "$DYGLIB"
git -C "$DYGLIB" checkout --detach 3aacc36b94b8d2d8293d70a74fdf6d39089b4163
```

使用原 R10 环境或受控兼容环境，确保 NumPy/SciPy/PyTorch 及作者代码依赖已安装。只给 DyGFormer 分配一个已授权空闲 GPU，勿打断其他任务；脚本检查可见 GPU 数和可用显存，但不能替代服务器的空闲进程调度检查。CPU 任务与 GPU 任务分开。所有脚本须以相同冻结源码运行。

## 5. 执行顺序（不自动释放测试）

以下 shell 循环只是命令示例；设置实际路径及可用资源后在原服务器执行。保留控制台日志。不要把开发阶段的 `INPUTS_DEV` 换成可见测试输入的目录。

```bash
set -euo pipefail
COMMON=(--frozen "$FROZEN" --runner "$RUNNER" --reference "$REFERENCE" 
        --base3-repo "$BASE3" --dygformer-repo "$DYGLIB" --r6-scripts "$R6_SCRIPTS")
for ds in sx-askubuntu sx-superuser; do
  for method in ppr base3 dygformer; do
    # 若 method=dygformer，先通过服务器资源调度设置 CUDA_VISIBLE_DEVICES。
    python run_baselines.py pilot --inputs "$INPUTS_DEV" "${COMMON[@]}" \
      --dataset "$ds" --method "$method" --out "$R13_OUT/pilot/$ds/$method"
    python run_baselines.py dev --inputs "$INPUTS_DEV" "${COMMON[@]}" \
      --dataset "$ds" --method "$method" --out "$R13_OUT/dev/$ds/$method" \
      --pilot-receipt "$R13_OUT/pilot/$ds/$method/receipt.json"
  done
done
python run_baselines.py lock --dev-root "$R13_OUT/dev" \
  --test-root "$R13_OUT/test" --out "$R13_OUT/release.json"
```

检查六项开发回执及全配置、12次 DyGFormer 正式拟合（两数据集×两配置×三种子）。锁定文件生成后，才向测试运行环境提供 `INPUTS_FULL`，且只向指定的新测试输出目录写入。

```bash
for ds in sx-askubuntu sx-superuser; do
  for method in ppr base3 dygformer; do
    python run_baselines.py test --inputs "$INPUTS_FULL" "${COMMON[@]}" \
      --dataset "$ds" --method "$method" --release "$R13_OUT/release.json" \
      --out "$R13_OUT/test/$ds/$method"
  done
done
python compare_locked.py --release "$R13_OUT/release.json" --out "$R13_OUT/compare"
```

不自动重跑测试；若 claim 已存在或出现失败，按新审计记录处理。`compare_locked.py` 聚合模式校验6份测试回执、排名哈希、查询身份和公开 R10 D MRR，报告 12 项原始差值。纯结构方法只有一个确定性运行，不把重复列冒称三个独立种子。若需要配对统计，提供原 R10 私有 D 排名数组及其**原始已登记**哈希；勿从现有结果挑选文件或自行补造审计哈希。私有清单格式见 `d_private_manifest_example.json`（占位符不是实际记录）。

```bash
python compare_locked.py --release "$R13_OUT/release.json" \
  --out "$R13_OUT/compare_paired" --d-private-manifest "$D_RANK_MANIFEST" \
  --inputs "$INPUTS_FULL" --frozen "$FROZEN" --runner "$RUNNER" --reference "$REFERENCE"
```

配对扩展仅独立记录新 12 项端点：2 数据集×3 强基线×2 候选；2000 次源簇/源簇×种子 bootstrap、Holm 校正；困难池最低绝对增量0.005，普通池2%非劣效（不是显著优势）。原 R10 的20端点不变。逐查询排名与输入、权重留在私有服务器，公开聚合指标、源码哈希、协议及审计回执即可。

## 6. 本地可验证工作

`python selftest.py` 已实际运行。检查 24 个随机图及24个互斥角色变体、1,152 个 PPR 稠密参考计算、1,440 个严格过去邻居查询、半秩、完整同刻组、固定补齐和时间精度、锁拒绝和缺失/错误哈希拒绝。详见 `local_selftest.json`。`local_missing_input_audit/joint.json` 记录实际缺失输入拒绝。没有正式训练或真实基线分数。

## 7. 资料来源

- 原证据：[R10 锁定结果](https://github.com/MeucoMei/TemporalGraph-R6/tree/ebeb93672f29a6f3c3577961a82da9cf8c267d04/results/R10_Causal_Run05_20261213)，[原公共归档](https://github.com/MeucoMei/TemporalGraph-R6/blob/ebeb93672f29a6f3c3577961a82da9cf8c267d04/audit/R10_Causal_Run05_20261213/R10_run05_causal_verified_public.tar.gz)。
- Fei et al., *Revisiting Temporal Link Prediction through Structural Proximity*, [arXiv:2610.38385](https://arxiv.org/abs/2610.38385)（预印本；本包网格是事前固定的 R10 预算适配，非作者全网格）。
- Kondrup, *Base3: a simple interpolation-based ensemble method for robust dynamic link prediction*, [arXiv:2506.12764](https://arxiv.org/abs/2506.12764), [作者代码](https://github.com/ekmpa/Base3/tree/f3b0d95efd844a4494c49893125f472633394598)。
- Yu et al., *Towards Better Dynamic Graph Learning: New Architecture and Unified Library*, NeurIPS 2023, [论文](https://proceedings.neurips.cc/paper_files/paper/2023/hash/d611019afba70d547bd595e8a4158f55-Abstract.html), [作者代码](https://github.com/yule-BUAA/DyGLib/tree/3aacc36b94b8d2d8293d70a74fdf6d39089b4163)。
- [BenchTemp 数据发布](https://zenodo.org/records/8267830)，LastFM CSV 官方 MD5 `8760810c2fefc6625b173a7258d003e1`，与 R6 的输入核验回执一致；本轮未下载或重算该原始 CSV。
