# R9-D1 CPU 技术修复执行审计

**执行日期：**2026-12-08（Asia/Singapore）  
**状态：**固定运行环境预检阶段 `TECHNICAL_STOP`；真实 CPU 复放 `0/6`。

## 执行结果

我在原 R6 机房服务器上按冻结的 `run_r9d1.sh` 执行了一次，使用本地既有、未下载或重建的固定 Docker 镜像。镜像 ID 与协议固定值 `sha256:7693a9e0f67b5d94d15d694bbbc2fe4a8492f0de4186c3eb5a59f1f85ec8189a` 完全一致；D1 包内 SHA-256 清单通过。原 R6 TGN 源码清单、R9-D 两份验证锁、Wikipedia 冻结准入回执、R9 结果固定哈希，以及八个 R6 事件/候选/特征输入哈希均已核对。

容器成功导入 Torch，代码中的 CPU 可见性断言通过：`torch.cuda.device_count() == 0` 且 `torch.cuda.is_available() == false`。随后在 `import scipy,pandas` 处停止，错误为 `ModuleNotFoundError: No module named 'pandas'`。运行器只有在该导入之后才写出运行时版本元数据，因此本次没有记录 Torch、NumPy、SciPy 的精确版本。没有修改镜像、安装依赖或尝试其他镜像/运行环境。

冻结运行器于 `2026-12-08T02:37:40Z` 以 `exit_code=1` 退出。Wikipedia seed 0 未进入 `extract` 阶段；六个排名复放、读出拟合、联合分析及任何测试数据操作均未启动，也没有产生科学上的排名一致性结果。原冻结门槛和 R9-D 结论未变。

根据 D1 的 fail-closed 协议，本次不重试。服务器上的 `outputs/run01` 保留为唯一失败尝试。公开审计包不含检查点、验证排名、候选、测试文件、逐查询不一致表或模型权重。

## 输入布局与旧成果保护

原 R6 输入分布在 Wikipedia 和 LastFM 两个归档根目录。为满足运行器要求的单一目录结构，且不编辑、不复制旧归档，我在新建的 D1 目录下建立了 `R6_INPUT_VIEW`，其中只有八个指向原始事件归档、验证候选和特征数组的文件级符号链接。经该视图读取的 SHA-256 与冻结哈希一致；视图内没有测试候选、测试排名或测试回执。原 R6、R8、R9 文件未改动。

Wikipedia 与 LastFM 的验证锁分别匹配此前审计的固定哈希，Wikipedia 准入回执也匹配。六份 `fixed_50pct/seed{0,1,2}` 的 `best.pt`、`fit_receipt.json` 和 `validation_ranks.npz` 均确认存在；本次因环境预检失败，未打开或哈希这些检查点内容和排名内容。

## 实际运行限制

冻结启动器使用 `--pull=never`、`--network none`、`--read-only`、2 CPU、8 GiB 内存、移除 Linux capabilities、`no-new-privileges`，并设置 `CUDA_VISIBLE_DEVICES=-1`、`NVIDIA_VISIBLE_DEVICES=void`。没有向容器请求或传入 GPU。镜像 ID 符合固定值；本机镜像未提供 RepoDigest 元数据。

## 审计文件

- `run_status.txt`：冻结启动器写入的退出码和结束时间。
- `image_binding.txt`：实际镜像 ID、固定值和启动时间。
- `logs/preflight.log`：原样保存的预检日志，记录缺少 `pandas`。
- `input_sha256.txt`：本次预检前核对的固定输入与锁文件哈希。
- `SHA256SUMS.txt`：公开审计包文件清单。

这是环境技术阻塞，不是负面的科学结果。未来若另行授权尝试，必须先在满足原协议的固定运行环境中提供冻结依赖；本审计不授权修改或重建镜像。
