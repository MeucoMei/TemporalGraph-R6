# P9 公开核验与受限复现

**仅查发布物**。保留目录结构，使用 Python 3.12 执行 python -B verify9.py。它校验公开 SHA-256、预登记、回执、原始发布引用、模型摘要对应关系、分组汇总、40 个差值、Holm 校正与判定。逐查询记录不公开，不能用均值表重建配对抽样。独立统计重算程序及数值误差见 recheck9.py 和 recheck9.json。

**在有权使用原数据的独立目录内重做**。请保留本归档，另建空目录。设子目录 rel 放本目录顶层 Python、protocol.md 和 math/check.py，sources 放原始文件，private 放本地工件。rel/sources 内放固定结构脚本及清单。使用 Python 3.12.10、NumPy 2.5.3、SciPy 1.18.1、LightGBM 4.6.0 以及 DuckDB 1.3.2。下载链接详见 [来源](sources/provenance.md)。原月度文件使用各自 YYYY-MM.parquet 文件名。先核对来源哈希。结构脚本执行位置为 sources。仅使用本地来源时不要把下载日志和私有资料放在公开目录。

```
cd sources
python -B ../rel/sources/structure9.py
cd ..
python -B rel/fit.py lkml
python -B rel/fit.py hn
python -B rel/math/check.py
python -B rel/preflight.py
python -B rel/lock9.py
python -B rel/test9.py lkml 2
python -B rel/test9.py hn 3
python -B rel/gate9.py
python -B rel/recheck9.py
python -B rel/balance9.py
```

请先将新生成的 sources/structure9.json 与 rel/sources/structure9.json 做字节比较。禁止 Python -O。运行环境 OPENBLAS_NUM_THREADS=1，OMP_NUM_THREADS 拟合为 2、推理及统计为 1。评分时两站可同时运行，各有独立路径，训练与锁定测试之间须完成共同验证锁。gate9.py 只在两站封存成功后运行，先做流、身份、候选与数值核验，再自动运行 stat9.py。开发中间数据由时间流构造，代码不对测试期拟合。SHA256SUMS.txt 检查的是本次实际归档，不要求新机器的运行时间或序列化字节与本次相同。

**中断路径**。每 100 条写入一次私有分块。已有成功结果勿重发。仅对已终止且无最终结果的数值中断作审计后续接，本轮为 python -B rel/resume.py hn 3。所有完整分块保持不动。程序先核验原锁和分块、按时间重建历史并跳过已提交的查询；从第一条未提交名单继续。未落盘的运算可能重新执行。在冻结的数值缩放均失败时重排 LP 变量，复原坐标并用原始问题的约束和独立对偶界验收。多重最优分配可能因求解器及列顺序而不同。恢复代码有独立回执，未替换原锁。第一次运行日志中只对本机绝对路径作去标识化，私有原件留存。数值错误证据见 repairs 目录。
