# 映名 ReelName 1.3.1 · R283

从文件名和可选的父目录解析片名、别名、季集、分段和播出日期。支持 Windows 独立程序、.NET 10 和 Linux 容器。推理在本地 CPU 上完成。

本版开放下载，供非商业使用。第三方组件和测试资料沿用各自许可。公开索引利用指纹、数字特征及格式指令，根据输入恢复拼写和标点。运行包不含原始片名库、训练记录或盲测文件名。

[公开测试集](tests/README.md) · [贡献用例](CONTRIBUTING.md) · [下载 v1.3.1](https://github.com/mdjs147/ReelName/releases/tag/v1.3.1) · [网络组件](MODEL.md)

## 1.3.1 单实例性能

| Windows x64 | 1.3.0 → 1.3.1 |
| --- | ---: |
| 同样负载结束后的常驻工作集 | 543 → 133 MiB |
| 启动至健康检查通过 | 2.40 → 1.46 秒 |
| 4 并发单文件请求/秒 | 89 → 251 |
| 16 并发，384 次请求中的失败数 | 20 → 0 |

使用 Ryzen 7 9800X3D，启动取 3 次中位数，吞吐取 5 轮中位数。正式包与测量版本的推理代码和数据一致。按需读取索引会增加解压空间，并行计算会使用更多 CPU 核。性能随文件名和机器负载而变。

HTTP 服务可合并已经在等待的小请求。每个请求仍支持 1 至 128 个文件，队列满时可返回 HTTP 503，建议退避重试。HTTP 服务没有身份认证，请仅在可信本机使用。使用 .NET 时建议复用同一个解析器实例。

## 下载与使用

使用同一发行版的 `SHA256SUMS.txt` 校验下载文件。独立程序、NuGet 和 Docker 均可独立完成解析。

| 附件 | 用途 |
| --- | --- |
| `ReelName.1.3.1.nupkg` | Windows x64，.NET 10 本地 NuGet 源，保留旧接口 |
| `ReelName-1.3.1-win-x64.zip` | 独立 EXE，支持单条命令、JSON Lines 和 HTTP。不需要安装 Python 或 .NET |
| `ReelName-1.3.1-linux-amd64.docker.tar.gz` | Docker 离线镜像，使用本机 HTTP 或标准输入输出 |
| `ReelName-1.3.1.safetensors` | 5 个神经网络的原始权重，供研究和继续训练 |
| `ReelName-1.3.1-onnx.zip` | 5 个独立 ONNX 计算图、输入编码与组件说明 |
| `ReelName-1.3.1-tests.zip` | 2,659 条公开断言、来源、许可和复测脚本 |

Safetensors 和 ONNX 仅包含神经网络。[模型组件说明](MODEL.md)提供 Safetensors 和 ONNX 的加载示例。任何语言要取得完整结果，可调用独立程序、容器 HTTP 或 .NET 包。下面的命令在附件所在目录运行。

### Windows x64

将独立包完整解压，保留同级运行目录。JSON Lines 每行一个请求，每行返回一个结果。大量文件建议复用一个进程。

```powershell
.\ReelName.exe "Example.Show.S02E03-E05.1080p.mkv"
.\ReelName.exe --parent "Green Lake/Season 02" "07.mkv"
'{"filename":"News.2025.12.14.1080p.mkv"}' | .\ReelName.exe --jsonl
.\ReelName.exe --serve
```

.NET 10 项目可单独使用 `dotnet add package ReelName --version 1.3.1 --source .`。入口为 `MediaNameTrainer.Standalone.MediaNameParser`，可调用 `ParseFileName`、`ParseFileNameWithAliases`、`ParseFileNameDetailed` 和 `ParseFileNames`。

### Linux x86-64 / Docker

```sh
docker load -i ReelName-1.3.1-linux-amd64.docker.tar.gz
docker run --rm --read-only --network none reelname:1.3.1 'Example.Show.S02E03-E05.1080p.mkv'
docker run --rm --read-only -p 127.0.0.1:8776:8776 reelname:1.3.1
```

如需自行构建，将发布的 `ReelName.1.3.1.nupkg` 放在仓库根目录，在 Linux x86-64 上执行 `docker build -t reelname:1.3.1 .`。`python smoke.py` 检查本机已启动的服务。镜像构建过程需要网络，推理过程离线运行。

### HTTP 接口

仅在可信本机使用，服务没有身份认证。`GET /health` 检查就绪状态。`POST /parse` 使用 UTF-8 JSON，最大 1 MiB。批量请求格式为 `{"items":[{"filename":"07.mkv","parent":"Green Lake/Season 02"}]}`，每批 1 至 128 条，结果按原顺序放在 `results` 数组中。

```sh
curl -H 'Content-Type: application/json' -d '{"filename":"Example.Show.S02E03-E05.1080p.mkv"}' http://127.0.0.1:8776/parse
```

单条返回含 `title`、`season`、`episodes`、`aliases`、`airDate`、`part`、`absolute`、`special`、`seasons`、`seasonEpisodes` 的对象。上述示例的片名为 `Example Show`，季号为 2，集号为 `[3,4,5]`。未知的标量返回 `null`，未知的列表返回 `[]`，跨季配对使用 `[季号,集号]`。

## 识别范围

R283 新增分隔符网络，改善双语片名、含年份和数字的片名、副标题以及分段的识别。公开版不提供分集标题反查剧名或缺失片名后缀补全。对只给出分集标题的文件，建议传入真实父目录。

### Windows 配对回放

| 评测 | 1.3.0 | 1.3.1 | 退化 |
| --- | ---: | ---: | ---: |
| 公开测试集 | 2,584 / 2,659 | 2,584 / 2,659 | 0 |
| 历史核心集 | 5,308 / 5,398 | 5,308 / 5,398 | 0 |
| Sonarr 可比集 | 661 / 663 | 661 / 663 | 0 |

相对 1.3.0 的公开版，37,366 条原分组回放和相同输入的 16 并发混合回放都保持了全部 10 个输出字段。公开集有 75 条未命中，可通过[复测脚本](tests/README.md)查看。按各条全部标注字段命中计分，历史数据参与过开发。这些分数不能代表对新片库的准确率。另一次独立盲测覆盖 866 个作品，命中 679 条（78.41%），187 条未命中。

[IMDb](https://developer.imdb.com/non-commercial-datasets/) 和 [AniDB](https://anidb.net/anime/titles) 的片名资料用于生成索引。Information courtesy of IMDb (https://www.imdb.com).

### 兼容模式

启动进程前设置环境变量 `REELNAME_TITLE_INDEXES=0` 可复现 1.2.1 的无索引行为。本次复测 2,787 条关闭索引的输入，输出与 1.3.0 一致。恢复默认功能时删除该变量并重新启动进程。
