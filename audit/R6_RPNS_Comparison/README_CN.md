# R6-RPNS：TAM 与 Recently Popular Negative Sampling 的最后一项直接对照

## 状态与证据边界
本包已有 Wikipedia 全量训练事件的 CPU 采样预检（见 `preflight/`），未进行新 TGN 拟合或预测测试。当前环境 PyTorch CPU，无 CUDA，无法直接使用机房。LastFM 已有冻结正式结果的主假设 NOT_CONFIRMED，保持不变。禁止复活 72 次扩展、调整子组或改变之前论文结果。此为已知原结果之后制定的新受控补充对照，不是对原结果的盲复现。

## 文献与发布源码
- Daniluk & Dąbrowski, Temporal graph models fail to capture global temporal dynamics, arXiv:2309.15730v3 (https://arxiv.org/abs/2309.15730), Sec.4 Algorithm 1 / Sec.6.2.
- 作者仓库：https://github.com/temporal-graphs-negative-sampling/TGB/tree/6a91b99b2cb5dc1f560b8791a29162755eeff764 。`examples/linkproppred/tgn.py` L63–84：初始化1e-15、逐批 Bernoulli 0.1 随机分支，另0.9按流行度加权无放回抽样；实际训练更新 P <- lambda P + batch counts，逐轮重置。PopTrack baseline 则 P <- lambda(P+counts)，零起点下两者相差常数缩放；当前以训练源码为准。`tgb/utils/utils.py` L58–61 默认 decay .95、power .5；论文 power .75。本轮采用论文 .75 和作者训练顺序，不称官方原生复现，也不混淆论文和代码默认值。原 TGB 一负例与 R6 八负例、严格可见性、同时间戳排除、固定评估候选均不同。

## 冻结比较（12次新拟合）
两个数据集 Wikipedia、LastFM 都完成，不根据第一个数据集结果删去第二个。复用原 `fixed_50pct`、`static_degree` 3+3 个权重及测试秩/原锁，每集两种新增臂：
- `rpns90_global`：逐批以0.9概率使用全合法目标池加权抽样，否则均匀，单查询8个无放回（小池回填和空池与原 R6 一致）。原生批内全局无放回无法直接用于8×200槽、Wiki约1000目标，故明确作逐查询适配，记录实际加权槽和全池检查数量，不声称与 TAM 提议预算相同。
- `rpns50_pool`：同一个 R6 随机种子/轮次的最多128提议池，前4个均匀，剩余候选按全局 PopTrack 权重无放回抽4个；用独立随机流，不破坏共享候选 RNG。只有4个被匹配槽的选择规则不同（两种活动表征也不同，不能严格隔离正目标条件化单一因素）。
- 共同损失预算 K=8，Wiki 每轮881848，LastFM 7241368。保持原 TGN commit、BCE、batch200、10邻居、1层2头、dropout .1、Adam lr1e-4、上限50轮、原 patience5、同时间戳分组、验证困难MRR优先和普通MRR平局规则、训练全部正例及原冻结普通/困难测试候选。原训练候选允许历史边（测试为首次关系）。两组 RP-NS 共享衰减：冻结网格 [.38,.5,.8,.9,.94,.95,.96,.98,.99,.999]，在训练事件顺序回放后，只用原验证集前半的 PopTrack 困难 MRR 最大化、普通 MRR 平局、最接近 .95 再平局，冻结一次。不是 TGN 超参搜索，不能声称选到了 RP-NS 最优神经模型衰减。所有网格值保存。
- 预检 CPU 使用真实原 Wiki（CSV SHA 与冻结一致），.95 仅预检；全量110232正例、一个seed首轮；采样机制差异指标只在预选5000训练正例上计算。结果不涉及测试分数。原服务器 NumPy 版本可能不同，正式配对依服务器真实环境与固定源码。

## 执行
先登记本包 SHA、方案、时间和独立运行目录（原始 R6 不覆盖），核对服务器确切数据和上游脚本；使用与旧 TGN 相同 Docker 镜像和 Python/torch/CUDA 环境。脚本 `compare_rpns.py` 调用原 `r6_wiki_control_train.py` 的 train、eval_range、reference，只替换进程内采样器引用。脚本会严格检查原冻结源码 SHA、候选 SHA、旧排名 SHA 与锁，不允许自动更新或跳过。若本机源码行尾或原服务器与 GitHub 不符，查证原运行 receipt 哈希后使用真正冻结文件，不擅改校验值。GPU pilot 未在本地运行，须先通过服务器预检（20批＋验证回放），验证选择/检查点和原引擎身份。以下命令示例在同一镜像内执行；环境变量由 Codex 定位，不猜目录。

```bash
export PYTHONPATH="$R6_SCRIPTS:$R6_SCRIPTS/diagnostics:${PYTHONPATH:-}"
# 两个 dataset 分别用真实 $DATA_ROOT、$TGN、共享的新 $OUT。
python compare_rpns.py contract --dataset "$DATASET" --root "$DATA_ROOT" --backbone "$TGN" --out "$OUT"
for arm in rpns90_global rpns50_pool; do
  python compare_rpns.py pilot --dataset "$DATASET" --root "$DATA_ROOT" --backbone "$TGN" --out "$OUT" --method "$arm" --seed 0
  # 调度到机房三卡（每项使用独立进程和目录），只派发0,1,2。
  for seed in 0 1 2; do
    python compare_rpns.py fit --dataset "$DATASET" --root "$DATA_ROOT" --backbone "$TGN" --out "$OUT" --method "$arm" --seed "$seed"
  done
done
python compare_rpns.py lock --dataset "$DATASET" --root "$DATA_ROOT" --backbone "$TGN" --out "$OUT"
# 两个数据集锁均生成后再执行新 score，每种子一次；旧模型禁止重新评分。
for arm in rpns90_global rpns50_pool; do
  for seed in 0 1 2; do
    python compare_rpns.py score --dataset "$DATASET" --root "$DATA_ROOT" --backbone "$TGN" --out "$OUT" --method "$arm" --seed "$seed"
  done
done
python compare_rpns.py analyze --dataset "$DATASET" --root "$DATA_ROOT" --backbone "$TGN" --out "$OUT" --old-runs "$OLD_RUNS" --old-lock "$OLD_LOCK"
# 两个 dataset analyze 完毕后：
python compare_rpns.py combine --out "$OUT"
```

实际调度保留三卡此前可并行运行的配置，先测首轮，最多每卡两进程，记录CPU/GPU/峰值和吞吐。示例串行不是最优排程；不得盲目并跑。禁止使用旧测试排名选衰减/配置；原排名仅 analyze 时读取。正式打包前检查模型哈希、收据、旧/新锁、所有排名、环境及时间。完整原排名保留于服务器，发布摘要和审计，数据授权另行检查。

## 统计、解释和停止规则
各数据集每臂3种子，完整1,632/18,000查询。分别报告普通/困难 MRR、Hits@1/3/10及训练资源。主要对比为 TAM 减 RPNS90、TAM 减 RPNS50 的困难 MRR，普通 MRR 及普通非劣边界 TAM RR−0.98×RPNS RR 同时报。12项（2数据集×2对照×3终点）统一 Holm，不改变历史R6阈值。配对源簇 bootstrap 5000次，先种子平均，另报源簇×种子交叉重采样敏感性区间、种子层面t区间及逐种子差（3个种子不足以准确估计训练随机性总体）。预登记严格支持条件：正差3/3种子、源簇和交叉区间下界>0、Holm p<0.05；普通非劣同理。源簇p为条件于3个已训练种子，交叉区间仅敏感性。无充分证据不等于等价。不能凭跨数据集平均或事后子组挽救主假设。比较结束即停止；无论结果如何整合 V2，不追加寻找正面结果的实验。若仅优于一对照或一数据集，如实限定。若RP-NS更好，保留TAM的机制差异与实证边界，不宣称性能领先或原创性已经证明。

