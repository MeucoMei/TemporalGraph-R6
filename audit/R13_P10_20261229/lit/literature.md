# P10 多源查新与主张边界

## 范围与可重复记录

2026-12-29 UTC。登记前启动检索，登记后追加定向先例核查，未据此改变冻结算法。学术检索 MCP 未提供，改用 Crossref 公开 API、可检索的 arXiv 及网页原文。预检曾遇 PubMed 与 Crossref TLS 失败，后者重试成功。OpenAlex 发生 TLS 错误和 HTTP 429 后停止请求。未取得 Scopus、Web of Science 或中文库查全结果。没有把无返回当成阴性证据。

- [40 条检索式](retrieve.py)，每条最多 25 项，含相对效果、风险校准、选择性处理、两阶段候选、首次关系及历史互惠。Crossref [初查](queries.csv)命中 874 条，[补查](retry/queries.csv) 5 式命中 125 条。[初查题录](hits.csv)与[补查题录](retry/hits.csv)合并共 999 条，按小写 DOI 去重后 [891 条](combined.csv)。全部有 DOI，不同 DOI 可能对应同一研究的不同版本。元数据年份按接口保存。
- [规则筛查](combine.py) 标出 148 条题名线索，不等同于全文纳入。另对 14 个 DOI [逐一核对](checked.csv)，8 项在题录中且标题相符，6 项定向补充。保留原响应哈希、时间和失败记录。[程序](verify.py)。未将定向补充加入 891 条。
- 另查 “relative effectiveness”, “ranker selection”, “query performance prediction”, “predict performance difference”, “post selection calibration”, “learning to defer”, “conformal risk control”, “candidate generator evaluation” 及其组合。下面列出与判定最相关的原文与出处，未把网页搜索结果页当作论文证据。搜索并非穷尽式系统综述。没有从公开搜索提交文本、私有稿件或逐查询记录。

## 最接近的先例

|先例|与本研究的关系|
|---|---|
|Balasubramanian 与 Allan，[Learning to Select Rankers](https://ciir-publications.cs.umass.edu/pub/web/getpdf.php?id=937)，SIGIR 2010，[Modeling Relative Effectiveness to Leverage Multiple Ranking Algorithms](https://ciir-publications.cs.umass.edu/pub/web/getpdf.php?id=971)，CIIR IR-808，2011|ReEff 使用排名分数和检索特征估计候选排序器相对基准的效果差，直接覆盖了“回归相对收益”这一宽泛主张。P10 不以直接预测本身主张首创。本轮没有重现 ReEff 的原始搜索引擎与训练集。|
|[选择性查询扩展](https://doi.org/10.1145/2348283.2348354)、[多基线风险](https://doi.org/10.1145/2911451.2911511)、[选择性查询处理](https://doi.org/10.1145/3608474)、[Chifu 等的查询表现诊断](https://arxiv.org/abs/2504.01101)|逐查询切换、比较劣化风险与查验效果预估器均有明确先例。P10 额外区分总体和历史双向无记录的条件贡献。|
|[Mozannar 与 Sontag](https://arxiv.org/abs/2006.01862)、[Mao 等，ICML 2024](https://proceedings.mlr.press/v235/mao24d.html)|在多个专家间作代价敏感的选择已有研究。本轮所有候选排列在同一条历史标签上可评分，仅评估预先提名的一个方案与保留锚点的选择。没有人机委托标签。|
|[Learn then Test](https://arxiv.org/abs/2110.01052)、[Conformal Risk Control](https://arxiv.org/abs/2208.02814)、[Guo 等的推理期随机排名](https://arxiv.org/abs/2306.07188)|有校准数据并不自动得到有限样本风险控制。P10 的选择后偏置修正没有进行共形检验、阈值学习或有限样本错误率认证。|
|[Jin 与 Ren](https://arxiv.org/abs/2403.03868)、[Bao 等，JMLR 2025](https://jmlr.org/papers/v26/24-0452.html)、[Noarov 等，ICML 2025](https://proceedings.mlr.press/v267/noarov25b.html)|区分选择条件保证、在线选择的错误覆盖率和与决策相关的预测要求。本轮只按被提名的方案分组，在时间外校准段估计残差平均值。不能推出每个用户、每种时点或再次筛选后的校准。|
|[多阶段候选生成](https://doi.org/10.1145/2484028.2484132)、[候选生成器的离策略估计](https://doi.org/10.1145/3705328.3748057)、[固定候选的选型变化](https://doi.org/10.1145/3773078.3831829)|候选可达性与下游策略评价已有研究。P10 固定全体合格收件人，改变可送入前十的排列集合，逐事件核算可达、遗漏和挤出。没有估计实际展示后的反应。|
|[多人群前十排序](https://doi.org/10.1016/j.ipm.2021.102707)、[互惠推荐](https://doi.org/10.1145/3366424.3383295)、[最大最小公平排序](https://doi.org/10.1145/3447548.3467349)、[时序图基准](https://arxiv.org/abs/2307.01026)|双向匹配、群体曝光与时序图评估有各自的评价目标。本文所谓陌生以地址间无双向历史为准。给定已知发送时刻，关心收件人位置，不能解释为稳定的现实关系或人群公平。|

## 可以主张的具体增量

把同一发件人同秒的决定与各目标的评分分开，量化从新增前十机会到实际新增命中再扣除挤出的差距。将时序外的选择后残差修正与总体、陌生贡献双重条件放在一个可反驳的实验中。可达分解是集合恒等式，收缩是惩罚最小二乘，误差界依赖给定误差，均不主张通用数学工具首创。方法是否有增量要看相同特征的强树、校准期最优固定方案及逐项消融。无直接代码级 ReEff 复现、无线上干预、无跨站共享模型的零样本推断。
