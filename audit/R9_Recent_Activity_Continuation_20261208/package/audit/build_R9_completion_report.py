import csv, json, sys
from pathlib import Path
root=Path(sys.argv[1]); pkg=root/'R9_Independent_Time_Diagnostic'; results=pkg/'results'
summary=json.loads((results/'summary.json').read_text(encoding='utf-8'))
execution=json.loads((results/'LastFM'/'execution.json').read_text(encoding='utf-8'))
input_audit=json.loads((results/'LastFM'/'input_audit.json').read_text(encoding='utf-8'))
context=json.loads((root/'R9_LastFM_execution_context.json').read_text(encoding='utf-8'))
rows=list(csv.DictReader((results/'contrasts.csv').open(encoding='utf-8-sig',newline='')))
core=[r for r in rows if r['core'].lower()=='true']
assert len(core)==24

def f(v): return f'{float(v):.6f}'
def b(v): return 'PASS' if str(v).lower()=='true' else 'FAIL'
lines=[
'# R9 CPU 诊断完成报告',
'',
'日期：2026-12-08（新加坡时间）。本报告记录原 R9 LastFM 补齐、24 项联合统计，以及条件性 R9-D 的技术准入结果。统计和分组只用于开发性诊断，不构成独立确认。',
'',
'## 原 R9 LastFM 执行',
'',
'- 输入事件 SHA-256：`'+input_audit['sha256']+'`。',
'- R6 验证候选 SHA-256：`'+input_audit['r6_validation_sha256']+'`。两份哈希均与协议冻结值一致；R6 切分为 `'+', '.join(map(str,input_audit['split_counts']))+'`。',
'- 原 R6 验证查询身份覆盖：`'+str(input_audit['r6_validation_query_count'])+'/'+str(input_audit['r6_validation_query_count'])+'`；R9 按固定规则使用 `'+str(input_audit['val_used'])+'` 条验证查询、每个种子 `'+str(input_audit['train_used'][0])+'` 条训练查询。',
'- 轻量模型拟合：`'+str(execution['fits'])+'/'+str(execution['fits'])+'` 收敛，墙钟 `'+f(execution['runtime_seconds'])+'` 秒；`gpu_used=false`、`test_scores_read=false`、`test_rows_processed=0`。没有重新训练 TGN。',
'- 执行环境：Python `'+context['python_version']+'`、NumPy `'+context['numpy']+'`、SciPy `'+context['scipy']+'`、pandas `'+context['pandas']+'`；CPU `'+context['cpu_name'].strip()+'`（'+str(context['logical_cpu_count'])+' logical processors）。',
'- 原机房 CentOS 7 只有 Python 3.7，且无法解析 PyPI/GitHub；因此只读复制了两份哈希匹配的冻结 LastFM NPZ 到本机隔离 Python 3.12.10 环境运行。R6 服务器原文件未改；实验源码、输入、参数和阈值未改。原始事件与候选不上传 GitHub。',
'',
'## 24 项联合统计',
'',
'联合 Holm 家族共 24 个核心端点：CT−C、CTS−CT、CAT−CA、CATS−CAT × 普通/累计最近负候选池 × Wikipedia、Reddit、LastFM。按原冻结判据，`'+str(summary['core_pass'])+'/24` 端点通过；全部 24 项和三种子方向、源簇与源簇×种子置信区间、p 值均见 `results/contrasts.csv`。正负面结果均保留。',
'',
'| 数据集 | 对比 | 候选池 | MRR 增益 | Seed 0 | Seed 1 | Seed 2 | 源簇 95% CI | 源簇×种子 95% CI | Holm p | 端点 |',
'|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|'
]
for r in core:
    lines.append('| '+r['dataset']+' | '+r['contrast']+' | '+r['pool']+' | '+f(r['mrr_gain'])+' | '+f(r['seed0'])+' | '+f(r['seed1'])+' | '+f(r['seed2'])+' | ['+f(r['source_ci_low'])+', '+f(r['source_ci_high'])+'] | ['+f(r['cross_ci_low'])+', '+f(r['cross_ci_high'])+'] | '+f(r['p_holm'])+' | '+b(r['endpoint_pass'])+' |')
lines += ['', '### 原 R9 CT-C 准入门槛', '', '| 数据集 | 普通池 CT−C 增益 | 最近池 CT−C 增益 | 两池核心判据 | CAT−CA 年龄敏感性方向 | diagnostic_pass |','|---|---:|---:|---|---|---|']
for ds in sorted({r['dataset'] for r in rows}):
    ordinary=next(r for r in rows if r['dataset']==ds and r['contrast']=='CT-C' and r['pool']=='ordinary')
    near=next(r for r in rows if r['dataset']==ds and r['contrast']=='CT-C' and r['pool']=='near')
    gate=next(g for g in summary['diagnostic_gates'] if g['dataset']==ds and g['contrast']=='CT-C')
    lines.append('| '+ds+' | '+f(ordinary['mrr_gain'])+' | '+f(near['mrr_gain'])+' | '+b(gate['both_pools_pass'])+' | '+b(gate['age_sensitivity_both_positive'])+' | '+b(gate['diagnostic_pass'])+' |')
lines += ['', 'Wikipedia 与 LastFM 均达到原 R9 的 CT-C 探索性准入门槛；Reddit 未达到，未以 Reddit 替代任何数据集。所有分组结果均为验证集开发性诊断，不能视为测试集结果或独立确认。', '', '## 条件性 R9-D：CPU 技术准入失败', '', '原 R9 双数据集门槛通过后，按新 R9-D 协议仅执行 Wikipedia seed 0 的原模型 CPU 重放与排名一致性核验。冻结锁、R6 源码、模型检查点、验证查询及验证排名均通过各自完整性核验；R9-D 使用了原始固定 `fixed_50pct` 检查点，未拟合旧 TGN。', '', '| 指标 | 普通池 | 困难池 | 冻结门槛 | 结果 |', '|---|---:|---:|---:|---|']
parity=next((p for p in (root/'R9D_results').rglob('cpu_parity.json')),None)
if parity:
    p=json.loads(parity.read_text(encoding='utf-8'))
    lines += [
      '| 精确排名一致率 | '+f(p['exact_rank_fraction'][0])+' | '+f(p['exact_rank_fraction'][1])+' | ≥ 0.999 | FAIL |',
      '| MRR 绝对差 | '+f(p['mrr_absolute_error'][0])+' | '+f(p['mrr_absolute_error'][1])+' | ≤ 0.000100 | PASS |',
      '',
      '普通/困难池排名一致率均低于 99.9%，触发协议规定的技术停止。MRR 差虽在阈值内，也不能替代排名一致率门槛。seed 0 重放用时 '+f(p['seconds'])+' 秒；B/D 读出没有开始拟合，未运行其他种子或 LastFM R9-D，没有开展八端点统计。没有调参或放宽阈值。',
    ]
else:
    lines += ['未产生 parity receipt；该状态应视为技术停止。']
lines += ['', 'GPU 隔离复核：Windows 上空字符串 `CUDA_VISIBLE_DEVICES` 未能隐藏设备，故在原 `readout.py` 执行前以 `CUDA_VISIBLE_DEVICES=-1` 初始化 PyTorch，复核可见 CUDA 设备数为 0。原脚本随后强制使用 CPU device。第一次未屏蔽设备的预检在任何模型推理前停止；后续 CPU 重放全程没有 GPU 设备可用。', '', '## 工件与边界', '', '- 完整逐种子/逐查询验证指标、拟合回执、冗余统计、联合统计、协议源码、运行日志及 SHA-256 清单一并归档。', '- R9-D 只上传 CPU parity 回执与技术停止审计；不上传检查点、R6 原始候选、测试排名或 R9D 输入副本。', '- 未读取测试排名、测试候选或测试分数；未启动 GPU；未更改 R6/R7/R8、原 R9 方案或任何冻结验收阈值。', '- R9-D 的正式结论是“技术准入失败、未产生增量读出结果”，不是支持或否定近期活动预测增益。', '' ]
(root/'R9_Completion_Report_CN.md').write_text('\n'.join(lines),encoding='utf-8')
print(f'Wrote {root / "R9_Completion_Report_CN.md"} with {len(core)} core rows and {summary["core_pass"]} passes')
