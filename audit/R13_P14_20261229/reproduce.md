# P14 与 P14-S 复核

仅复核汇总可运行 `python -B verify.py`。使用未经换行转换的发布目录。检查清单、登记绑定、拟合与评分时间顺序、两池训练前缀、计量条数、配对均差、同时区间、Holm 与准入。复核汇总不要求也不能还原原始主体。

从合法来源私下复算时，在全新目录中将本包放入 rel，建立同级 private，终端位于共同父目录。保留发布目录只读副本，复算副本只拷贝 *.py、protocol.md、supplement.md、inputs.json、centos.json、clock.json。保留 clock.json 用来追溯既往故障。不得把新的复算写回本次审计。统一 UTF-8、单线程 CPU，Python 3.12.10，NumPy 2.5.3、SciPy 1.18.1、LightGBM 4.6.0。PowerShell 示例

```powershell
$env:OPENBLAS_NUM_THREADS='1'
$env:OMP_NUM_THREADS='1'
$env:PYTHONUTF8='1'
python -B rel/acquire.py
python -B rel/centos.py
python -B rel/archive.py rh
python -B rel/archive_ce.py ce
python -B rel/selftest.py
python -B rel/train.py check
python -B rel/train.py fit
python -B rel/score.py lock
python -B rel/score.py rh
python -B rel/score.py ce
python -B rel/stats.py
python -B rel/review.py
python -B rel/reweight.py
python -B rel/splits.py
```

逐条检查退出码。有下载失败时按原 URL 恢复缺件，不变更数据版本。获取程序核对登记字节哈希，服从来源访问条件，不能访问时停在输入检查。独立检查归档时钟可在另一个没有 clock.json 的副本运行 clockcheck.py。不要用失败自检版本 selftest_v1.py 作正式入口。运行时间戳、新打包容器元数据和平台数值库可能导致文件散列差异。发布包以实际执行回执为准。

- archive.py、archive_ce.py 与 features.py 复用 P12 的正文清理、预热词表和图语义控制。归档身份只在站内用于重放。词表仅在预热消息中学习。逻辑时刻是当前及以前有效时间戳的累计最大值，父消息必须已入库。不修补未解析历史。
- state.py 按秒重放消息，risk.py 生成资格集合、同秒真项排除、两个压力条件及置换。G 的 83 项来自 P12 完整 F，B 为 127 项，R 为 131 项，T 与 S 各 137 项，W 为 128 项。最近发言对照只报排名。候选对中的第一个位置用于监督和评价，不输入树模型。未获首答的等待时长等于消息年龄乘以状态指示。T 是成组检验，不能直接归因于其中某一列。
- train.py 保存每个模型及训练阶段前缀摘要。score.py 在锁定后重放先前训练期校验摘要，后续历史只逐秒向前更新。联合统计逻辑在 stats.py 中。每个重抽样复本，站内共用发送者、接收者和 20 个等宽时间块的乘积权重，保持重叠查询相关性。两站使用独立随机流，同序号合并取族最大值。次数 5000，线性分位。等权与删块只是敏感性分析。
- review.py 在私有输出上另用二分查找和已发生消息清单重做目标资格、前 50、直接回复者和等待时间，显式列举并列名次复核计分。若要重新生成公开复核所需的完整包，应保留新运行日志并另建清单，不能复用旧运行的锁。不得公开私有目录或输出任何个人识别资料。
