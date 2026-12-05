# TemporalGraph R6 暂停记录

记录时间：2026-12-05T19:38:05+08:00（新加坡时间）
状态：**PAUSED_USER_REQUEST**

## 已完成与保留状态

- GoogleLocal 正式种子 1（程序 --seed 0）完成 142 轮，最佳验证轮次 127，测试 MRR 0.6220620759。既有完成标记有效。
- GoogleLocal 正式种子 2（程序 --seed 1）完成 146 轮，最佳验证轮次 131，测试 MRR 按逐查询排名重算为 0.6254089213；官方日志四舍五入值为 0.62540895。43,546 条测试查询的排名文件、模型和结果文件均与完成标记哈希一致。
- 第二个种子的累计训练时间 28,541.0029889 秒，累计采样时间 97.2274969 秒。训练与验证峰值分配显存 804,050,432 字节，保留显存 899,678,208 字节。
- 可恢复文件 checkpoints/craft/GoogleLocal/CRAFT/CRAFT_seed1_batchsize200_num_neighbors60_dropout0.1_numlayers2_vr6/resume_state.pt 已在 CPU 上成功读取。状态为 next_epoch=146、early_stop=true；SHA-256 为 596b5d6f16bec2cf9283d63cb632f5ca10d465bf18e79ab297fdcd84aefd0988。
- 模型 SHA-256：ab0607690b7946983d0a897248d6afe46117e32d979aa555b809c404d773074e。
- 排名 SHA-256：823cd03acf30bca885b8faef428825246de3189879be6ddcda4f56b330846617。
- 官方结果 SHA-256：a9ae7b8d4aef4f6aba908d75e4586f9fc67ff27cdf8c9e36dde26672e9eaef59。

## 待续项目

第三个正式种子对应 --seed 2。暂停时它尚未完成第一个训练轮次，也没有测试结果或完整恢复检查点。后续运行时由串行脚本先核验并跳过已完成的种子 0、1，再启动种子 2。

GoogleLocal 共同候选评分、ENS TGAT 正式阶段及 R6 汇总仍未完成。CurNM、ATNSF 的 Linux CUDA 运行环境与 ENS TGN 源码缺失状态保持原审计结论。冻结判据和训练规模未调整。

暂停前最后一次整卡采样为 2026-12-05 19:30:49，GPU 利用率 58%，显存 2,803 / 8,151 MiB。实时采样器和序列排程器现已停止。