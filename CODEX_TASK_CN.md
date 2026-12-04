# Codex 执行任务：TemporalGraph R6

当前目录包含两份 R5 压缩包、Wikipedia、Reddit、GoogleLocal 和 MovieLens 100K 的原始数据输入。请先按 SHA256.json 验证输入，解压内层 ZIP，阅读各自 README_CN.md、R4_frozen_plan.md、plan.md 和相关源码。创建独立 R6 工作目录，不覆盖原实验。

1. 检查 nvidia-smi、Python、CUDA 版 PyTorch、torch.cuda.is_available()、显存、磁盘与 GitHub 连通性。优先 Linux/WSL2。为四个官方仓库建立兼容的独立环境。缺少 GPU、权限、数据或依赖时记录 BLOCKED，不以缩小 CPU 实验代替正式复现。
2. 使用 TemporalGraph_R5/fetch_official.py 获取冻结的四个上游仓库版本；核对官方 README、训练参数、数据格式和评价协议。使用 prepare_craft_wiki.py 和 run_official_craft.sh 作为 Wikipedia 官方 CRAFT 复现入口，先审查脚本与实际官方配置是否一致。完整训练数据、官方配置、至少三个独立种子，验证集选模型。保存日志和检查点。完成 Wikipedia 后扩展 Reddit 和 GoogleLocal；缺少官方要求的特征或数据时记录并取得正确文件，不伪造特征或声称完成原始复现。
3. 分别完整复现 ENS、CurNM、ATNSF；优先在共同支持的 TGN 骨干上做统一对照。不要以简化版历史采样替代官方方法。原方法保留专有损失与机制的轨道和同骨干、同损失、同负样本预算的受控轨道分别报告；无法公平适配的机制明确标注。
4. 比较随机、静态度匹配、ENS、CurNM、ATNSF、固定50%动态活跃度匹配、活动偏差+模型能力准入、活动偏差+历史收益准入。相同时间边界、训练正例和固定测试候选；未见关系为两端已出现且此前没有直接边，严格隔离同时间戳和未来历史。普通候选和活动匹配困难候选分别评价。所有采样阈值冻结：D>=0.05，M>=0.005，诊断困难MRR增量>=0.005，诊断普通MRR相对损失<=2%，动态匹配50%。按 R4 原定义计算 D、M，不根据测试结果改变。Reddit 已在 R5 使用过，不能称为盲测；另选未使用数据集并事先冻结协议作为外部确认，若无法取得数据则标注未完成。
5. 输出各方法各种子的 MRR/Hits@K、训练成本、显存、采样成本、逐查询排名、配对源节点簇 Bootstrap 95% CI、多重比较校正、准入准确率/精确率/召回率/覆盖率。保存实际配置、源码改动、数据及模型哈希。记录所有失败和负面结果。
6. 交付 R6_Final_Report.md、all_results.csv、paired_statistics.csv、gate_metrics.csv、audit.json、环境记录、训练日志、检查点、运行脚本及完整性清单。分阶段完成，使用检查点恢复；每项标记 PASS/FAIL/INCONCLUSIVE/BLOCKED。只有实际完成并核验的实验才允许报数。先执行环境检查和 Wikipedia 官方 CRAFT 复现，不继续设计新算法。
