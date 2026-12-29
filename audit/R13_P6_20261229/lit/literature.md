# P6 文献查新与贡献边界

检索日期为 2026-12-29，时间戳使用 UTC。范围涵盖信息检索、推荐、公平排序、排序稳定性与有向时间网络。本审计只使用公开文献与拟研究的数学设定，未读取实验表现。它可用于判断论文应如何陈述贡献，不能证明全球优先权。

## 哪些主张有先例

**风险预算、逐对象保护、二元加分、排序随机化和共用阈值各自都已有紧密先例。** 值得检验的贡献较窄。固定候选和原排序后，把反向交互带来的单向跨越限制在两条保序队列之间，给每一个可能的目标设定相对原排序的期望倒数名次下限，利用同一位置折扣下的交换收益与代价求解。若能证明各行松弛解可以同时实现，并展示相对于通用求解器及简单混合策略的实质效益，就有理由主张一个特定问题的精确算法。检索未发现完整重合的解法，结论仍有不确定性。

| 研究 | 本次核对的相关点 | 对 P6 的约束 |
|---|---|---|
| [Singh 与 Joachims，Fairness of Exposure in Rankings](https://arxiv.org/abs/1802.07281)及[作者版全文](https://www.cs.cornell.edu/~tj/publications/singh_joachims_18a.pdf) | 双随机位置概率矩阵、线性曝光约束、效用优化和随机排序实现 | 取位置权重为 1/r，逐候选期望倒数名次下限本身就是线性曝光约束。限制每次输出的交叉集合会额外限制策略支持集 |
| [García-Soriano 与 Bonchi，Maxmin-Fair Ranking](https://arxiv.org/abs/2106.08652) | 在群体约束下用排序分布保护期望满意度最低的个体 | 保护未知目标已有数学类比。这里应明确给定相对于原位置的下限并最大化代理效用，与最大最小满意度区分 |
| [Gorantla 等，On the Problem of Underranking in Group-Fair Ranking](https://proceedings.mlr.press/v139/gorantla21a.html) | 用新旧名次之比控制个体下移 | 倒数名次差对前排有更大权重，且期望约束允许少数实际排序大幅下移。两种保证不能直接比较强弱 |
| [Gorantla 等，Sampling Ex-Post Group-Fair Rankings](https://arxiv.org/abs/2203.00887)及[Sampling Individually-Fair Rankings that are Always Group Fair](https://arxiv.org/abs/2306.11964) | 组内保序抽样、每次实现的组约束与个体随机约束、受限效用优化 | 双队列与随机抽样不足以构成创新。需说明每次输出均满足队列和交叉限制，风险预算只在期望上成立 |
| [Kletti 等，Introducing the Expohedron](https://arxiv.org/abs/2202.03237)、[Diaz 等，Evaluating Stochastic Rankings with Expected Exposure](https://arxiv.org/abs/2004.13157) | 直接在期望曝光空间研究效用前沿，按曝光评价随机排序 | 比较最优值、构造复杂度和支持集，报告策略的精确期望。任意实现相同曝光的分解未必遵守逐次保序 |
| [Celis 等，Ranking with Fairness Constraints](https://drops.dagstuhl.de/entities/document/10.4230/LIPIcs.ICALP.2018.28)、[Biega 等，Equity of Attention](https://arxiv.org/abs/1805.01788)、[Saito 与 Joachims，Fair Ranking as Fair Division](https://arxiv.org/abs/2206.07247) | 前缀配额、跨请求注意力分配、个体影响公平 | 反向关系是历史特征，不能据此宣称社会群体公平。单次查询上的策略期望也不等价于跨查询摊销 |
| [Stanley，Two Poset Polytopes，第 1 节](https://math.mit.edu/~rstan/pubs/pubfiles/66.pdf) | 序多面体的顶点可由偏序上闭集的指示向量刻画 | 同一均匀阈值把单调概率向量切成嵌套的 0/1 集合是基础构造。需证明交叉偏序与可行合并等价、预算解具有所需单调性 |
| [Mathioudakis 等，Affirmative Action Policies for Top-k Candidates Selection](https://arxiv.org/abs/1905.09947)、[Gale 与 Marian，Explainable Disparity Compensation](https://arxiv.org/abs/2307.14366)、[Yan 等，Explaining Rankings with Hidden Group Bonuses](https://arxiv.org/abs/2605.29444) | 组加分的正向选择、补偿与逆向解释 | 分数差决定跨越临界点很自然。应比较固定加分、单一安全加分及受限随机合并 |
| [Wang 等，Robust Ranking Models via Risk-Sensitive Optimization](https://www.microsoft.com/en-us/research/publication/robust-ranking-models-via-risk-sensitive-optimization/)、[Gupta 等，Safe Deployment for Counterfactual Learning to Rank](https://arxiv.org/abs/2305.01522) | 平均效益会掩盖查询损失，反事实排序可用曝光风险约束部署 | 报告受损、持平、受益的比例与幅度。概率估计误差、曝光偏差和固定名单上可能的位置损失属于不同风险 |
| [Gupta 等，Practical and Robust Safety Guarantees](https://arxiv.org/abs/2407.19943)及[同团队 PRPO 短文](https://arxiv.org/abs/2409.09881) | PRPO 通过裁剪相对于安全策略的比率，限制排名策略偏离及指标退化，强调不依赖特定用户行为假设 | 不能宣称首次在未知用户行为时限制性能退化。P6 的识别点是固定查询、固定候选、受限交叉和逐项可计算证书。两篇按同一研究线处理 |
| [Campbell 与 Moskovitch，Local Stability of Rankings](https://arxiv.org/abs/2603.09724)、[Pang 等，SetRank](https://arxiv.org/abs/1912.05891) | 排序对微小变动的稳定性与候选集合上下文建模 | 不能泛称首次利用候选分数差或候选间信息。顺序置换和重复分数应单独核验 |
| [Cheng 等，Predicting Reciprocity in Social Networks](https://files.clr3.com/papers/2011_reciprocity.pdf)、[Lee 等，Link Prediction with Social Vector Clocks](https://arxiv.org/abs/1304.4058) | 互惠关系预测和时序交互特征均有长期积累 | 将反向边作为特征不构成互惠机制新发现。仅凭预测收益无法证明心理或社会因果机制 |
| [Cornell 等，Are We Really Measuring Progress?](https://arxiv.org/abs/2506.12588)、[Bansal，Shortcut Learning From Sampled Candidate Lists](https://arxiv.org/abs/2612.40226) | 负采样影响指标解释，某些基准的名单自身可泄露答案 | 预测函数不接收正例索引仍可能受名单生成方式影响。后者为近期预印本，披露的特定基准问题不能直接断言在其他数据上成立 |

## 需要证明和反证的环节

1. 对任何候选 i，设原位置为 r_i，实际随机位置为 R_i。若 E[1/R_i] ≥ 1/r_i − ε 对所有 i 成立，则对固定名单上任意事先给定的单一正例分布同样成立。这里的期望仅对策略随机性取值，不能解释为真实成功概率或每次都不受损。若目标在观察随机输出后才确定，该推论需额外条件。
2. 对两个相邻名次 k 与 k+1，一次交换转移的位置权重为 1/k − 1/(k+1)。若以同一位置折扣、固定代理权重加权，单位下移成本的代理收益为两者代理权重之差。此时才有分数背包解释。这里的代理权重可以保序，却未必校准为真实概率。若用平均并列名次，必须另证单次交换恒等式或显式区分评估与策略的并列约定。
3. 逐行背包的最优值先是一个松弛上界。需证明统一预算、前缀次序及交叉偏序会使行解兼容。若使用不同预算、多个方向或不同折扣，不可无证明推广。共同随机阈值只保证已有嵌套关系被保存。应以小规模枚举所有允许合并的概率 LP 检验最优值、预算和支持集，并覆盖全并列、无跨越、零预算、单组等边界。
4. 公平对照应区分是否引入反向特征、是否改变名单、能否利用候选顺序。可比较原排序、完全加分、满足同一预算的两个端点整体随机混合，以及受限策略。若只有损失收窄，论文就只能报告损失控制。跨平台改进、原验收标准是否通过及相对强模型优势均须独立给出证据。

## 检索及可复核性

- 先用 16 条宽检索式，再用 8 条随机排序专项检索式，分别请求 Crossref 的 bibliographic 查询与 OpenAlex 的 search 查询，每式每库取默认排序前 20 条。两轮成功请求为 32/32 和 16/16，返回 622 和 267 条记录，包含无关及重复项。各轮初步去重后为 547 和 246 条，合并后为 766 条。以小写 DOI 或规范化英文题名和第一作者末词匹配，保留首次记录。数据库与作者写法差异可能造成误合并或遗漏，记录数不能当成阅读全文的数量。
- 同步做定向网页检索，核对上表列出的论文原始摘要、公开论文页面或相应全文段落。关注是否同时具备逐项相对下限、二队列受限交叉、同折扣代理效用和精确可实现解。表中也纳入定向检索发现的文献。web_followup.csv 另列最后三组追加网页检索的 10 条查询，不计入数据库命中数。预印本链接用于定位原文，同行评审状态须按出版记录确认。
- 两轮目录中的 queries.csv 记录检索式、URL、时间、请求状态和响应摘要值。hits.csv 记录返回位置及本轮 work 编号，works.csv 记录题录。crosswalk.csv 将轮次和本轮编号映射至 merged.csv。只存题录及摘要值，未归档接口整份响应。可在本目录依次执行 `python -B retrieve.py recheck`、`python -B randomized.py recheck/randomized` 和 `python -B merge.py recheck`，使用新的输出目录。索引和排序会随时间变动。
- 此次为定向查新。未对所有题录进行双人全文筛查，未穷尽订阅索引、专利及非英语文献，亦未完成全面前后向引文追踪。最应继续追查的是约束随机排序中逐对象曝光底线、两链合并与特殊位置折扣的组合已有何种精确算法。
