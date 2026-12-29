# 登记前查新与否证边界

截至 2026-12-29。检索单位为公开元数据、可访问的摘要或原文。先按首次联系、语义动态图、专家路由与兴趣漂移、共同参与、暴露、社会选择及时间泄漏分面。保留 [程序](retrieve.py)、[检索词与尝试](queries.csv)、[命中](hits.csv)、[去重表](works.csv) 和 [单篇核对](checked.csv)。Crossref 30 式各取至多 25 个，748 条记录归为 691 个 DOI，含弱相关条目、版本和评议。OpenAlex 在网络错误后返回 429，未计为完成。按机制和任务相关性选 10 篇，另补 4 篇，单篇 Crossref 核对 14 条标题及 DOI，其中 10 条与检索表相符。辅以公开网页和 arXiv 专项检索。标题核对不等于全文复核。无 WoS、Scopus 完整导出和双人盲筛，不声称穷尽。

## 最接近的已有工作与对本研究的约束

|问题|可查证先例|因此不能主张的贡献及所需区分|
|---|---|---|
|历史文本增量|[社交网络动态链接与文本](https://link.springer.com/article/10.1007/s10994-023-06475-x)、[DTGB](https://arxiv.org/abs/2406.12072)、[动态文本图多模态](https://doi.org/10.1609/aaai.v40i32.39956)|动态链接加入文本已有充分先例。必须区分重复联系与双向均无边的首次直接回复。|
|兴趣同质与共同活动|[兴趣社区中的成边和传播](https://doi.org/10.1140/epjds12)、[共同元数据](https://arxiv.org/abs/1003.2281)、[同质性与声望](https://doi.org/10.1016/j.socnet.2018.05.001)|共同兴趣、共同对象与活动机会已被研究。控制图结构、长期文本相似和同串参与后才询问额外信息。|
|需求到应答|[专家推荐综述](https://arxiv.org/abs/1807.05540)、[主题专家](https://doi.org/10.1145/2396761.2398493)、[IP&M 的专家动态性](https://doi.org/10.1016/j.ipm.2017.04.002)、[时间画像](https://doi.org/10.1016/j.ipm.2019.02.017)|问答匹配、动态画像已有先例。切断当条消息的输入，历史问句只代理已表达需求，过去回复也可能是争论。|
|接收方与回复预测|[企业邮件的图与文本](https://staff.fnwi.uva.nl/m.derijke/content/publications/sigir2014-sp-email.pdf)、[邮件活动](https://aclanthology.org/N16-1171/)、[多人会话](https://aclanthology.org/D16-1231/)|不声称首创邮件接收者预测。目的变量为公开串中被直接回复的既往发件者，不是邮件投递地址、当前对话消歧或实际阅读。|
|共同曝光|[KuaiRec 数据说明](https://github.com/chongminggao/KuaiRec)、[同质与传染不可辨识](https://arxiv.org/abs/1004.4704)|用户对内容的交互矩阵本身不提供用户间首次回复。历史共同回复、同段引文提供行为证据，均不能识别阅读、被展示概率或因果效应。|

补充检索词包括 “email recipient prediction temporal content graph”, “common exposure same content social ties”, “dynamic text attributed graph benchmark”, “addressee response selection multi party”, “interest drift question routing”, “time stamped exposure user interactions dataset”。完整可复查范围以检索日志为准，网页定向核查只保存入选链接。上述先例足以否决把三种直觉或直接拼接特征称作原创。尚未在可核材料中确立与本次完整约束完全同构的单项研究，这也不能证明原创。若出现可靠增量仍需全文逐项复查。

## 数据适配

使用 [Ubuntu users](https://lists.ubuntu.com/archives/ubuntu-users/) 与 [Python list](https://mail.python.org/pipermail/python-list/) 中 2010 全年归档快照。两站有已发送正文、显式父消息编号与可追踪的历史引文。两站均属技术邮件社区，仅作机制开发筛查。先前 HN 文字快照欠缺逐次编辑历史，IRC 昵称指向不能直接绑定原消息。没有可联合还原首次关系和全部被动展示的曝光日志。仅申请解释观察到的行为代理。
