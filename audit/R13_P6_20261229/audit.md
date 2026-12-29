# P6 执行与复核记录

## 先后关系和边界

- 继承 P5 成果提交 [8ce0088](https://github.com/MeucoMei/TemporalGraph-R6/commit/8ce0088ae774773efe02d11ab044fd698f9959d8)。[登记 15cda00](https://github.com/MeucoMei/TemporalGraph-R6/commit/15cda0090bb2e4f1e5f346ac313689dd92738ee6) 在 2026-12-29 00:15:43 UTC 写入 main。回读与本地字节对应的协议一致。时间取 Git 提交及运行机器 UTC 时钟，非第三方盲审或公证。
- 登记前的[数据预检](sources/source_audit.md)已知规模、可用字段、时间范围、资格计数及一条无效时刻，未获取两个站点的排名性能。本地可见旧目录、GitHub 默认分支与原服务器按名称检索未发现这两个站点用于选型。服务器仅读取项目范围内约 1,846 份脚本、文档和配置的匹配情况，排除私有结果目录。未归档的历史不能排除。理论小规模枚举和部分文献查新先于登记。追加查新、理论推广和胜负计数仅辅助解释，不改变主指标。
- Digg 00:16:52 至 00:17:02，Slashdot 00:17:03 至 00:17:20，按站先后拟合。各自一次正则化列表 softmax 和一次固定参数 LambdaRank。第一次拟合的终端日志被第二次同名日志替代，原因是本地重定向文件名中的变量扩展。两站独立生成的完整结构化回执和四个模型未受影响。保留 [Digg 回执](digg_fit.json)、[Slashdot 回执](slashdot_fit.json) 和 [Slashdot 训练终端记录](fit_slashdot.log)。没有为补日志而重跑。安装包 lightgbm-4.6.0-py3-none-win_amd64.whl 的 SHA-256 为 37089ee95664b6550a7189d887dbf098e3eadab03537e411f52c63c121e3ba4b，在独立目录使用。
- 在测试前，合成检查发现统计验证器原先只接受二元 Hits。随机策略的期望 Hits 可以是分数，已对这些列按定义验证范围和单调性，确定性策略保留二元判定。共同加分发生机器精度并列时，通过误差补偿保持同队顺序。未根据性能修改任何规则。
- 00:17:45 [共同锁](lock.json)封存两站全部模型、训练回执、协议、输入清单、预测和统计代码。SHA-256 为 85172fe9376b0a6542316bdb11e1b33ee02b652128377c6cb0a6310bf4cca854。00:17:49 两站并行开始，模型不再更新。详见 [Digg 测试](digg_test.json)、[Slashdot 测试](slashdot_test.json)、[Digg 日志](digg_test.log)、[Slashdot 日志](slashdot_test.log)。本地 Ryzen 5 5600X CPU，单进程 BLAS 一线程，树模型二线程。墙钟按各进程单调计时，任务重叠不累加。评分含历史回放、两个线性端点、原站及移植合并、树对照和全部检查，不是 BRM 单独耗时。未占用共享 GPU。
- 独立按原始事件逐秒检查测试三元组全部身份、列表数和候选总量，复核两站输入哈希、模型及锁、私人结果文件、真实目标的预算及全候选预算上限。见[技术门](gate.json)。通过后才生成[统计](stats.json)和[运行回执](statistics_receipt.json)。先计算两个站点的完整指标，再按主次族汇总，未改样本。两列为全零差，按登记使用零宽区间、双侧 p=1。
- [指标](metrics.csv)为按查询等权的期望。对照中 base 是去掉同一拟合中反向加分的排序，不是重新拟合的消融。两站树模型均固定 32 轮。训练时正例居首，可能影响排序损失初始同分处理，测试前所有候选使用统一哈希键，算法侧不可见正例位置。此次没有把旧名单上训练的图网络改称为新站的对照。
- [配对表](contrasts.csv)中 estimate 为左减右，lo/hi 是逐项百分位区间，lower/upper 是分族同时界，p_holm 为族内校正，pass 仅表示正向双条件通过。source_equal、destination_equal 和 time_equal 分别将组内均值再等权，delete_min/max 为逐个删除非空时间块的最小及最大均值。乘积权重为观测依赖敏感性分析。不能覆盖未知训练变动或网络干扰。
- [胜负账表](account.csv)作为事后描述，按 1e−12 区分数值零，正负部分对所有查询取均值，不引入新假设检验。测试回执中的 safety 是对整张名单先取候选最大损失等诊断，再按查询汇总。n_bound.positive 为全加分至少令一人超预算的查询数。max_draw_loss 是支持中一次输出最差的损失。x_ 前缀表示使用另一站整套线性系数，两站日历未对齐，仅作离线迁移。
- 登记计算遵守研究设计，真实结果分别包含有利、不利与不确定情形。未公开事件、身份、候选、逐查询排名、训练系数、树权重、内部工作路径和论文。公开摘要哈希不等于相应私有数据。

2026-12-29 00:31:16 UTC 在主结果发布后对新推论进行[逐查询事后复核](corollary.py)，未更动登记、两站预测结果或任何检验。全部计数均按查询，未按独立人员计数。

## 复算入口

公开核验在本目录运行 `python -B validate.py`。读取 SHA256SUMS.txt 检查全包字节。小规模线性规划在 lp 子目录运行，另有 check_merge.py 核验生产实现。请在副本执行会写文件的检验。

完整复跑请置于新目录。以 rel 为代码目录，仅复制根目录的 Python 脚本、protocol.md 和 sources/positive_time.json，另建与 rel 同级的 private 和 sources，将两份来源 ZIP 原样放在同级 sources。保留原始目录不动。Python 3.12.10，NumPy 2.5.3，SciPy 1.18.1，LightGBM 4.6.0，OPENBLAS_NUM_THREADS 和 OMP_NUM_THREADS 设为 1，不得使用 -O。依次执行

```
python -B rel/fit.py digg
python -B rel/fit.py slashdot
python -B rel/lock.py
python -B rel/test6.py digg
python -B rel/test6.py slashdot
python -B rel/validate.py --private
python -B rel/account.py
python -B rel/recheck.py
python -B rel/corollary.py
```

同一环境的数值结果可与公开表相核。时间、文件名相关元数据和新锁的哈希应独立记录。全量三元组筛选使用记录目标，预测名单只由历史决定。预分配大小与哈希破同分的键表使用了离线文件中出现过的 ID 集合，未出现的项始终由历史掩码排除，其存在不会改变已出现项的相对次序。跨站泛化与线上因果效果必须区分。
