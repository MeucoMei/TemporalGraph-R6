# P6 回复网络来源与结构预检

2026-12-29 UTC。此记录仅涉及来源、输入结构和旧使用情况。正式候选覆盖与统计判定以主执行回执为准。预检未生成候选、未读取测试排名或性能输出、未打分。

## 数据出处与署名

- [Digg 回复网络入口](https://networkrepository.com/ia-digg-reply.php)，[备用元数据页面](https://mail.networkrepository.com/ia_digg_reply.php)，[本轮使用的原始 ZIP](https://nrvis.com/download/data/dynamic/ia-digg-reply.zip)。[Netzschleuder 的方向和覆盖说明](https://networks.skewed.de/net/digg_reply)及 [KONECT](https://www.konect.cc/networks/munmun_digg_reply/) 给出的有向回复定义、30,398 个账户及 87,627 条记录与编号边表一致。仅含可观测评论回复，原始时区文档不完备。
- [Slashdot 回复网络入口](https://networkrepository.com/ia-slashdot-reply-dir.php)，[本轮使用的原始 ZIP](https://nrvis.com/download/data/dynamic/ia-slashdot-reply-dir.zip)。[Netzschleuder 说明](https://networks.skewed.de/net/slashdot_threads)中的 51,083 个账户、140,778 条回复与 989 条自环均与编号边表一致。关联研究为 [Gómez、Kaltenbrunner 与 López，WWW 2008](https://doi.org/10.1145/1367497.1367585)。目录年份与原秒值范围存在差别，时间分析使用原边表记录的相对先后，不能据目录标题将其称作 2007 年的完整交互。
- 数据库署名为 Ryan A. Rossi 与 Nesreen K. Ahmed，*The Network Data Repository with Interactive Graph Analytics and Visualization*，AAAI 2015，[Network Repository](https://networkrepository.com/)。[原库政策](https://networkrepository.com/policy.php)标注数据库采用 Creative Commons Attribution-ShareAlike（CC BY-SA，页面未指明版本）。经转换的数据库材料沿用原库署名和相同方式共享条款。此说明记录解析、去自环、日期核验、排序和聚合变更，不代表原库背书。原档及其声明在受控目录保留。公开文件不含用户标识、边表或单条查询输出，不从二手目录下载含账户名的扩充版本。

## 结构与时间

两个 ZIP 中均仅读取同名 .edges，跳过 % 注释。按空白切分的四列依次为回复者编号、被回复者编号、固定权重 1、Unix 秒。两站原始行序均非时间单调。下表为先排除非正时间、再去自环、保留重复、稳定排序的结构预检。输入哈希、成员哈希与时间端点见 [positive_time.json](positive_time.json)，独立核查程序见 [positive_time.py](positive_time.py)。原始 ZIP 不变。

|网络|原始记录|非正时间|自环|有效记录|有效节点|不同时刻|训练、验证、测试记录|
|---|---:|---:|---:|---:|---:|---:|---|
|Digg|87,627|0|1,424|86,203|30,360|82,641|60,343 / 12,930 / 12,930|
|Slashdot|140,778|1|989|139,788|51,083|89,861|97,852 / 20,969 / 20,967|

唯一零秒记录来自 Slashdot，解析为 1970 年元旦，其余时间均不早于 2004 年。此异常在评分前发现。Digg 时间跨度约 15 天。按零基下标 floor(n×0.70)、floor(n×0.85) 所在同秒组的右边界划分。同秒内不使用同伴事件。同一有向对同秒最多计一次，筛查此前双方已各自担任相应角色且有向对未出现过的事件。由此得到 Digg 验证/测试 8,938/9,005 条，来源账户 4,290/4,360 个，Slashdot 验证/测试 11,179/11,397 条，来源账户 4,316/4,525 个。该统计不要求最终候选池中的真实接收者一定可召回，不能报告为端到端覆盖率。两个站点的基本行为均为讨论回复，跨平台不等于跨领域。

## 可见旧史

筛查本地工作区及 R6、R9、R10、TemporalGraph 定稿、P3、P4 和 P5 等共 14 个旧目录根，涵盖不超过 2 MiB 的 1,463 份脚本、文献条目、协议、配置和文档。检索 Digg、digg-reply、Slashdot、facebook-wosn、wosn-wall 和 Facebook wall 等变体。排除运行环境、原数据、机密文件、传输目录、测试排名和性能产物，筛查范围内读取错误 0。另于登记准备阶段在本项目 GitHub 默认分支分别检索 digg、slashdot、facebook-wosn-wall。两次筛查均未发现既有方法选择用途。Facebook Wall 只曾作为结构可得性备选核查，不属于正式验证样本。网络库部分网页首次直接访问返回 406，改用可读的索引和聚合目录交叉核对，数据仍来自原库 ZIP。没有通过平台性能或之前的排名选择这两个样本。

未归档记录、未检索分支、内容在压缩包或二进制中的记录和超出筛查范围的历史无法排除。若出现方法选择证据，应撤回相应独立性主张并保留记录。
