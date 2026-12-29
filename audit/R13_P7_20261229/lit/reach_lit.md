# P7 事后可达性定理的定向补查

2026-12-29 UTC。依据 reach.tex 的命题和证明定向查找先例。本记录只涉及定理，未调取任何私有名单、标签、模型或实验输出。定理产生于查看结果之后，不能追溯登记为原确认性检验。

**结论。** 本轮未定位到同时给出下述紧界、可达构造和零概率充要条件的既有论文。期望曝光、边际位置概率、排列凸包、次模函数单调化及贪心取基已有明确先例。适合主张的是在特定约束下将进入前 K 的最大概率写成闭式，并证明个体下限与全部嵌套约束能同时满足。该判断不等同于全球首创。

## 核对的命题及边界

原前 K 位全部是活动的无反向接触候选，至少一名有反向接触者也在活动集合内。活动位置使用原位置的严格递减折扣。设 $S_j$ 是无反向接触候选按固定代理排列的前 j 名，$C_j$ 是最优 j 个活动位置的折扣和，$b(S_j)$ 是该子集原有折扣和。逐项期望折扣损失预算 $\varepsilon\ge d_K$ 时，指定活动外组候选进入前 K 的最大概率为

$$B=\min\{1,\min_{K\le j\le a}(C_j-b(S_j))/(d_K-d_{j+1})\}.$$

上界来自进入事件至少占用一个高折扣位置。难点是用同一个分布达到所有约束共同允许的上界。命题构造把指定对象随机放在 K 或 a+1，余下队列使用独立于放置事件的公共随机顺序，再证明扣除个体下限后的链上贪心向量可行。由此指定对象的最大概率与至少一名外组对象进入的最大概率相同。不能据此推断所有外组对象同时享有该概率，也不能将可行域极值当成效用最优解的实际概率。

对任意正预算，零概率当且仅当至少一个 $j\ge K$ 的受保护前缀原已占据最佳 j 个活动位置。必要性在小正预算下用与恒等排序混合得到。零预算不在该推论内。此处前缀是按代理选定的对象子集，约束其跨位置的期望折扣总和，区别于每次输出前 j 个位置的组人数下限。

## 最接近的已核对工作

- [Singh、Kempe 与 Joachims，NeurIPS 2021](https://proceedings.neurips.cc/paper/2021/file/63c3ddcc7b23daa1e42dc41f9a44a873-Paper.pdf)直接约束进入前 k 的概率，使其与潜在能力分布下的应得概率相关。这里求解给定另一批候选的曝光保护后所能达到的最大进入概率。
- [Singh 与 Joachims，2018](https://arxiv.org/abs/1802.07281)提出曝光约束下的随机排序优化。[Gorantla 等，2023](https://arxiv.org/abs/2306.11964)研究个体边际约束和每次抽样的群体约束。单个对象的进入概率可由其位置边际求和，至少一人的进入事件一般依赖联合分布。两者最大值相等需要本命题的专门构造。
- [Kletti 等，2022](https://arxiv.org/abs/2202.03237)和[组效用前沿扩展](https://arxiv.org/abs/2402.14305)处理可实现曝光向量与分解。[Rado 定理综述](https://arxiv.org/abs/2109.01746)给出主序、双随机变换和排列凸包的等价性。任一折扣期望向量的分解并不自动保持指定进入概率。
- Bach 的[命题 B.5](https://arxiv.org/pdf/1111.6453#page=157)和[命题 3.2](https://arxiv.org/pdf/1111.6453#page=23)分别对应对超集取最小的次模单调化，以及沿链取差的贪心基。应单独证明本问题中 $C'_{|T|}-\ell(T)$ 非负及单调化后仍保留所有前缀所需余量。标准工具本身不宜写作本研究新定理。

## 检索范围

10 组共 30 条英语网页检索式，另定向查看关键论文摘要及正文段落。下列为实际检索式，不含全文内查找。未穷尽订阅数据库、非英文文献或不同术语描述的组合优化结果。部分检索返回概率数据库的对象排序、匹配或一般配额约束，未将这些结果计作同一定理。Bach 作者版网页检索可见命题，全文工具直连失败，另用 arXiv 版复核编号。

~~~text
a  "probability" "top-k" "exposure constraints" individual bounds stochastic ranking expected exposure fair ranking feasibility lower bound randomized ranking selection probability
a  "exposure" "probability of appearing" "top k" stochastic ranking bounds fairness ranking marginal rank lower bounds selection probability fair exposure odds
a  rankings "top-k" "maximum probability" item selection marginal constraints exposure fair randomized ranking tight upper bound feasibility guarantee probability ranking
b  "expohedron" probability top k inclusion constraints rankings marginal feasible polytope fairness permutations query maximum exposure upper bound
b  polymatroid "exposure" feasibility lower bounds stochastic ranking permutation polytope individual fairness group constraints ranking "probability" prefix
b  randomized rankings marginal constraints fair "top-k" inclusion probability ex ante ex post group fairness marginal bounds assignment distribution ranking constraints ranking decomposition
c  "maximum probability" "random assignment" assignment matrix decomposition specified agent ranking matching attainable probability ex-post lottery decomposition marginals distribution fairness tight bound
c  ranking possible top-k membership maximum probability partial information marginal probabilities constraints rank top k tight bounds rank polytope randomized rankings bounds
c  laminar constraints individual fairness group randomized ranking lower bound item top-k position ranking prefix exposure decomposition marginal constraints arbitrary group
d  "polymatroid" "lower bounds" contraction greedy box submodular function nondecreasing monotonization polytope Chekuri
d  "polymatroid" "monotone closure" submodular min supersets nondecreasing function greedy submodular constraints Edmonds
d  majorization Rado theorem permutahedron convex hull permutations majorization bounds subset prefix inequality polymatroid ranking theorem
e  "bounding" "top-k" "marginals" rank guarantees Sherwood Aoki site:proceedings.mlr.press
e  "rank" "marginals" "ranking" "tight" probabilistic rank upper bounds events randomized ranking top K constraints individual fair inclusion probability worst case
e  "probability" "fair rankings" "ex-post" "marginal" "top" lower bound probability rank item ranking fairness uncertainty individual group position probability
f  "submodular" "monotonization" "supersets" greedy Chekuri polymatroids min nonnegative submodular functions
f  "non-decreasing" "submodular" monotone envelope minimization over supersets submodular function Francis Bach form monotonization
f  Edmonds polymatroids submodularity greedy algorithm submodular optimization theorem lecture notes linear programming greedy polymatroids
h  "randomized ranking" "top-k" "tight" "probability" constraints item exposure eligibility attaining individual "fair" rank top-k recommendation individual chances attainable position guarantee
h  "exposure" "rankings" "tight bounds" position bias fair ranking probability individual constraints restrictions assignment feasible exposure maxima selection probabilities
h  "group" "sampling" "lower bounds" rank fair top k "marginal" constraints selection qualifying equal opportunity probability feasible maximum tight selection chance items exposure impossibility
i  "Fairness in ranking under uncertainty" probability of being ranked top k probability chance optimal item Kempe fairness bounds
i  "sampling individually-fair rankings" probability ranked highest positions rank k individual guarantee randomized bound individual fairness programming
i  "marginal" "fair" "sampling" probability top k individual group ranking ex post probabilities marginals decomposition Budish random assignment implementability
j  site:di.ens.fr Bach "Greedy algorithm" "Proposition 3.2" submodular functions base polyhedron "Proposition B.5"
j  "On the feasibility of" Birkhoff von Neumann generalizations random assignment constraints marginals lotteries Budish Che Yilmaz bi hierarchy implementation assignment polytope laminar
j  "maximum probability" "top-k" stochastic fair ranking "bounds" "exposure" rankings upper probability sorted prefix arbitrary polytope conditional position probabilities ranking distribution
k  "achievable" "exposure" "top-k" opportunity constraints probability inclusion ranking polytope reachability permutation cumulative prefix known constraints
k  "zero probability" "top-k" fairness exposure sampling ranking stochastic guarantee eligible candidate top-k feasible distribution probability exposure constraints exclusion candidate
k  "exclusion" "top-k" fair ranking individual exposure guarantee impossibility ranking fairness individual harm lower bound exclusion maximum probability exposure item ranking
~~~
