# P14-S 独立补充登记

父提交 [de7732e](https://github.com/MeucoMei/TemporalGraph-R6/commit/de7732e4a9fe6cd3957e0076384afd3c8f2c2e4e)。[原协议](protocol.md) 两站准入 **BLOCKED_UNQUALIFIED_CLOCK**。FreeBSD 15423 行，去重和地址检查后 15387 行全部时间不合格，保留空数组 IndexError 与[时钟审计](clock.json)，不补时区、不改时序。本次经单独授权。原判定不变，R-help 的模型与评分仅执行一次，作为可执行部分复用。迄今仅转换了 R-help，做了合成自检。未拟合、未看评分。合成测试改变一个并发对象后仍检查旧编号，已修为检查实际并发编号，保留旧断言，研究实现不变。

仅在补充分析中将第二个社区固定为 [CentOS](https://lists.centos.org/pipermail/centos/) users 邮件列表，站号 1。新查 11 个归档，按可获取带时区的首月条目量、技术问答性质、格式和全年度完整性选定。首月 10398 项、1732 个不同 Message-ID 字段值，大量重复，保留原去重。已完成全年 12 个文件时钟格式核验，未构建该站事件和特征。[输入](centos.json) SHA-256 为 1d0cf7d98ae585185c40aa950264da0532cefb3c30a6698d4fa804a86cb27cf5。对相同的 17 个目录、4226 份材料查 CentOS 归档 URL 与 centos-users，未见既往使用，不能排除别名、远端或未记录使用。

R-help 使用原输入、原站号和原转换。CentOS 同转换，仅换文件清单绑定与站号映射。其余逐条沿用原协议，两站两池 24 次拟合、32 项主检验、128 项次检验及全部冻结准入门槛均不变。不得为原 P14 填补成功或据结果再换社区。使用[多因子重加权](https://arxiv.org/abs/1106.2125)的限制同前。两社区仍为同媒介。
