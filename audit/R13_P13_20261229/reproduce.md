# 资料和复核入口

[协议](protocol.md) 与 [授权补充](supplement.md) 的目标不同。登记前先做材料适配性预检。正式判定见 [字段证据矩阵](sources.csv) 和 [回执](gate.json)。负向判定基于当前公开发布和可访问范围，未推断平台内部没有相应数据。

## 来源与许可

- [Guo 等的 KuaiLive-M3](https://arxiv.org/abs/2607.24862)，[数据发布页](https://huggingface.co/datasets/imgkkk2004/KuaiLive-M3/tree/417923d442a793b3e92cc7e079dd4b73fe706c30)，[字段说明](https://imgkkk574.github.io/KuaiLive-M3/description/)。元数据标注 CC BY-SA 4.0。只读取直播会话与未进入的展示。未使用评论正文、性别、年龄、跨域视频、未来生成的房间级嵌入、视频统计或问卷。原论文第 3 节说明按四周活跃入样，实际部署时未知未来活跃度。结论限定既定队列。
- [Gao 等的 KuaiRand](https://doi.org/10.1145/3511808.3557624)，[Zenodo](https://zenodo.org/records/10439422)。仅作资格核查。未使用按月的整期视频统计或关注标签做模型选择。作者字段明确 is_follow 是按钮反馈。总日志行数是解包后标准两段加随机一段，勿与仅某些分段的文献数字混用。
- 本目录中基于平台数据的汇总和派生表按 [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) 标明，改变包括整群抽样、去重、日聚合、建模及统计。各原材料、题录、论文和代码各自的使用条件不因本目录改变。无原始个体记录或模型发布。使用者应确认二次分析、隐私、机构与期刊要求。

## 可重复性

在公开包目录运行 `python -B verify.py`。标准库即可验证 SHA-256 清单、主锁、训练与评分顺序、分组分母、指标差、Holm 和准入判断。清单不含自身和报告副本。公开表不能独立恢复原始 Bootstrap 随机分布或逐会话标签。

如有处理原始材料的适当权限，在全新目录建立 rel、private、temp。将公开包中的 .py 脚本、protocol.md、supplement.md、m3.json、sources.csv、catalog.json、additional.json、gate.json 复制到 rel。保留公开包用作对照，不得覆盖。用 P13_INPUT 指向私有大文件目录。按 [绑定](m3.json) 的修订与原发布摘要放入两份文件。如果需要重新获取，可在空的 P13_INPUT 目录运行 keepalive.py。每项运行独立记录，时间戳、文件压缩与浮点加和顺序可能影响文件级重放摘要。下载失败必须先核验实际字节后方可继续，不能用部分文件代替。执行环境采用 Python 3.12、DuckDB 1.3.2、LightGBM 4.6.0、NumPy 2.5.3、SciPy 1.18.1 和 requests。固定 OPENBLAS_NUM_THREADS=1 与 OMP_NUM_THREADS=1。按顺序运行，遇错误立即停。

```
python -B rel/show.py
python -B rel/tests.py
python -B rel/sessions.py
python -B rel/design.py train
python -B rel/fit.py
python -B rel/evaluate.py lock
python -B rel/evaluate.py test
python -B rel/stats.py
python -B rel/recheck.py
python -B rel/replicate.py
```

字段审计不依赖预测结果。若需另行复核，在隔离目录按 catalog.json 和 additional.json 的 url、key 与 sha256 恢复可用快照到 private，运行 gate.py，以原清单为准，勿用变更后的资料冒充原始检查。catalog.py 保存了第一批尝试，补取网页的地址、状态及摘要见 additional.json。未能取回首轮 CSV 文件头的网络错误已记录。后续改用固定修订和分段请求。文献检索可用 lit/retrieve.py 指向全新目录，lit/recover.py 和 lit/verify.py 分别补齐缺式和核对题名。第 26 式最后以相同查询再次请求。检索服务会更新，原题录与历史尝试原样保留。另有[直播主播与关注意愿研究](https://pubmed.ncbi.nlm.nih.gov/38572208/)，问卷意愿、退出时关注和实际信息价值是三个不同的测量对象。此项为登记后补查，未用于改动假设。
