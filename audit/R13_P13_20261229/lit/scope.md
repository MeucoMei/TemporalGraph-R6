# P13 登记前查新与现有研究的重叠

检索于 2026-12-29。围绕接触机会与选择、推荐曝光与成边、内容价值与转化、偏差与时序泄漏、可复用公开数据分面。Crossref 34 式，每式取前 25 个。首轮 28 式成功，重试补 5 式，最后补齐第 26 式。850 条，按 DOI 去重 822 个，包含版本和弱相关项。OpenAlex 返回 429，未计入。以任务及字段接近程度选 15 条 DOI 直接复核，其中 9 条与首批候选题名匹配、6 条补查。另查 arXiv、论文、官方仓库、字段说明与实际文件头。不是 822 篇逐篇精读。无付费库完整导出、独立双人筛选或全球新颖性证明。检索失败及补齐记录保留。主要英文词组、时间、返回摘要和排序见 [首轮](queries.csv)、[重试](retry.csv)、[第26式](topic26.csv)、[重点核对](checked.csv)，对应 [首轮记录](hits.csv)、[补充记录](recovered.csv)、[末批记录](final26.csv)。首轮 works 表不含补取结果。

## 最接近的先例与可证伪要求

|先例|与本问题的重叠|对本次研究的限制|
|---|---|---|
|[Opportunity and Choice in Social Networks](https://doi.org/10.2139/ssrn.1115748)、[兴趣社区中的成边和信息传播](https://doi.org/10.1140/epjds12)|能遇到谁与遇见后选择谁有不同来源。|仅拆分阶段不能主张首创。|
|[Aiello 与 Barbieri 的 Tumblr 研究](https://www.lajello.com/papers/wsdm17link.pdf)|已把推荐展示与关注关系创建日志匹配，还比较了图演化。Flickr 部分没有对应推荐数据。|曝光连到成边本身已有直接先例。必须说明抽样、资格与归因条件。|
|[LinkedIn 大规模随机实验](https://www.science.org/doi/10.1126/science.abl4476)|推荐干预改变新关系和就业结果。|观察到的曝光差异不能替代随机干预。|
|[基于偏置反馈的排序](https://arxiv.org/abs/1608.04468)、[Recommendations as Treatments](https://arxiv.org/abs/1602.05352)、[短视频位置偏差](https://doi.org/10.1145/3604915.3608777)|是否展示、位置和观察概率影响反馈。|没有未展示候选和已知倾向时，不用伪造权重声称校正。|
|[KuaiRand](https://arxiv.org/abs/2208.08696)、[RecFlow](https://github.com/RecFlow-ICLR/RecFlow)、[KuaiLive-M3 原文 §3](https://arxiv.org/html/2607.24862v1)|分别提供随机替换、分阶段候选、跨域直播会话和反馈。|不能跨库拼接匿名用户。随机视频不等于随机建立关系。|
|[动态专长](https://doi.org/10.1016/j.ipm.2019.02.017)、[动态图文本](https://doi.org/10.1007/s10994-023-06475-x)|历史信息价值与兴趣可建模。|停留只测行为吸引力，不是经用户验证的有用性。|
|[同质性混杂](https://arxiv.org/abs/1004.4704)、[时间偏差](https://doi.org/10.1093/ije/dyac067)|共同选择与时序处理可制造差异。|进入直播间本身就是一次选择。用本次停留、点赞或未来活跃度预测本次关注均不合适。|

补充网页定向检索包括 “link creation recommendation impressions Tumblr”, “people you may know recommendations experiment connections dataset”, “RecFlow realshow follow”, “KuaiRand is_follow”, “KuaiLive-M3 show timestamp follow”, “history creator follow interaction dataset”, “social link formation impression logs datasets”, “profile views dating exposure first messages”, “微博 关注 推荐 曝光 候选集”等。开放网页检索不构成可穷尽的系统综述。以上为实际影响设计的候选和排除理由。贡献上限取决于资料可识别范围。阶段分解、曝光预测、观看价值代理或普通特征拼接均不能单独宣称原创。
