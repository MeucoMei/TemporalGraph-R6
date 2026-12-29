# P7 执行与复现记录

## 时间线和数据隔离

时间为 2026-12-29 UTC。时间字段来自 Git 提交、脚本时钟与 JSON 回执，脚本时钟和 GitHub 时钟并非外部时间戳服务。

1. [初步筛选](sources/selection.md)、[检索范围](sources/screening.json)和[多层历史预检](sources/multilayer.md)。初筛按单层查看可行性，正式登记前改为三层，最终依据为[多层绑定](sources/multilayer.json)。早期结构表不能当正式实验分母。检查 15 个本地目录下的 1,566 个可读文件，未发现这两条流曾用于项目选型。Twitter 字样见上游说明。登记前对仓库的 higgs、mathoverflow 和 sx-mathoverflow 检索亦无对应命中。P3 已记录 Bitcoin OTC 使用史，故剔除。未把历史检索当作未使用的绝对证明。检索原清单和含本地路径的扫描入口未公开。
2. 00:48:44 [单独登记](https://github.com/MeucoMei/TemporalGraph-R6/commit/b43e6c334cec5a037db8bd438b65ba9d890264ee)。原文件 SHA-256 为 c7aafbfc435c68d78bb29475950b0211e9e59c9d52762295711eb11feafb75f9。登记时已知样本资格分布，尚无新站拟合及性能。
3. 00:49:55 [合成自检](check_bidir.json)及另行完成的[小规模全排列验证](lp/enumerate.json)。前者 264 次指派与分解，144 次优化值对照。后者 1,948 个配对案例，含重复计数共 843,168 个排列列。验证使用相同求解库，不构成跨数值后端复现。
4. 00:50:25 起拟合 [Higgs](higgs_reply_fit.json)、[MathOverflow](mathoverflow_fit.json)，两站均完成。00:52:26 [验证锁](lock.json)绑定登记、生产源码、自检、两站开发回执和六个模型。锁 SHA-256 为 0d105c2be342ab8d8b48bc106b4561278bfda0f7b32e304732614a6dae4be046。两个测试记录均在 00:52:31 开始。无超参数搜索、无重复正式测试。
5. [MathOverflow 测试](mathoverflow_test.json)与[Higgs 测试](higgs_reply_test.json)在 CPU 并行。两站测试各用 358.014 与 29.396 秒墙钟，681.938 与 52.016 秒进程 CPU，重叠时间不能相加为墙钟。建样和拟合共 22.314 与 3.692 秒。首站拟合开始至最后一站测试结束跨度约 8 分 04 秒，含校验与派发空档。每名单四个优化问题，共 30,104 次，四种指派的约束残差小于 3.4e−13，绝对对偶差小于 9.8e−15。BPRR 单独的约束残差小于 2.3e−13，绝对对偶差小于 7.6e−15，最大逐人期望损失约 0.100000000000002。1,553 与 78 张名单出现 U 获益和 V 受损同时存在，指候选层面。未据此声称谁是实际接收者。逐项检查见两个测试回执 audit 字段。active 是活动候选数量。日志见 [MO 开发](mathoverflow_fit.log)、[Higgs 开发](higgs_reply_fit.log)、[MO 测试](mathoverflow_test.log)、[Higgs 测试](higgs_reply_test.log)。
6. [独立历史重建](gate7.py)复核查询顺序、三层组别、全部候选名单、私有结果摘要及数值约束。00:58:47 [门禁通过](gate7.json)才汇总[正式统计](stats.json)。[另一实现](recheck7.py)直接由封存的逐查询指标复算，核对 804 项数值，1e−12 容差内没有差异超限。两者不等于从原始输入独立重训两套模型。参见[复算审计](recheck7.json)、[门禁日志](gate.log)、[复算日志](recheck.log)。
7. 以下均为事后分析。先对原查询指标做[分组会计分解](diagnosis.json)，再从同一锁的模型回放基准与树分数验证[总量障碍](barrier2.json)和[精确可达性](reach.json)。未重训、替换原指标或新设显著性检验。第一版事后筛查把 U/V 顺序分离与原前十无 V 混作一个条件。旧脚本与输出另存，见[原始筛查](posthoc_v1/barrier.json)。第二版显式加上原前十无 V 再计数，MathOverflow 17 改为 15，Higgs 108 改为 106。树命中而基准漏掉的 V 中，强制排除计数始终为 1、30。[精确公式](reach.py)按所有保护前缀独立核实可行性，分开统计约束阻断与其余未选中。详见[日志一](barrier2.log)、[日志二](reach.log)、[专门证明](lp/reach_proof.md)与[合成回执](lp/reach_check.json)。对实际名单只需两种排序，不再次运行 BPRR 求解器。观察目标仅用于归类及核验。
8. 公开目录保存匿名化的聚合结果、实现、检查器、查新题录、来源说明及回执。SHA-256 按字节绑定，清单不含自身。原始事件、具体候选、账号、逐查询指标、模型、手稿、投稿材料及凭据均不在发布范围。

## 复现

仅核查公开记录，在完整下载的本目录运行 Python 3.12 的 python -B verify7.py，无第三方包。它核对公开字节、锁、回执链、统计口径、表间分母和判据，无法仅靠聚合文件独立重抽样。

若从头复现实验，请另建全新工作区，勿在原档案上直接运行。创建同级 rel、private、sources 三个目录。将本目录顶层 .py 文件及 protocol.md、check_bidir.json 放入 rel，保留 rel/sources/multilayer.json。不要复制其他回执到新输出，private 初始为空。根据[预登记](protocol.md)和[三层数据说明](sources/multilayer.md)从公开源获得四个压缩文件，按原文件名放在同级 sources。先核对压缩及解压哈希。自检可在单独副本运行 check_bidir.py。正式复现保留历史自检记录供锁绑定。使用 Python 3.12.10、NumPy 2.5.3、SciPy 1.18.1、LightGBM 4.6.0。OPENBLAS_NUM_THREADS 与 OMP_NUM_THREADS 设为 1，树使用两线程。勿关闭 Python 断言。

~~~text
python -B rel/fit.py higgs_reply
python -B rel/fit.py mathoverflow
python -B rel/lock7.py
python -B rel/test7.py mathoverflow
python -B rel/test7.py higgs_reply
python -B rel/gate7.py
python -B rel/recheck7.py
python -B rel/diagnosis.py
python -B rel/barrier2.py
python -B rel/reach.py
~~~

两条 test7 命令可以并行，结束后再执行 gate7，它自动调用 stat7。时间及耗时不同，故新锁和含时间的回执哈希将不同。核验输入与源码、名单及查询身份，再按浮点容差比较数值。稳定破同分键约束评分排序和前缀，不能保证不同求解后端选择同一最优面上的同一点。个体风险按每个候选相对同一基准的期望倒数排名计算。此处的倒数折扣是离线评测定义，未测量用户注意力。
