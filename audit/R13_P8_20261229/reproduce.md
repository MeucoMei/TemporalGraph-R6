# P8 复算指南

公开审计使用纯标准库。完整下载本目录并保持字节不变，在目录内运行 python -B verify8.py。校验器复查 SHA-256 文件、锁、时间顺序、合成检查、表间分母、置信区间与 Holm 校正及验收标记。它仅能确认私有记录的摘要关联，不能仅靠汇总表重建配对重抽样。

## 另建工作区重做

将此目录的顶层程序和 protocol.md 复制到新建的 rel。保留 rel/math 的四份检查程序和 JSON、rel/sources/structure8.json，勿带入其他旧运行输出。新工作区的 private 与 sources 为空目录，与 rel 同级。按[来源和署名说明](sources/source_review8.md)及[完整性绑定](sources/structure8.json)从原发布方取得原压缩包放进同级 sources，核对两个归档及成员 SHA-256。可另行从原档复算结构表。对归档只读成员，不会将任意路径解包到工作区。

使用 Python 3.12.10、NumPy 2.5.3、SciPy 1.18.1 和 LightGBM 4.6.0，OPENBLAS_NUM_THREADS 和 OMP_NUM_THREADS 均为 1，LightGBM 用两线程。禁用 Python 的断言优化。另在干净副本运行 [quota_check.py](math/quota_check.py) 和 [policy_checks.py](math/policy_checks.py) 可复核合成结果，执行位置参见各自说明。所有程序均限已有研究对象。

~~~text
python -B rel/preflight.py
python -B rel/fit.py facebook
python -B rel/fit.py greek
python -B rel/lock8.py
python -B rel/test8.py greek
python -B rel/test8.py facebook
python -B rel/gate8.py
python -B rel/recheck8.py
python -B rel/account8.py
~~~

锁创建后两个 test8 可并行。两者完成才执行 gate8，后者复核身份和证书并自动调用 stat8.run。recheck8 用另一份实现对封存指标独立重抽样。account8 是单独的事后描述性分解。原始模型、事件及逐查询结果不会被写入公开目录。时间、耗时和包含时间的回执摘要在新运行中会变化。输入绑定、候选与查询摘要、统计定义和数值容差是复核重点。同分键固定全名单和前缀顺序，优化器在非唯一最优解上可能因数值环境不同给出不同分配。

## 公开范围

公开研究记录包括协议、模型代码、合成案例、数学核查、检索题录、数据来源、聚合表和运行回执。遵循来源方所列署名与相同方式共享条件，数据库衍生成果分别沿用对应条款，详见[来源核查](sources/source_review8.md)。不分发原始事件、名单、单人记录、逐事件分数、权重、任何登录信息或论文文件。正式使用时仍应复核具体数据许可、研究伦理和输出限制。
