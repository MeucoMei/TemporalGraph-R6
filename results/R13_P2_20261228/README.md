# R13-P2 · CPU 事后共同特征分析

2026-12-28。使用 R10 run05 封存的样本、候选与图评分和 R13 已锁定的基线结果。已知早期测试汇总后内部登记，[原协议](analysis/protocol.md)及[登记时刻](analysis/registration)先于这批新拟合。此次公开发生在计算完成之后。该结果不构成新测试集独立确认。

| 站点 | 测试查询 | 困难池 DR − H_DR | 95% 发送者与种子交叉区间 | 困难池 DR − BR | 后段拟合 DR − BR |
|---|---:|---:|---:|---:|---:|
| Ask Ubuntu | 45,284 | +0.021860 | [0.019954, 0.023902] | +0.003478 | +0.002238 |
| Super User | 77,512 | +0.025544 | [0.022893, 0.028258] | +0.005069 | +0.004947 |

R 是距上一次严格过去接收时间的负对数变换，BR 和 DR 分别在原 B、D 上加入 R。D 比 B 多一天接收率。H_DR 从 DR 去除冻结图评分，保留相同的接收历史。原系数保留，新增拟合使用原拟合合同。两个池共享查询，种子为 0、1、2。主分析用早段拟合，后段只检查敏感性。未新增神经网络推理或训练。

**23/24 项达标。** Ask Ubuntu 困难池 DR − BR 未达到冻结的 0.005 点门槛。Super User 对应交叉区间 [0.004241, 0.005981] 横跨门槛。两站后段点估计均低于 0.005。普通池使用 X − 0.98Y，原始差与判定效应分别列出。两站困难池双向未见子群的 DR − H_DR 分别为 +0.012546、+0.011784。反向已有联系子群则为 +0.105813、+0.154395。子群和敏感性结果只作描述。

### 数据表

- [24 项全量结果](results/screen.csv) · [JSON](results/screen.json) · [各模型均值和种子离散度](results/means.csv) · [Ask Ubuntu 各次评分](results/sx-askubuntu-metrics.csv) · [Super User 各次评分](results/sx-superuser-metrics.csv)
- [原两族复算](results/legacy.csv) · [全部 56 项重抽样尾部计数](results/tails.csv) · [132 行敏感性](results/sensitivity.csv) · [244 行分层](results/strata.csv) · [144 行时间块剔除](results/leave_block.csv)
- [Ask Ubuntu 批次](results/sx-askubuntu-batch.csv)和[匹配](results/sx-askubuntu-match.csv) · [Super User 批次](results/sx-superuser-batch.csv)和[匹配](results/sx-superuser-match.csv)

R10 的 20 项和 R13-C 的 12 项与既有数值一致。三个统计族分别执行 Holm，原 R13 六份排名登记入口仍为 BLOCKED，R9-D2 仍为 NOT_SUPPORTED。每项均有 2,000 次发送者重抽样，高于零 2,000 次。相同尾值来自模拟精度，不能保证精确的零假设校准。逐个接收人、时间块检查和差中之差均不另设验收线。

### 审计与离线核验

[预检](audit/preflight.json) → [两个数据集、48 次轻量拟合的共同锁](audit/readout_lock.json) → [完成回执](audit/completion.json) → [独立复核](audit/checks.txt)。开发至复核共 505 秒，含阶段间隔和修复。阳性、阴性、空组、原故障日志和技术修复均保留。[启动校验](audit/fail/prelaunch.log)涉及清单换行符。[统计异常](audit/fail/stats1/summary.log)发生在载入函数时，[修正](audit/fail/stats1/repair.diff)仅涉及路径和返回类型。未重复拟合或评分。

在本目录运行以下只读检查。使用 Python 3.11 或 3.12 标准库，保留断言，不需要模型、网络或 GPU。

```text
python -B verify.py
python -B audit_check.py
```

Linux 可另运行 `sha256sum -c SHA256SUMS.txt`。请保留原文件字节和换行符。[服务器移交清单](audit/shareable.sha256)的 src 对应 analysis，public 对应 results 中的统计表或 audit 中的回执，log 和 fail 对应 audit 下的同名目录。两个公开检查程序仅核对摘要、统计和算术，移除了对未分发文件副本的比较和写回均值功能。analysis 中的原始运行入口依赖受控输入及容器，原环境的 src/source 指向 ref。重算区间需要原顺序的发送者簇统计量。逐查询数据、候选、评分、排名、权重、系数及簇级明细不在发布范围内。
