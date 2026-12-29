# P7 公开数据来源与预登记前结构筛查

截至 2026-12-29 UTC，本次筛查仅下载和校核公开数据、历史使用记录与事件结构。未拟合、未生成指标、未执行预测评分。两站候选均按历史证据和结构门槛推荐。冻结对象以正式协议为准。

## 来源与适用范围

- [SNAP MathOverflow A2Q](https://snap.stanford.edu/data/sx-mathoverflow.html) 仅用 [回答事件层](https://snap.stanford.edu/data/sx-mathoverflow-a2q.txt.gz)。空白分隔的三列为回答者、提问者、Unix 秒。不并入评论。原始标识来自 Stack Exchange 数据转储，和 Ask Ubuntu、Super User 同属该生态，不能主张生态完全独立或排除跨站用户重叠。引用 Paranjape、Benson 和 Leskovec，*Motifs in Temporal Networks*，WSDM 2017。
- [SNAP Higgs Twitter](https://snap.stanford.edu/data/higgs-twitter.html) 使用 [时间活动文件](https://snap.stanford.edu/data/higgs-activity_time.txt.gz) 中全部 RE 回复，空白分隔的四列为动作方、接收者、Unix 秒和活动类型。RT 转发、MT 提及及其他网络不进历史。匿名标识仅在站内使用。选择 RE 是为了保留直接人际回复的动作含义，避免把转发及其中嵌入的提及当成独立回复。事件集中在 2012 年 7 月 1–7 日的一次科学新闻传播中，样本稀疏，不能代表日常全平台行为。引用 De Domenico、Lima、Mougel 和 Musolesi，*The Anatomy of a Scientific Rumor*，Scientific Reports 2013。
- [SNAP Bitcoin OTC](https://snap.stanford.edu/data/soc-sign-bitcoinotc.html) 及其 [评分文件](https://snap.stanford.edu/data/soc-sign-bitcoinotc.csv.gz) 已核对来源和哈希。P3 登记原文第 8 行明确记载 OTC 曾使用，故在结构分析前排除。P3 自身使用过的 Bitcoin Alpha 是另一平台，同样排除。未把有潜在重叠的 UCI 私信与 CollegeMsg 当成两个独立站点，未纳入邮件、原 R6–R10 或 P3–P6 已用数据。

## 历史核查边界

本地项目和历史研究目录共 15 个根目录、1,566 份筛选后的源码和文档，读取错误为 0。精确检索式、扩展名、排除项和局部文件哈希见 `screening.json`。未命中 MathOverflow 或 Higgs。唯一的 twitter 命中是上游 DyGLib 的 README 链接到 TGN 的代码仓库 twitter-research/tgn。OTC 的 12 项命中包括 P3 预登记及后续相关说明。搜索未覆盖远端私有服务器、未归档研究、压缩包内部、旧模型、原始资料、私有排名及性能文件。结论限于所查记录中没有发现新两站参与选型，不能证明从未使用过。原数据、逐文件搜索记录和标识符不予发布。

## 结构和时间边界

两站各自在所选层内剔除非正时间和自环，稳定按秒排序。以零起序号 floor(0.70n) 和 floor(0.85n) 所在秒的结束为界。源曾发、目标曾收、该方向此前未出现才计为查询，按有向源目标秒去重，整秒后再更新历史。候选量仅由此前收件人扣除源自身和既往出邻居计算。无反向表示此前也没有目标到源的边，该计数仅作结构描述。

| 所选层 | 清洗后事件 | 中段查询 / 源 | 末段查询 / 源 | 末段无反向查询 / 源 | 末段最小候选数 |
|---|---:|---:|---:|---:|---:|
| MathOverflow A2Q | 104138 | 9026 / 1459 | 8923 / 1576 | 8760 / 1572 | 12170 |
| Higgs RE | 36395 | 401 / 341 | 473 / 402 | 432 / 374 | 15787 |

各站均达到 300 查询和 100 源的结构门槛。完整记录、原始下载链接及压缩和解压字节 SHA-256 见 `structure.json`。在单独目录中放入三个原始 gzip 文件，运行 `python structure.py` 可复算结构。公开来源不自动授予再分发权，研究复现宜链接原站并按其要求引用。
