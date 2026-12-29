# P8 两个有向通信网络的来源与结构检查

2026-12-29 UTC。筛查仅限来源、公开事件、角色覆盖及历史使用记录。没有执行模型拟合、推理、排序或性能评估。所选对象为两个未在现有记录中发现参与方法选择的通信数据集。两者均从公开编号边表建立，现实关系、用户身份和消息内容不属于本研究。

## 来源、方向及引用

- **Facebook Wall** 使用 [Network Repository 页面](https://networkrepository.com/facebook-wosn-wall.php) 对应的[原始 ZIP](https://nrvis.com/download/data/misc/facebook-wosn-wall.zip)。首次访问出现 TLS 连接中断，再次正常访问下载成功，字节与 P6 留存的可得性备份相同。[KONECT 方向说明](https://konect.unamur.be/networks/facebook-wosn-wall/) 中的边从发言者指向墙面所有者。下载其 [TSV 存档](https://konect.unamur.be/files/download.tsv.facebook-wosn-wall.tar.bz2) 进行格式核对，去除百分号注释，统一逗号与空白分隔后，876993 行四个字段按原顺序逐一相等。见 `format_check8.json`。两个站点分发同一来源，不计作两个独立样本。引用 B. Viswanath、A. Mislove、M. Cha 与 K. P. Gummadi，*On the Evolution of User Interaction in Facebook*，WOSN 2009，及 R. A. Rossi 与 N. K. Ahmed，*The Network Data Repository with Interactive Graph Analytics and Visualization*，AAAI 2015。
- **希腊语维基百科用户讨论页** 使用 [KONECT Wikipedia talk (el)](https://konect.unamur.be/networks/wiki_talk_el/) 的 [TSV 存档](https://konect.unamur.be/files/download.tsv.wiki_talk_el.tar.bz2)。数据说明和存档 README 均明确发送者向接收者的用户讨论页留言。第四列为 Unix 秒。引用 KONECT，*Wikipedia talk (el) network dataset*，2018，J. Kunegis，*KONECT — The Koblenz Network Collection*，WWW Companion 2013，及 J. Sun、J. Kunegis 与 S. Staab，*Predicting User Roles in Social Networks Using Transfer Learning with Feature Transformation*，ICDM Workshop on Data Mining in Networks，2016。该有向用户通信网络与既往用户编辑条目任务的边语义不同，仍与早期 Wikipedia 数据同属 Wikimedia 生态。不能据此声称生态完全独立。

Facebook 数据库按 [Network Repository 的 CC BY-SA 政策](https://networkrepository.com/policy.php) 署名并以相同方式共享，页面未标明版本。希腊语网络的 [Zenodo 原始来源](https://zenodo.org/records/49561) 的[元数据](https://zenodo.org/api/records/49561) 标注 [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)。各来源的数据库衍生内容沿用相应署名及相同方式共享条件。本研究进行了解析、去除自环和非正时刻、排序、观测窗口限制、结构计数及汇总。未发布原始边、用户标识或个人级输出。来源方未为本研究背书。

## 筛查边界与处理

历史检索覆盖既有项目及相关实验目录 16 个根目录、1695 个脚本或文档，读取错误为零。关键词及排除项见 `history_screen8.json`。Facebook 和 WOSN 仅命中 P6 结构备选、下载及筛查脚本、备份文件名。Greek 唯一命中为第三方库字符编码常量。检索不涵盖未归档实验、服务器上未同步的资料、完整压缩包内部、私有原始数据与性能结果，不能断言从未使用过。

两个样本统一取正时间、非自环事件稳定按时间排序后的前 100000 条，并纳入第 100000 条所在秒全部保留事件。两站恰好各 100000 条。窗口截断只为限制计算开销，末段代表早期观察窗内的后段，不能外推到后续年份。按零起序号 floor(0.70n)、floor(0.85n) 所在整秒结束切分。每个不同有向源、目标与秒仅计一次。源此前须发送过，目标此前须接收过，该方向此前未出现。名单为历史接收者去掉自身及旧出邻居，整秒处理结束才更新历史。U 为此前无反向记录，V 为此前有反向记录。U 不能证明二人在现实中互不认识。

| 所选通信层 | 中段查询 | 中段 U / V | 末段查询 | 末段 U / V | 末段 U 源 / V 源 | 末段总候选数 |
|---|---:|---:|---:|---:|---:|---:|
| Facebook Wall | 3462 | 2386 / 1076 | 3248 | 2255 / 993 | 1471 / 778 | 26342984 |
| 希腊语用户讨论页 | 2094 | 1620 / 474 | 2104 | 1696 / 408 | 130 / 117 | 38452365 |

## 预登记前备选与排除记录

未纳入已用的 Digg、Slashdot、Higgs、Stack Exchange、CollegeMsg 或私人泄露邮件。KONECT 的 [SAP 论坛](https://konect.unamur.be/networks/sap/) 未开放下载。[Chess](https://konect.unamur.be/networks/chess/) 只保留近似月份且方向取决于棋色。均未作为本轮通信样本。

早期结构筛查也检查了几种用户讨论页记录。加利西亚语和世界语全档中段、末段 U 源分别为 52 / 45 和 114 / 55。斯洛伐克语全档及十万窗口分别为 80 / 74 和 144 / 26。均有阶段低于 100 源。希腊语、加泰罗尼亚语全档分别有 4875 和 19771 条末段查询。统一十万窗口后两者都达标，选择希腊语的理由是末段候选槽 38452365 个，低于加泰罗尼亚语的 66836460 个。全部筛查见 `additional_screen8.json`。同一生态的其他语种没有另计为独立验证。

对两份原档在独立工作目录执行 `python structure8.py` 可复算 `structure8.json`。使用 `--all` 并提供备选语言的归档后可另复现 `additional_screen8.json`。下载链接、原始存档和边表成员哈希均保存在相应 JSON 中。格式复核与历史关键词核查是独立记录，不参与评分。
