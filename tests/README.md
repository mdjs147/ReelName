# 公开回归集

共 2,659 条断言，来自 9 个上游测试项目。这些历史样例可能已被训练或开发过程使用。它们用于比较解析行为，不是独立的真实媒体盲测或线上成功率。

[来源清单](sources.json)记录各上游仓库、提交号、许可和样例数。[许可原文](licenses/)随数据提供。每个项目单独存放为 UTF-8 JSON Lines，保留相应上游许可和逐例定位信息。项目维护者整理了文件名和断言，删去了目录、无关元数据及其他解析器的预测。存在敏感模式或没有可评分字段的记录没有纳入。

## 如何复测

在仓库根目录使用 Python 3.10 或更新版本。测试脚本只需要 Python 标准库。任选本机 EXE 或本地 HTTP 服务，服务使用方式见[主页](../README.md)。

```sh
python tests/benchmark.py --check
python tests/benchmark.py --exe ./ReelName.exe
python tests/benchmark.py --url http://127.0.0.1:8776 --failures failures.jsonl
```

每行的 `id` 标识样例，`filename` 为叶文件名，`expected` 只含可评分字段，`locators` 对应上游路径及原始用例位置。普通片名比较忽略大小写，将点、下划线和连续空格归一化。`titles` 表示允许的主片名候选，命中任一即算片名正确。其余字段按值及列表顺序比较。所有提供的字段都命中才算整条正确。未断言的字段不评分。上游对绝对集号、多季和剧名的约定并不完全相同。

## 贡献测试用例

欢迎通过 Fork 提交拉取请求。在 `tests/community/` 中添加独立的 `.jsonl` 文件。请提供自己编写的例子或可公开再分发的材料，在拉取请求中说明来源及适用许可。不要上传真实个人目录、账号、访问凭据、媒体、下载链接或受限数据集。

```json
{"id":"Example-001","filename":"Example.Show.S02E03-E05.1080p.mkv","expected":{"title":"Example Show","season":2,"episodes":[3,4,5]}}
```

`python tests/benchmark.py --check --data tests/community` 可检查贡献文件。社区用例与固定基准分开，维护者审查后才会合入。
