# P12 执行、复核和复现说明

## 历程

- 运行日 2026-12-29。机器记录为 UTC，校验按文件内 ISO 时间。前一研究为 [P11](https://github.com/MeucoMei/TemporalGraph-R6/commit/4693ca023039626de6212db05869e8a4527dd652)。本轮不读写其逐事件输出。先查新、试读结构和下载历史归档。查看了首月重复比例、消息头和部分月份时间差，未以成绩选择站点。下载回执和重试见 [输入](inputs.json) 及 [日志](logs.json)。网页索引样本仅做来源筛查。
- [先登记](https://github.com/MeucoMei/TemporalGraph-R6/commit/88fa592ad1f83f7e201ccdd942304336cff69ec8)，原始输入摘要逐条绑定。首次尝试读取清单时因正文摘要多写一个字母中止。[勘误记录](erratum.md) 与 [单独提交](https://github.com/MeucoMei/TemporalGraph-R6/commit/e98e38cac5f2ac2a457a3d0f82a4b0fe8751e324) 在转换成功之前完成。无其他实验重试、改窗、调参、按结果去站或重划检验族。
- 本机 CPU，Python 3.12.10，NumPy 2.5.3，SciPy 1.18.1，LightGBM 4.6.0。训练单线程。档案回执记录 UTC、墙钟秒、预热基底和私有输入摘要。[Python](py_archive.json) 18.52 秒，[Ubuntu](ub_archive.json) 14.08 秒。[测试](tests.json) 检查同秒合并、反向既往、引用、当前文字扰动及预热后首三天的截断一致性。时序保障依赖先前可见记录，不依赖全期归一化。帖子向量批量投影，投影基底和词表只从预热构造。根串不反向更新。同源同秒其他真项只从备选移除。
- 拟合回执 [Python](py_fit.json) 与 [Ubuntu](ub_fit.json) 各七份模型，含重建样本共 28.99 和 19.46 秒。统一锁于 05:23:11 UTC 生成，绑定源码、预登记、回执及模型。时间外 [Python](py_score.json) 和 [Ubuntu](ub_score.json) 开始于 05:23:17、05:23:45 UTC，分别 27.73、21.76 秒，含从头回放历史并逐字节核对拟合段特征、候选、安慰剂和查询摘要。两站完成后才联合统计。CPU 墙钟按段记录，不等同处理器核时。未运行 GPU 任务。
- [主复核](recheck.json) 对 31,605 个查询与模型组合枚举并列位置，复算真实项对数概率与五指标，复核表差、区间算术、Holm 和通过标记，最大误差 1.78×10⁻¹⁵。[追加审计](review.json) 只验证结果，不新增假说。用独立的邻接集合实现逐秒重建采样资格，查验时间外 85,785 个备选。使用同一已解析的档案和相同随机流，改用标准指数抽样接口、归一化权重后相乘及单独排序插值，核验重采样标准差、原始 p、临界值，最大误差 6.22×10⁻¹⁵。这是数值复核，不能独立证明档案完整。
- 逐文件摘要见 [清单](SHA256SUMS.txt)，其中不含清单自身及单独路径的报告副本。公开代码中的文件名是私有工作区相对路径。公开目录不含邮件、地址、原始词、逐条画像、排名、投影和分类器。

## 复核方法

任意干净目录中的公开包可直接运行 `python -B verify.py`。仅需标准库。复核字节清单、时间顺序、绑定、聚合指标差、区间、Holm 和结论。公开文件不能独立重建逐事件抽样及 Bootstrap。

若具有处理原材料的权限，使用全新空目录，将公开包的脚本、protocol.md、inputs.json、erratum.md 放入其 rel 子目录，先创建同级 private 子目录。勿在现成结果目录中重跑。以英语月份名环境、OMP_NUM_THREADS 与 OPENBLAS_NUM_THREADS 均为 1、UTF-8 运行以下程序。下载器核对原登记文件字节，档案变化则停止。检索日志由 lit 下脚本另行生成，检索库会更新。

```
python -B rel/acquire.py
python -B rel/archive.py
python -B rel/selftest.py
python -B rel/probe.py
python -B rel/score.py lock
python -B rel/score.py py
python -B rel/score.py ub
python -B rel/stats.py
python -B rel/check.py
python -B rel/review.py
```

重放会产生新时间戳和独立运行锁。不可覆盖原证据或把复跑当新样本。正文去引文依赖格式和词法，可能残留复制片段或人名。发件地址不用于跨站匹配。公开可访问不等于获作者单独同意，正式使用前应由研究者和机构核实数据使用、伦理、留存和隐私义务。
