# P10 复算指南

在只读的本目录运行 Python 3.12 的 `python -B verify10.py`。只需标准库。检查 SHA-256 清单、预登记和唯一联合锁、开发与测试摘要、指标分组、机会转化、差值、同时区间的算术关系、Holm p 与判定。私有摘要用于验证文件绑定关系，公开均值不能恢复自举或独立证明私有输入真实性。原模型、受限记录和私有文件必须另行取得合法访问。

## 从授权来源在新目录复现

使用隔离目录，保留发布物及原始现场不动。新建 rel、rel/sources、private、sources。将本目录顶层的 .py 和 protocol.md 复制到 rel，sources/structure10.py 和登记的 sources/structure10.json 复制至 rel/sources。将两个压缩件按[来源](sources/provenance.md)中的原文件名置于工作根的 sources。代码使用 Python 3.12.10，NumPy 2.5.3，SciPy 1.18.1，LightGBM 4.6.0。禁止 Python -O。OPENBLAS_NUM_THREADS=1，基础拟合用 OMP_NUM_THREADS=2，其他阶段为 1。

```
cd sources
python -B ../rel/sources/structure10.py
cd ..
python -B rel/fit.py w3c
python -B rel/fit.py enron
python -B rel/develop.py w3c
python -B rel/develop.py enron
python -B rel/preflight.py
python -B rel/lock10.py
python -B rel/test10.py enron
python -B rel/test10.py w3c
python -B rel/gate10.py
python -B rel/recheck10.py
python -B rel/fix_endpoints.py
python -B rel/recheck10.py
python -B rel/analyze10.py
```

核对 sources/structure10.json 与 rel/sources/structure10.json 一致，再进入拟合。按行执行，前一步必须成功并有回执，只有第一次独立复核是例外。原锁中的 stat10.py 保留了原始次族对象错误。第一次 recheck10.py 应以 CSV identities 停止。只在核对与[失败记录](repairs/01/recheck10.json)完全同因且两个站点各恰有两项自比时才运行 fix_endpoints.py。该脚本先存档原统计和失败回执，再按预登记更正比较对象并重算统计。第二次独立复核必须通过。其他差异立即停止。两个站点锁定测试可并行，每个站点单实例。每 125 张名单写一份分块并在最后补齐尾块。若发生事故先核对现场及已保存块，禁止在另一个活跃进程上重复启动。gate10.py 检查两站回执、原始时间流、全部候选及查询、分块和决策，再调用 stat10.py。recheck10.py 使用独立程序重算配对指数权重、同时区间和校正。verify10.py 固定核对原始发布的字节和锁，不能用来要求新机器生成相同时间戳或相同二进制序列化字节。

## 审计边界

先比对登记提交和原始输入摘要，再解释统计。重放依赖本地事件，合成自检与实际成绩分开。P8 及 P9 的四个求解文件来自直接父版本，仅在新站同一基础拟合和相同候选上运行。不同最优解的排序分配可受数值库和变量次序影响。历史实验本身未更改。所有公开指标是离线、给定拟合与数据窗口的描述。研究没有部署到邮件系统。
