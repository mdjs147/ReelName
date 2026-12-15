# 映名 ReelName 1.3.2 · R283

从文件名和可选的父目录解析片名、别名、季集、分段和播出日期。支持 Windows 独立程序、.NET 10 和 Linux 容器。推理在本地 CPU 上完成。

本版开放下载，供非商业使用。第三方组件和测试资料沿用各自许可。公开索引利用指纹、数字特征及格式指令，根据输入恢复拼写和标点。运行包不含原始片名库、训练记录或盲测文件名。

[公开测试集](tests/README.md) · [贡献用例](CONTRIBUTING.md) · [下载 v1.3.2](https://github.com/mdjs147/ReelName/releases/tag/v1.3.2) · [网络组件](MODEL.md)

## 1.3.2 片名识别

- 原 866 条盲测数据已用于片名调优。按原评分规则，命中从 679 条提升到 866 条，修正 179 部电影和 8 部剧集，保留全部原命中。
- 另在 10,836 条补充回归样本中，命中从 9,472 条增至 10,157 条，原命中没有退化。
- 对照 1.3.1 逐项核对 37,366 条历史请求，每条比较 10 个字段，仅目标 187 条的主片名发生变化。Windows 正式包的公开集命中 2,584 / 2,659，未命中条目与 1.3.1 一致。

以上属于回归结果，不能用来估计新片库的准确率。完整运行包包含片名判断所需的本地索引和规则。单独的 ONNX、Safetensors 只提供神经网络。

## 单实例性能

| Windows x64 | 1.3.1 | 1.3.2 |
| --- | ---: | ---: |
| 预热后工作集 | 124.6 MiB | 106.9 MiB |
| 峰值工作集 | 253.2 MiB | 228.0 MiB |
| 启动到就绪 | 1.99 秒 | 2.08 秒 |
| 4 并发单文件吞吐 | 244.8 文件/秒 | 235.4 文件/秒 |

在 Ryzen 7 9800X3D 上交替运行两个版本，启动和 4 并发吞吐取 5 轮中位数。正式包与压测版本的推理代码和索引一致。压测期间后台负载波动明显，部分并发场景吞吐下降，整轮 CPU 时间增加约 3.7%。安装体积减小，压缩下载包增大。HTTP 仅建议在可信本机使用。

## 下载与使用

使用同一发行版的 `SHA256SUMS.txt` 校验下载文件。独立程序、NuGet 和 Docker 均可独立完成解析。

| 附件 | 用途 |
| --- | --- |
| `ReelName.1.3.2.nupkg` | Windows x64，.NET 10 本地 NuGet 源，保留旧接口 |
| `ReelName-1.3.2-win-x64.zip` | 独立 EXE，支持单条命令、JSON Lines 和 HTTP。不需要安装 Python 或 .NET |
| `ReelName-1.3.2-linux-amd64.docker.tar.gz` | Docker 离线镜像，使用本机 HTTP 或标准输入输出 |
| `ReelName-1.3.2.safetensors` | 5 个神经网络的原始权重，供研究和继续训练 |
| `ReelName-1.3.2-onnx.zip` | 5 个独立 ONNX 计算图、输入编码与组件说明 |
| `ReelName-1.3.2-tests.zip` | 2,659 条公开断言、来源、许可和复测脚本 |

Safetensors 和 ONNX 仅包含神经网络。[模型组件说明](MODEL.md)提供 Safetensors 和 ONNX 的加载示例。任何语言要取得完整结果，可调用独立程序、容器 HTTP 或 .NET 包。下面的命令在附件所在目录运行。

### Windows x64

将独立包完整解压，保留同级运行目录。JSON Lines 每行一个请求，每行返回一个结果。大量文件建议复用一个进程。

```powershell
.\ReelName.exe "Example.Show.S02E03-E05.1080p.mkv"
.\ReelName.exe --parent "Green Lake/Season 02" "07.mkv"
'{"filename":"News.2025.12.14.1080p.mkv"}' | .\ReelName.exe --jsonl
.\ReelName.exe --serve
```

.NET 10 项目可单独使用 `dotnet add package ReelName --version 1.3.2 --source .`。入口为 `MediaNameTrainer.Standalone.MediaNameParser`，可调用 `ParseFileName`、`ParseFileNameWithAliases`、`ParseFileNameDetailed` 和 `ParseFileNames`。

### Linux x86-64 / Docker

```sh
docker load -i ReelName-1.3.2-linux-amd64.docker.tar.gz
docker run --rm --read-only --network none reelname:1.3.2 'Example.Show.S02E03-E05.1080p.mkv'
docker run --rm --read-only -p 127.0.0.1:8776:8776 reelname:1.3.2
```

如需自行构建，将发布的 `ReelName.1.3.2.nupkg` 放在仓库根目录，在 Linux x86-64 上执行 `docker build -t reelname:1.3.2 .`。`python smoke.py` 检查本机已启动的服务。镜像构建过程需要网络，推理过程离线运行。

### HTTP 接口

仅在可信本机使用，服务没有身份认证。`GET /health` 检查就绪状态。`POST /parse` 使用 UTF-8 JSON，最大 1 MiB。批量请求格式为 `{"items":[{"filename":"07.mkv","parent":"Green Lake/Season 02"}]}`，每批 1 至 128 条，结果按原顺序放在 `results` 数组中。

```sh
curl -H 'Content-Type: application/json' -d '{"filename":"Example.Show.S02E03-E05.1080p.mkv"}' http://127.0.0.1:8776/parse
```

单条返回含 `title`、`season`、`episodes`、`aliases`、`airDate`、`part`、`absolute`、`special`、`seasons`、`seasonEpisodes` 的对象。上述示例的片名为 `Example Show`，季号为 2，集号为 `[3,4,5]`。未知的标量返回 `null`，未知的列表返回 `[]`，跨季配对使用 `[季号,集号]`。

## 识别范围

R283 新增分隔符网络，改善双语片名、含年份和数字的片名、副标题以及分段的识别。公开版不提供分集标题反查剧名或缺失片名后缀补全。对只给出分集标题的文件，建议传入真实父目录。

### Windows 回归测试

公开测试集仍有 75 条未命中。可通过[复测脚本](tests/README.md)查看逐项结果。

[IMDb](https://developer.imdb.com/non-commercial-datasets/) 和 [AniDB](https://anidb.net/anime/titles) 的片名资料用于生成索引。Information courtesy of IMDb (https://www.imdb.com).

### 兼容模式

启动进程前设置环境变量 `REELNAME_TITLE_INDEXES=0` 可复现 1.2.1 的无索引行为。本次复测 3,653 条关闭索引的输入，输出与 1.3.1 一致。恢复默认功能时删除该变量并重新启动进程。
