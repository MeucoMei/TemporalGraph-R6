# R9-D1 run02 有限依赖修复与真实复放审计

**日期：**2026-12-08（Asia/Singapore）  
**状态：**依赖修复、固定运行时预检和合成自检通过；Wikipedia seed 0 的真实 CPU 复放未通过冻结排名一致率，按协议停止。其余五个种子未启动。

## 运行环境依赖修复

保留原 Docker 镜像（ID 与冻结 pin 均为 `sha256:7693a9e0f67b5d94d15d694bbbc2fe4a8492f0de4186c3eb5a59f1f85ec8189a`）和此前 `run01` 失败审计。未修改或重建镜像。

在 Windows 侧既有离线 wheelhouse 找到 `pandas-2.2.3-cp311-cp311-manylinux_2_17_x86_64.manylinux2014_x86_64.whl`，SHA-256 为 `c124333816c3a9b03fbeef3a9f230ba9a737e9e5bb4060aa2107a86cc0a497fc`，大小 13,058,505 bytes。只把该 wheel 传至服务器新建的 `dependency_repair/run02` 目录，并用原固定镜像、`--network none` 将 pandas 离线安装到独立 `site` 目录。安装目录以只读挂载提供给运行容器。

wheel 的基础运行依赖均已由镜像中现有版本满足：NumPy 1.26.4、python-dateutil 4.0.0、pytz 2024.2、tzdata 2026.6。未安装或替换任何传递依赖。依赖版本检查、pandas DataFrame/CSV 小型导入检查均通过。已生成安装目录 1,512 个文件的 SHA-256 清单，见 `dependency/pandas_site_SHA256SUMS.txt`；该清单 SHA-256 为 `3766985a676e226027c2faaf580fe07ae2155cdde4c0284b00ccad56256ea903`。

预检确认：Python 3.11.11；PyTorch 2.6.0+cu124（CUDA 构建 12.4）；NumPy 1.26.4；SciPy 1.17.1；pandas 2.2.3。Torch 可见 CUDA 设备数为 0 且 `cuda.is_available()` 为 false。SciPy、NumPy、PyTorch 均未升级、替换或重装。D1 固定运行时预检和两项合成自检通过，日志分别见 `dependency/logs/dependency_preflight.log` 与 `dependency/logs/d1_preflight.log`。

原冻结启动脚本未修改。为将独立依赖传入运行容器，创建了外置启动器副本 `run_r9d1_with_deps.sh`；变更仅包括指向原 D1 套件目录、要求独立依赖路径、设置 `PYTHONPATH=/r9d1_deps`，以及新增该路径的只读 bind mount。副本 SHA-256 为 `c20adbc6c2d099b46abcb06df75815b618f977183a04507f05cbe4bd7dae9ff6`；变更记录见 `wrapper_change_record.txt`。原套件清单再次通过。

## Wikipedia seed 0 真实复放

只运行了冻结队列规定的首项 Wikipedia seed 0。CPU 重放耗时 33.922 秒，未使用 GPU、未训练 TGN、未进行读出拟合，未读取测试分数。

| 候选池 | 查询数 | 不同排名 | 完全一致率 | 冻结门槛 | MRR 绝对误差 |
|---|---:|---:|---:|---:|---:|
| 普通池 | 1,345 | 12 | 0.9910780669（99.1078%） | ≥99.9% | 8.6408×10⁻⁸ |
| 困难池 | 1,345 | 5 | 0.9962825279（99.6283%） | ≥99.9% | 3.1501×10⁻⁶ |

两池 MRR 误差都低于原阈值 `0.0001`，但排名一致率不达标，不能以 MRR 误差代替排名门槛。按原判据 seed 0 未通过，启动器退出码为 1；按冻结协议没有启动其余 Wikipedia/LastFM 种子，也没有生成读出拟合或联合统计结果。该结果是 R9-D 技术准入失败，不应表述为本文方法的科学负结果。

运行器生成了 `parity_mismatches_PRIVATE.csv`（仅在服务器输出目录）。我只从目录清单确认了文件名和大小，未打开、哈希、复制或上传该文件。公开审计仅含聚合指标和冻结日志。

## 审计范围与执行备注

- `run01` 原失败审计与镜像均保留；run02 使用新输出目录。
- 只读输入视图、验证锁、候选/特征/事件哈希及 TGN 源码清单均与前次审计一致。
- 容器限制为无网络、只读根文件系统、2 CPU、8 GiB，禁用 CUDA 可见性，无 GPU 设备挂载。
- 一次早期预检编排尝试受到 Windows CRLF 和标准输入传递方式影响，在 D1 预检/自检阶段之前失败；其后修正调用方式，保存了通过的依赖预检和官方 D1 自检日志。它未挂载实验数据，也未启动真实复放。
- 离线安装命令成功安装 pandas；紧接的终端文件列表命令因 CRLF 被解析成 `sort\r` 而返回非零。随后在干净命令中生成完整安装树清单，依赖检查和 D1 自检均通过。
- 未因排名差异再次改变依赖、数值库、容器或复放环境；没有重试 seed 0。

完整运行日志、聚合结果和依赖 SHA-256 记录位于本目录。`parity_mismatches_PRIVATE.csv`、测试工件、权重及原始数据未上传。
