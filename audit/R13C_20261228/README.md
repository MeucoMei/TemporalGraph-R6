# R13-C 复核与运行记录

[主报告](../../reports/R13C_Paired_20261228_CN.md) · [公平性与风险](../../reports/R13C_Fairness_20261228_CN.md) · [登记协议](../../protocol/R13C_20261228_CN.md) · [完整端点](../../results/R13C_20261228/paired.json) · [SHA-256 清单](SHA256SUMS.txt)

## 来源和停止条件

本目录只公开聚合材料。原 R10 登记来源为 [run05 归档](https://github.com/MeucoMei/TemporalGraph-R6/tree/ebeb93672f29a6f3c3577961a82da9cf8c267d04/audit/R10_Causal_Run05_20261213)。原 R13 见[冻结审计](https://github.com/MeucoMei/TemporalGraph-R6/tree/9d136058a64c84798a50a81f56780f5ac0604676/audit/R13_20261228)。本次本地复核分别通过原 R10 包内 126 项和 R13 发布清单 49 项。分析入口在服务器核对文件原件，准入前后一共绑定 144 个不同文件，计数范围与两份公开清单不同。

- [bindings.json](bindings.json) 固定原始锁、源码、登记提交、开发清单及六份原始测试回执。R10 原始私有摘要清单 SHA-256 与 R13 [旧审计](../R13_20261228/original_D_audit.json) 相符。新程序没有生成逐种子 D 排名。
- [paired.py](paired.py) 读取两份指标包与十份已锁定基线排名。原始 NPZ 数组整体解压，分析只取 D 的倒数排名，未对其他方法做新增检验。核对 D 倒数排名可取值时仅做集合成员检查。未读出模型参数，开发检查点按字节校验摘要。R10 测试 logits 只对照既有回执所载摘要，没有加载其内容。
- [admission.json](admission.json) 记录两数据集共同通过后、开始统计前的准入状态。[fairness.json](fairness.json) 记录全部配置与最佳轮。[cpu.log](cpu.log) 是容器输出与脚本核验日志。[completion.json](completion.json) 记录耗时及原始结果摘要。[container.json](container.json) 为容器退出状态、只读挂载和作者源码检查的脱敏摘录。除输出目录外，所有输入挂载为只读，根文件系统只读、无网络、无 GPU 设备，无额外安装。
- [check_shards.py](check_shards.py) 仅比较十份分片的训练文本和执行摘要，另外核查两项已交接任务的恢复前后验证差值。没有执行训练文本。结果见 [shards.log](shards.log)。
- 如果身份、摘要或阈值核验不符，代码在相关检查处停止。实际运行首次成功，无统计重试、排除或改参。配对 CSV 在导出文本时发生 CRLF 到 LF 的换行转换，已按原始回执恢复 CRLF 并逐文件核对服务器 SHA-256，所有数值保持原样。JSON 及 CSV 的字节摘要均与容器原件相符。

## 时钟与顺序

GitHub [登记提交](https://github.com/MeucoMei/TemporalGraph-R6/commit/884c7e47a0be3d2cefd4bbf795686145f44cf6f7) 的 UTC 为 07:33:24。登记提交返回且回读内容相符后，程序将这个提交号和协议哈希写入绑定文件。原主机记录协议文件于 07:26:32 落盘，07:27:09 写入含提交号的登记记录，07:29:37 写入分析脚本，容器于 07:30:00 启动。以上均保留各自时钟的原始 UTC 表示。

主机显示 NTP 未同步。执行后两次通过本机请求前后时间夹取服务器时间，均显示主机慢约 571 秒。用该偏差估计，容器启动约为本机 07:39:31 UTC。这个换算仅用于解释时钟差，不是对过去钟差的精确校准。登记先后顺序还可通过程序依赖关系核查。驱动先校验绑定文件 SHA-256，再校验协议正文 SHA-256，绑定文件须包含已获得的 GitHub 提交号，之后才核验并读取私有指标。未改主机时间或任何原始时间戳，未将本次分析描述为前瞻性独立研究。原始记录见 [chronology.json](chronology.json)。

## 如何复核

在保留仓库原始字节的检出目录运行下列命令。Windows 下可选择关闭检出时的自动换行转换。清单采用相对仓库根目录的路径，列入本次协议、报告、统计和审计文件，不包含清单自身及会持续更新的根目录 README。

```sh
sha256sum -c audit/R13C_20261228/SHA256SUMS.txt
python -B audit/R13C_20261228/verify_public.py
```

[公开复核程序](verify_public.py) 仅需 Python 3.11 或更高版本的标准库。它从公开的原 R10 和 R13 指标独立重算 36 个种子差、原始均值、普通池非劣效效应、困难池增益及 12 项 Holm 决策，同时核对 6 项选型、锁验证顺序、唯一派发、重载差值和工件摘要。源簇区间及尾概率不能从公开均值重新推导。[制图程序](draw_effects.py) 从公开 paired.json 生成[矢量区间图](../../results/R13C_20261228/effects.svg)。

具备私有原件的授权复核者可查阅 [CPU 启动器](run_cpu.sh) 的逻辑挂载。R 为 R13 最终恢复根，F 为 R10 run05 根，S 为冻结 SX 代码根，C 为新的独立工作根。C 下的 work 放入原字节的 paired.py、bindings.json 和重命名为 protocol.md 的登记文件，另备空的 public、log 目录。启动器按绝对环境路径挂载既有镜像及输入，拒绝覆盖原输出。原始验证锁中的逻辑路径保持不变。真实私有路径、凭据、事件、候选、逐查询数组、排名及模型均不发布。
