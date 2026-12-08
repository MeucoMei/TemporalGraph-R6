# R9 CPU 诊断执行说明

本包包含已经完成的 Wikipedia 与 Reddit 实际训练—验证诊断、代码、固定协议、逐查询指标和复核记录。没有训练任何神经网络，没有读取测试排名。LastFM 的 R6 冻结原始事件与验证候选仅在机房，当前未执行；不要将 Reddit 替代 LastFM 的结果宣称为 R6 双数据集确认。

## 本地已完成

- `PROTOCOL_CN.md`：运行前固定方案；`preregistration.sha256`：运行前协议和诊断程序哈希。统计代码实现与复核脚本另有最终清单；这不是外部预注册。
- `results/Wikipedia`、`results/Reddit`：输入审计、42行逐种子指标、21份轻量模型收敛记录、逐查询指标 NPZ、冗余检查、运行回执。
- `results/model_summary.csv`、`results/contrasts.csv`、`results/redundancy_summary.csv`、`results/summary.json`：完整联合分析。`results/independent_check.json`：每数据集100条随机历史与候选独立暴力复算，42行聚合指标复算及精确同次数基线平局核验。
- `REPORT_CN.md`：研究结果、正负面结论及边界。

## 机房只需补 LastFM，CPU-only

使用独立目录和独立 Python 3.11+ 环境，NumPy、SciPy、pandas 可参考 requirements.txt；不更改原冻结环境、不占用GPU。不读取测试候选、模型或排名。`R6_ROOT` 指包含 `protocol/r6_candidates/LastFM/all_positive_events.npz` 及 `validation_candidates.npz` 的原始根目录。

```bash
sha256sum -c preregistration.sha256
python selftest.py
export CUDA_VISIBLE_DEVICES=''
python -u diagnose.py --dataset LastFM --r6-root "$R6_ROOT" --out results/LastFM | tee LastFM.log
python analyze.py --root results
```

原始 LastFM 事件归档和 R6 验证候选 SHA-256 必须匹配；不符合则停止。该入口读取验证候选的查询索引以核验覆盖情况；R9 自身生成共同诊断候选，不使用 R6 的负候选集合。验证集超过8000条按固定规则抽取8000，记录覆盖数。只补该数据集，不重新运行旧神经网络；不改变特征或准入阈值。联合 Holm 家族从当前16扩为24个端点，原本地的逐查询指标保持不变。完整保留所有结果，不能因结果不理想继续调整。

如果发现轻量模型未收敛或哈希不符，记录原因、停止正式判定，不修改方案或自选其他特征。完成后提交独立 R9 结果与审计；不直接启动新 GPU 训练。
