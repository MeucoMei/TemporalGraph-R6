# TemporalGraph R6 交接包（输入齐备，正式实验未执行）

将整个压缩包解压到独立目录（例如 D:\TemporalGraph_Research）。在 Codex 本地模式中打开解压后的 TemporalGraph_R6_Input 文件夹。将 CODEX_TASK_CN.md 的全部内容发给 Codex。

本包包含两个原始实验包和四个数据集的现有原始输入（GoogleLocal 附官方测试负候选）。并不包含四个完整的上游仓库、未下载的原始特征或 CUDA 运行环境；正式复现仍需联网和兼容的 GPU 软件环境。Reddit 已在 R5 小规模验证中使用，不是新的盲测集。不要把 R5 短训结果当作官方复现。

先执行 GPU 检查，解压两个 R5 内层 ZIP 到独立工作目录并阅读其 README。保留原始文件。SHA256.json 记录内层 ZIP 和原始输入的 SHA-256，可用于交接校验。
