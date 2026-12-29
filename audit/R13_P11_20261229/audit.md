---
study: P11
date: 2026-12-29
stage: mechanism-screen
technical: PASS
disposition: NOT_ADMITTED
---

# P11 实验日志与复核说明

以[父提交](https://github.com/MeucoMei/TemporalGraph-R6/commit/f3e6688563c20affc564740aadfa05f89ebc0cb7)为基础。[预登记](https://github.com/MeucoMei/TemporalGraph-R6/commit/4e364bd31db6bc70865aaee0396f7a7b5ba8fd79)先提交、回读比对三项文件，再进行 P11 特征提取。登记之前完成文献、结构计数及公开清单核验，已知旧结果。本轮封锁针对新增诊断流程，不代表未见过这些流。没有选择其他网络。未执行新模型开发、推理扩展或投稿。

## 实际时序及成本

以 UTC 记录。Python 3.12.10、NumPy 2.5.3、SciPy 1.18.1、LightGBM 4.6.0。CPU 各站串行，树与 BLAS 各限一线程，GPU 用时零。源文件按旧版结构清单、事件读取函数和原件摘要绑定。运行结束后再次核对 P8、P9、P10 各 7 项本地交付摘要、70、83、94 项公开清单。没有重算或覆盖历史结果。

|站点|拟合病例|拟合四组秒|评估病例|评估四组及配对秒|
|---|---:|---:|---:|---:|
|Facebook|10,730|[12.554](facebook_fit.json)|4,641|[4.536](facebook_score.json)|
|希腊语维基讨论页|6,417|[8.425](greek_fit.json)|3,316|[3.532](greek_score.json)|
|Linux 邮件列表|11,711|[16.150](lkml_fit.json)|4,971|[6.978](lkml_score.json)|
|Hacker News|27,722|[42.315](hn_fit.json)|15,534|[13.089](hn_score.json)|
|W3C|5,388|[6.235](w3c_fit.json)|2,983|[2.410](w3c_score.json)|
|Enron|24,471|[27.488](enron_fit.json)|9,259|[9.820](enron_score.json)|

- [合成历史核对](self.json)检查 219 个场景、180 次穷举匹配、69 个边界及 139 项排列期望。[评分自检](tests.json)检查 300 个含并列排名的样例与 2,000 个信号样例。合成不计入实证。
- [拟合](logs/train.log)用时合计 113.166 秒，最后一个站点结束于 04:43:52.776。04:44:45.497 创建[统一验证锁](lock.json)，SHA-256 为 `bd39c3e9295f4ce974807e79bc18120c3a290e8cd54fc8bd9dd5a18eed923d3c`。绑定登记、读入与分析代码、自检、拟合回执、24 份模型摘要。评估前核对锁内哈希。
- [六次评估](logs/score.log)各站单次，计时合计 40.364 秒，最后于 04:45:36.458 完成。该时间包含构造风险集和匹配，合计时长排除部分解释器启动和站间间隔。[准入检查](gate.json)核对样本与输出哈希、分段、信号、配对及原始分数到指标的换算。[统计](stats.json)于 04:45:38.094 开始，用时 3.950 秒。
- [第二套汇总实现](check.py)以单独列定义和数值核算复核指标、重采样、同时区间、Holm 和平衡。[结果](recheck.json)为 618 个比较，最大绝对误差 8.66×10⁻¹⁵，容差 10⁻¹¹。两份代码共享封存评分，不能视作独立研究团队复现。
- 事后只读[独立重建](diagnose.py)以另一套合法性、抽样顺序、共同邻居集合和匹配搜索核对了六站历史训练抽样摘要及评估抽样摘要、814,080 组候选时序特征和 1,893 个匹配身份及差值。82 个等距匹配均在 Enron，按原编号规则处理。只读取冻结树的分裂索引和既有分数，未再次运行推理。成功重建用时合计 57.507 秒。[附加回执](diagnostic.json)不参与检验选择。

## 事故、修复及限制

1. 阅前检索发生 TLS 错误及 OpenAlex 429。[日志](lit/queries.csv)保留全部请求结果。写 15 条定向 DOI 的首份核对表时原盘可用空间耗尽，留下零字节表和[错误堆栈](repairs/doi01.log)。保留原始空件，按原查询重试成功，核对表及全部结果在单独工作区整理。[成功日志](logs/checked02.log)。未清理用户文件。
2. 统计结束后的附加审计已重建六站，但首次 JSON 持久化因 NumPy int64 失败。[初版脚本](repairs/diagnose01.py)、[未写完的文件](repairs/partial_diagnostic.txt)与[首轮记录](repairs/diagnose01.log)保留。只把平局计数转成 Python int，重新执行只读审计，[第二轮日志](logs/diagnose02.log)与首轮打印的非耗时字段完全一致。未改锁内文件。公开堆栈仅隐去机器路径。
3. 发布前的[第一版公开核对脚本](repairs/public_check01.py)把安慰剂列分别以 float32 归约的三个均值当作精确可加，首站差约 1.08×10⁻¹⁰。针对这一列从原封存数组重新逐项核对实际存储的字符串，六站五字段全部精确一致，见[独立回执](window_check.json)与[核对脚本](inspect_windows.py)。未改任何 CSV、检验公式、容差或判据。
4. 统计采用标准均值差和乘积重采样。恒定差不通过，区间退化不等于总体等效。Facebook 仅六对，匹配信号差的 Holm p 虽为 0.004799，同时区间跨零，且样本和匹配均不达标。极稀疏、同号差值和正的指数权重可产生过小的中心经验 p，不宜单独解读。未增补新的显著性路径。
5. 末次时间对应的是单一截点的两段年龄，非纵向两个完整快照。打乱参照只守每一窗的边际，不保留跨窗同一人映射。活动分层与连续协变量只减少可见混杂。剩余不平衡、主题或共同曝光、采样和单次拟合不确定性均限制推断。

## 复现

仅核对公开文件时，下载此目录并在正常 Python 环境运行 `python -B verify.py`。按字节保留换行。公开摘要不能反推出未公开的数据或重建整个重采样分布。

独立执行需合法获取原始网络，在空白工作区的 rel 子目录只复制 inputs.json、protocol.md 及 events.py、probe.py、self.py、check.py、inference.py、evaluate.py、diagnose.py。环境变量 P11_ROOT8、P11_ROOT9、P11_ROOT10 分别指向相应版本工作目录，每个有原版 rel（含 history.py、SHA256SUMS.txt 和 sources 结构记录）及含合法原件的同级 sources。Hacker News 还需要相应月份的归档及已登记边表。不得在已有输出或公开包中重跑。顺序执行，遇到失败先保留证据并停止。以下示例为 PowerShell。

```powershell
$env:OMP_NUM_THREADS='1'
$env:OPENBLAS_NUM_THREADS='1'
$sites='facebook','greek','lkml','hn','w3c','enron'
function Invoke-StudyCheck {
    python -B @args
    if ($LASTEXITCODE -ne 0) { throw 'check failed' }
}
Invoke-StudyCheck rel/self.py
foreach ($s in $sites) { Invoke-StudyCheck rel/probe.py $s }
Invoke-StudyCheck rel/check.py self
Invoke-StudyCheck rel/evaluate.py lock
foreach ($s in $sites) { Invoke-StudyCheck rel/evaluate.py $s }
Invoke-StudyCheck rel/evaluate.py audit
Invoke-StudyCheck rel/inference.py
Invoke-StudyCheck rel/check.py final
Invoke-StudyCheck rel/diagnose.py
Invoke-StudyCheck rel/inspect_windows.py
```

本轮不公开历史通信、地址身份、候选、配对身份、逐事件结果、权重或论文。哈希和清单用于核对版本，不是数据使用许可。
