# 预登记清单摘要抄录勘误

首次转换在读取任何消息之前触发 inputs.json 摘要断言失败。原登记 88fa592ad1f83f7e201ccdd942304336cff69ec8 中 protocol.md 抄录 65 位，子串 beefe 多写一位 e。直接回读同次登记的 inputs.json（Git blob 11763cd2e1ec1742f693592cc7fd22694a32cda1），逐字节核对本地副本，复算 SHA-256 为 a81e2224f45115aa417d716f8f07f1a5e9cbefe4b0823b69b0b3095bbac2f7ce。唯一修正为将转换器断言指向该 64 位值。原协议文字、24 份文件、每份摘要、方法和判据全部不变。此前无拟合和评分。

失败版本 archive.py 摘要 e4d65d8454086efb1b4be9986a4cd21e12ca6eb25959a14c6b3f25807d018361。原始失败日志 d91104566c54ac0af0c99dfa249a24f3eb9ea51fafef015aea1b289e925b7154 私存，含本机路径。
