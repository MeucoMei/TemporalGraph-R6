# R9 补齐与近期活动读出：CPU 执行包

## 当前状态
本轮核查原R9完整包 SHA-256 `6fa87b16a0d1dbbff54e16d2476b9cae11f2f99e66c0b330938f88b60d898ae0`，其原完整文件清单、冻结协议和程序校验、自检通过。原始R9 ZIP在本包内逐字节保留。检索本地现有文件、用户文件搜索及GitHub a04a1a934f2e907c0d3158b37efecdc29ee6fe06树，均未取得LastFM两份原始冻结NPZ；当前环境无法访问机房服务器。**LastFM未执行，没有新的正式LastFM结果。** 不用公开异版数据替代、不重新生成冻结候选。新readout仅通过合成测试、语法检查和不完整R9拒绝测试，未运行真实TGN。新增描述性复算基于原R9真实逐查询指标，不拟合模型，不改变原统计判据。

## 1. 唯一优先执行任务：补齐原R9 LastFM

在机房使用独立目录/CPU环境，先 `sha256sum -c SHA256SUMS.txt`；`R6_ROOT` 必须定位原R6数据根（可从R7/R8原服务器日志恢复），不是本执行包目录。设新工作目录为 `R9_COMPLETE_WORK`，必须不存在。原始R9所需Python 3.11+、NumPy、SciPy、pandas，使用原包requirements.txt；不改变原服务器冻结环境。不要申请GPU。

```bash
bash run_lastfm.sh "$R6_ROOT" "$R9_COMPLETE_WORK"
```

此脚本在新目录解压原R9包，复核清单并自检，唯一新增拟合为LastFM 21次轻量条件Logit（7种模型×3种子）。随后按原analyze.py重算三数据集联合Holm 24项端点，保留Wikipedia/Reddit原逐查询指标。输入必须满足原R9的LastFM事件hash `ae7ed620795d178941a0dba8e638ce77b132551ddeed0aaca8e5255b39f48318` 及验证候选hash `196a0076709289cacd2238109d4348463b61ac64aa319d126daca916bd16cf96`。缺失、哈希不符、非收敛均停止，不更换方案。

完成后优先提交 `results/LastFM/`、三数据集 `summary.json`、`contrasts.csv`、`model_summary.csv`、`redundancy_summary.csv`、完整日志及 `COMPLETION_SHA256SUMS.txt` 到原GitHub的独立R9路径；原始事件和候选留服务器，勿公开原始数据或覆盖R6/R7/R8。先报告R9结果。不要因为未通过而自行改变窗口或统计阈值。

## 2. 仅在R9完成并支持双R6数据集门槛后考虑R9-D

`PROTOCOL_READOUT_CN.md` 为本轮提出的新诊断方案（不是已经取得的结论），不属于原R9的冻结协议。目标：检验1天活动信息是否在冻结原TAM TGN的logit和累计次数/目标年龄之外，仍有独立的预测收益。只有原R9最终24项联合统计中Wikipedia、LastFM的CT-C `diagnostic_pass` 都为真，才允许后续CPU读出阶段；否则停止、保留结果。本包不会自动进入R9-D。

```bash
python readout.py selftest
# R9-D: separate output directory; use verified original frozen engine/weights/locks.
# Only after reviewing the R9 final joint gate.
# For D=Wikipedia and LastFM, set OLD_RUNS and OLD_LOCK for that dataset.
for S in 0 1 2; do
  python -u readout.py extract --dataset "$D" --seed "$S" \
    --r9-results "$R9_COMPLETE_WORK/R9_Independent_Time_Diagnostic/results" \
    --root "$R6_ROOT" --r6-scripts "$R6_SCRIPTS" --backbone "$TGN" \
    --old-runs "$OLD_RUNS" --old-lock "$OLD_LOCK" \
    --out "$R9D_OUT" --threads 2
done
# after both datasets finish, no new model fitting
python readout.py analyze \
  --r9-results "$R9_COMPLETE_WORK/R9_Independent_Time_Diagnostic/results" \
  --out "$R9D_OUT"
```

需要CPU PyTorch（兼容原冻结checkpoint）与原R6脚本和骨干；建议先运行Wikipedia seed0，确认CPU重放原验证排名符合冻结parity阈值再执行其余；不申请GPU、不调用R6的test scorer。脚本保留读出拟合系数和后半段逐查询指标，但不复制原模型权重或原始候选。CPU/GPU舍入差异可能触发技术停止；禁止放宽阈值。真实TGN路径、检查点加载、完整CPU重放仍需服务器验证。所有已有数据和模型都曾用于研究，任何正面结果仅为开发性证据。

## 3. 本地新增描述性复核
`R9_existing_results_descriptive_reanalysis.csv` 从原R9 `query_metrics.npz` 直接复算C1-C、CT-C1、CAT-CA的总体、按查询顺序前后半段MRR差值、AUC和NLL差。前后半段只是描述性敏感性（没有新增拟合、没有新显著性检验、查询中间可能同刻，不能称独立验证）。Wikipedia 1日活动相对累计基线在两个半段均为正；Reddit普通候选结果接近零，累计最近池前后半段均为正。无LastFM数据，不能推广到LastFM或TGN。

## 4. 学术定位
近期活动/流行度用于直接预测已有文献先例，如 Cornell等2025《On the Power of Heuristics in Temporal Graphs》(https://arxiv.org/abs/2502.04910)，流行度时间衰减研究（见 https://pmc.ncbi.nlm.nih.gov/articles/PMC4373959/）。因此D不是已确认的原创方法；如果简单读出有效，仍需与直接活动先验/传统流行度基线比较，辨别在首次关系条件下的独立科学增量。R9-D现阶段不启动任何正式新训练，不修改V4.2。
