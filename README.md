# 映名 ReelName

映名根据文件名和可选的父目录解析片名、别名、季集和播出日期。支持 Windows、.NET 和 Linux 容器，可用 JSON Lines 或 HTTP 接入。无需显卡，推理离线运行。

[下载正式版](https://github.com/mdjs147/ReelName/releases/latest) · [公开测试集](tests/README.md) · [贡献测试用例](CONTRIBUTING.md) · [模型权重和计算图](MODEL.md)

本版开放下载，供非商业使用。第三方组件和上游测试资料沿用各自许可。欢迎提交拉取请求，由仓库所有者审查并决定是否合并。

## 选择 1.2.2（R169）附件

**Windows 独立程序、NuGet 和 Docker 均内置片名索引。** 首次启动会校验本地文件，无需另行下载片名库。1.2.2 沿用 R169 模型权重。

从 [GitHub Releases](https://github.com/mdjs147/ReelName/releases/tag/v1.2.2) 下载附件，使用 `SHA256SUMS.txt` 校验。

| 附件 | 用途 |
| --- | --- |
| `ReelName.1.2.2.nupkg` | Windows x64，.NET 10 本地 NuGet 源，保留旧接口 |
| `ReelName-1.2.2-win-x64.zip` | 独立 EXE，支持单条命令、JSON Lines 和 HTTP。不需要安装 Python 或 .NET |
| `ReelName-1.2.2-linux-amd64.docker.tar.gz` | Docker 离线镜像，使用本机 HTTP 或标准输入输出 |
| `ReelName-1.2.2.safetensors` | 4 个神经网络的原始权重，供研究和继续训练 |
| `ReelName-1.2.2-onnx.zip` | 4 个独立 ONNX 计算图、输入编码与组件说明 |

最后两种附件仅包含神经网络。[模型组件说明](MODEL.md)提供 Safetensors 和 ONNX 的加载示例。任何语言要取得完整结果，可调用独立程序、容器 HTTP 或 .NET 包。下面的命令在附件所在目录运行。

### Windows x64

将独立包完整解压，保留同级运行目录。JSON Lines 每行一个请求，每行返回一个结果。大量文件建议复用一个进程。

```powershell
.\ReelName.exe "Example.Show.S02E03-E05.1080p.mkv"
.\ReelName.exe --parent "Green Lake/Season 02" "07.mkv"
'{"filename":"News.2025.12.14.1080p.mkv"}' | .\ReelName.exe --jsonl
.\ReelName.exe --serve
```

.NET 10 项目可单独使用 `dotnet add package ReelName --version 1.2.2 --source .`。入口为 `MediaNameTrainer.Standalone.MediaNameParser`，可调用 `ParseFileName`、`ParseFileNameWithAliases`、`ParseFileNameDetailed` 和 `ParseFileNames`。

### Linux x86-64 / Docker

```sh
docker load -i ReelName-1.2.2-linux-amd64.docker.tar.gz
docker run --rm --read-only --network none reelname:1.2.2 'Example.Show.S02E03-E05.1080p.mkv'
docker run --rm --read-only -p 127.0.0.1:8776:8776 reelname:1.2.2
```

如需自行构建，将发布的 `ReelName.1.2.2.nupkg` 放在仓库根目录，在 Linux x86-64 上执行 `docker build -t reelname:1.2.2 .`。`python smoke.py` 检查本机已启动的服务。镜像构建过程需要网络，推理过程离线运行。

### HTTP 接口

仅在可信本机使用，服务没有身份认证。`GET /health` 检查就绪状态。`POST /parse` 使用 UTF-8 JSON，最大 1 MiB。批量请求格式为 `{"items":[{"filename":"07.mkv","parent":"Green Lake/Season 02"}]}`，每批 1 至 128 条，结果按原顺序放在 `results` 数组中。

```sh
curl -H 'Content-Type: application/json' -d '{"filename":"Example.Show.S02E03-E05.1080p.mkv"}' http://127.0.0.1:8776/parse
```

单条返回含 `title`、`season`、`episodes`、`aliases`、`airDate`、`part`、`absolute`、`special`、`seasons`、`seasonEpisodes` 的对象。上述示例的片名为 `Example Show`，季号为 2，集号为 `[3,4,5]`。未知的标量返回 `null`，未知的列表返回 `[]`，跨季配对使用 `[季号,集号]`。

## 片名索引与兼容模式

解析器使用输入中的片名和年份查询本地索引，帮助判断数字属于片名还是季集，并修复部分标点、大小写和分词。例如，`Mob Psycho 100 - 09 [1080p].mkv` 的片名保留 `100`，集号为 `9`。

索引由 [IMDb](https://developer.imdb.com/non-commercial-datasets/) 和 [AniDB](https://anidb.net/anime/titles) 的片名资料生成，使用指纹、年份、排序信息和格式修复指令。运行包不附原始片名库。索引仅用于解析输入，不能按编号浏览作品资料。

如需复现 [1.2.1](https://github.com/mdjs147/ReelName/releases/tag/v1.2.1) 的无索引行为，请在启动进程前设置环境变量 `REELNAME_TITLE_INDEXES=0`。Windows PowerShell 使用 `$env:REELNAME_TITLE_INDEXES='0'`，Docker 在镜像名前加 `-e REELNAME_TITLE_INDEXES=0`。.NET 在创建解析器前设置。恢复默认时将值改为 `1` 并重启。

## 准确率及使用范围

下表来自 Windows 独立程序，按每组标注字段全部命中计。各数据集分别统计。历史核心文件参与过选模，无法由此推断新片库的准确率。

| 回放范围 | 1.2.1 | 1.2.2 默认 | 逐条变化 |
| --- | ---: | ---: | --- |
| 历史核心文件 | 5,199 / 5,398（96.31%） | 5,297 / 5,398（98.13%） | 新增命中 101 条，失去 3 条 |
| Sonarr 可比用例 | 656 / 663 | 656 / 663 | 无变化 |
| 公开上游测试集 | 1,925 / 2,659 | 1,961 / 2,659 | 新增命中 37 条，失去 1 条 |

历史核心集中失去的 3 条均是双语片名的主次顺序变化，中文名仍保留在 `aliases` 中。关闭索引后，历史核心集和公开集共 8,057 个请求的输出与 1.2.1 一致。

公开集来自 9 个上游项目，可按[复测说明](tests/README.md)自行运行。仍有 698 条未通过，其中 `Anitomy-0209` 的数字副标题被截短。历史核心文件和原始训练记录未公开。
