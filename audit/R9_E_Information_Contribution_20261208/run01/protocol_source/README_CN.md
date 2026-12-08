# R9-E CPU 信息贡献审计

## 状态
本地：已核验原 D2 套件14项清单、冻结 readout.py/diagnose.py/analyze.py；已从 e6efcf9 公开 joint.json 复算 A/B/D 聚合统计，并通过本地合成控制和完整统计测试。真实6份 logits、原 B/D 系数及逐查询文件仍在机房服务器，当前环境未读取，正式审计0/18。合成测试不作为真实预测结果。

## 运行（原服务器）
请先阅读 PROTOCOL_CN.md，核验本包 SHA256SUMS.txt。使用新的独立目录，不覆盖任何 R9-D2 文件。原服务器已有 run02 成功所用的 R6_INPUT_VIEW、R9 完成结果根、D1 只读 pandas 目录与清单；直接复用。以下路径由执行者从原归档定位，不得使用猜测或重建数据：

```bash
export R6_ROOT=/实际/R6_INPUT_VIEW
export R9_RESULTS=/实际/R9完成结果/results
export D2_ROOT=/实际/R9_D2/outputs/run02
export R9D1_DEPS=/实际/dependency_repair/run02/site
export R9D1_DEPS_MANIFEST=/实际/pandas_site_SHA256SUMS.txt
export R9E_OUT=/新的独立审计目录/outputs/run01
bash run_r9e_cpu.sh
```

D2_ROOT 必须具有 `gpu_release.json`、`extract/{Wikipedia,LastFM}/seed{0,1,2}`、`readout/{Wikipedia,LastFM}/seed{0,1,2}`、`readout/joint.json`。所有绑定由 e6efcf9 原 release/joint/receipt SHA-256 固定；不接受新 GPU 导出或重算的 logits。若公开汇总文件的服务器位置不同，可将原字节匹配文件映射到只读输入视图，禁止重写原归档。R6_ROOT 只需要两个数据集各自的事件归档和验证候选。不要挂载任何测试候选、原始排名、测试分数、模型权重。启动脚本逐文件挂载所需输入，不挂载整套训练目录，不请求 GPU。

完整运行需18次真实轻量 CPU 拟合，原 B/D 系数只重建评分验证，不重新优化。每个数据集一次历史特征复放；2 CPU、8GiB 内存、无网络、原镜像、原只读依赖，先合成自检。若有技术失败，保留原输出及退出状态，不改变协议自动重试。任务运行时间由实际日志决定，不在此预估。

## 输出
`$R9E_OUT/results/` 内：metrics.csv、contrasts.csv、decomposition.csv、audit_joint.json、environment.json、execution.json、6份逐seed回执。`private/` 下为仅服务器保留的逐查询指标与拟合系数；不发布。`$R9E_OUT/logs/` 内为执行日志；run_status.txt 为退出状态。所有负面结果均报告，保留 D2 原判定。请将聚合统计、冻结协议/源码、运行回执和已去敏日志同步到 GitHub 新的独立 audit 目录，并保存公开清单与源哈希。不能把整个输出目录上传。

## 本地复核
`python audit_info.py selftest` 和 `python test_info.py` 只用于合成测试，不需要真实数据；`python public_aggregate_audit.py` 复算公开均值/种子信息。正式运行必须走固定镜像脚本。`source/readout.py` 等文件与原 D2 相同；新统计为后验探索性对照，不属于独立确认。
