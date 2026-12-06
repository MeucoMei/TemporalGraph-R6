# Windows 宿主机的 WSL2 CUDA 评估

## 实测

2026-12-04 23:03（新加坡时间），Windows 11 专业版构建 26200 的 `nvidia-smi` 查到 RTX 5060 Ti、驱动 610.88、计算能力 12.0、8,151 MiB 总显存。独立的 Windows PyTorch 2.7.1+cu128 环境识别了 sm_120，完成了 GPU 矩阵乘法。复查时，Wikipedia 的种子 1 和 2 均在训练，两个检查点持续写入。原始探测记录存放于 `environment/windows_wsl2_recheck.txt` 和 `environment/craft_runtime.json`。

`wsl --status`、`wsl --list --verbose`、`wsl --version` 均报告 WSL 未安装。Windows Hypervisor 已运行，当前会话无管理员权限。已有 VMware 来宾可 SSH，Linux 中只枚举到 VMware SVGA II，缺少可供 CUDA 使用的 NVIDIA 设备。

## WSL2 路径

Windows 版本与硬件具备部署 WSL2 CUDA 的条件。这是基于已验证的宿主设备和厂商要求所做的可行性判断，来宾 CUDA 必须等 WSL2 安装后实测。微软的标准 WSL 安装流程需要管理员权限和重启。GoogleLocal CRAFT 于 2026-12-05 暂停后在 2026-12-06 恢复并完成第三个种子，三个种子的检查点和测试结果均已保存；WSL2 安装状态没有变化。 [微软 WSL 安装](https://learn.microsoft.com/en-us/windows/wsl/install) · [微软 WSL2 CUDA 说明](https://learn.microsoft.com/en-us/windows/ai/directml/gpu-cuda-in-wsl)

启用后先在 Linux 中执行迁移脚本的 `probe`，确认 NVIDIA 设备和 Toolkit。WSL2 通过 Windows 驱动提供 CUDA 设备，在 Ubuntu 中安装所需版本的 CUDA Toolkit 即可。ATNSF 的脚本选定 CPython 3.12.10、PyTorch 2.9.1+cu130、torchvision 0.24.1+cu130，并检查 CUDA Toolkit 13.0 的 `nvcc` 后再编译原项目 CUDA 扩展。 [NVIDIA WSL CUDA 指南](https://docs.nvidia.com/cuda/wsl-user-guide/) · [ATNSF 官方源码](https://github.com/yongqiu-star/ATNSF/tree/4420ff463edbffa0640812574fa917c13195101c)

CurNM 冻结发布版的 C++ 采样器使用 CPython 3.9 ABI，在已提供的 Linux 虚拟机上成功加载。其 NVIDIA 路径还需要与所选 PyTorch 2.7.1+cu128、CPython 3.9 和 sm_120 匹配的 CUDA DGL 构建。已查到的 DGL 2.4.0 官方发布说明列到 PyTorch 2.4、CUDA 12.4。迁移脚本接受实际 CUDA DGL wheel 及 SHA-256，并实测 GPU 图构图和消息传递；这一验证目前受 Linux GPU 条件限制。 [DGL 发布记录](https://github.com/dmlc/dgl/releases/tag/v2.4.0) · [CurNM 官方源码](https://github.com/zziyue83/CurNM/tree/496afdc1103c95c0d14f85850cf761b9c05498c9)

## 运行入口和恢复

- `scripts/run_linux_gpu_legacy_baselines.sh` 支持 `probe`、`install-atnsf`、`install-curnm`、`run-atnsf`、`run-curnm`。它可用于 WSL2 或独立 Linux GPU 主机。部署时保留同一运行根目录下的 `scripts`、`official` 和 `data` 布局。在 VMware 来宾完成了 GNU Bash 语法验证，`probe` 以退出码 78 记录 GPU 不可用。
- 原版 TGL Wikipedia 的 `edges.csv`、`edge_features.pt` 与 `ext_full.npz` 已下载并核验，Windows R6 的 `data/tgl/WIKI/` 已保存 SHA-256 一致的副本。`scripts/stage_r6_to_linux.sh` 从原始 R6 目录复制这三项数据并校验，复制两个冻结源码仓库到独立 Linux 工作目录。该迁移步骤已在 VMware 来宾上完整验证。
- Windows `scripts/resume_craft_after_host_restart.ps1` 供计划内主机重启后恢复。现有训练期间执行该脚本只报告已有进程。重启后的正式续跑读取每轮检查点，已完成并通过哈希核验的种子会跳过。
- CurNM 和 ATNSF 的完整模型训练状态为 BLOCKED。当前宿主机有可用 CUDA GPU，阻塞位于 Linux GPU 运行环境和 CurNM 的兼容 DGL 构建。

