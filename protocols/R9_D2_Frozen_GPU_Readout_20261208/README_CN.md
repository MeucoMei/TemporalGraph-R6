# R9-D2 执行说明

**本包已在 ChatGPT 本地完成代码、原 R9-D 源码哈希核对、6 项合成/封存测试及 Bash 语法检查；尚未在真实机房 GPU/冻结模型运行。** 本地 PyTorch 2.10.0+cpu、无 CUDA、Docker 和原 R6 检查点。合成结果绝非真实性能证据。

先阅读 `PROTOCOL_D2_CN.md` 与 `source/PROTOCOL_READOUT_CN.md`。原 R9/D/D1 结果均冻结保留；使用新目录运行，不修改旧模型、代码、镜像及数据，不读取测试文件。

## 原机房执行（沿用 D1 run02 的实际路径）

解压到独立目录，先校验清单，再设置路径。变量右侧需替换为真实绝对路径，不是照抄占位符。`R6_ROOT` 可直接复用 D1 的 `R6_INPUT_VIEW`；`R9_RESULTS` 使用 99420ff 完成包中原字节的 results。`WIKI_RUNS`、`LASTFM_RUNS` 分别指原 R6 的 runs 根目录，包含 `fixed_50pct/seed{0,1,2}`，Wiki 还须含 `frozen_gate_diagnosis.json`。禁止拿 R7/R8 checkpoint 替代。

```bash
cd R9_D2_Frozen_GPU_Readout
sha256sum -c SHA256SUMS.txt
export R6_ROOT=... R6_SCRIPTS=... TGN=...
export R9_RESULTS=...
export WIKI_RUNS=... WIKI_LOCK=...
export LASTFM_RUNS=... LASTFM_LOCK=...
# 直接使用 run02 原只读 site 目录和其原清单；不安装任何东西。
export R9D1_DEPS=...
export R9D1_DEPS_MANIFEST=...
# 仅选择经过实验室调度预约且完全空闲的原机房 RTX 3090。
# 下面的 0 是示例，须根据 nvidia-smi 和实际预约决定。
export R9D2_GPU=0
export R9D2_OUT=...  # 新且不存在的独立输出目录
# 若原固定镜像需要用本地 tag 指定，可设 R6_IMAGE；实际 ID 仍必须相同。
bash run_r9d2.sh
```

已核验 run02 的依赖清单原始哈希为 `3766985a676e226027c2faaf580fe07ae2155cdde4c0284b00ccad56256ea903`，1512 个文件。pandas wheel 哈希 `c124333816c3a9b03fbeef3a9f230ba9a737e9e5bb4060aa2107a86cc0a497fc`。复用目录和清单均必须存在；如实际归档布局不同，按真实路径定位，而不是重建清单。不要更换依赖或改科学源码。Docker 需支持原本地镜像、NVIDIA 容器运行时、--gpus、--mount 和 --pull=never。镜像、运行时、依赖、数据或权限检查失败均停止并归档。无空闲 GPU 不运行，也不要停掉别人的任务。

## 阶段与产物

1. CPU 预检、原 R9 gate、依赖清单及合成测试先过。GPU 推理程序不导入 pandas/Scipy/读出优化器；只给指定 GPU，执行冻结 R6 原评分路径。每次启动 GPU 容器前检查空闲。六个种子逐一执行，任何失败立即停止，不自动重试。
2. `extract/{Wikipedia,LastFM}/seedN/`：`environment.json`, `parity.json`, 通过时 `validation_logits_PRIVATE.npz` 和 `export_receipt.json`。若 seed0 失败则其余 0/5，不开始读出。
3. 六份 export 通过才生成 `gpu_release.json`；CPU 阶段通过原 `readout.py` 核验原验证候选及 rank、拟合 B/D，保存 `readout/.../B_fit.json`, `D_fit.json`, `receipt.json`, 私有 `late_metrics.npz`。CPU 完全不加载 checkpoint/TGN 引擎、不挂 GPU。
4. CPU `analyze` 先核验六份 release 绑定，再调用原统计代码，生成 `readout/joint.json`, `contrasts.csv`, `metrics.csv`。仅完整联合结果能判定 DEVELOPMENT_SUPPORT 或 NOT_SUPPORTED。任何异常保留 `run_status.txt` 与日志，不补跑、调参或删种子。
5. 公开报告须区分六次验证推理、十二次轻量拟合与八项科学端点，报告实际运行成本、所有效应及区间、正负结果、版本/哈希/退出状态。公开 GitHub 仅上传经检查的聚合统计、协议、源码、环境、回执和日志；禁止上传 `validation_logits_PRIVATE.npz`、`late_metrics.npz`、原候选/权重/排名/原始数据及任何测试文件。不得直接上传整个输出目录。

## 本地检查与限制

`local_audit/selftest.log` 是本地真实执行的合成测试，包含冻结读出合成恢复、精确半秩、准入边界、缺失 export 拒绝、哈希篡改拒绝、分阶段与源代码检查。`run_r9d2.sh` Bash 语法已检查。未在原镜像、NVIDIA 容器运行时、真实旧 checkpoint 上执行，GPU复现可能仍不达标；即使技术准入通过，增量读出也可能不提高 MRR。不可据本地合成结果报告科学成功。若 GPU 原环境仍未通过则结束该分支。
