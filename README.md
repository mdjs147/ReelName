# 映名 ReelName

映名根据文件名和可选的父目录解析片名、别名、季集和播出日期。支持 Windows、.NET 和 Linux 容器，可用 JSON Lines 或 HTTP 接入。无需显卡，推理离线运行。

[下载正式版](https://github.com/mdjs147/ReelName/releases/latest) · [公开测试集](tests/README.md) · [贡献测试用例](CONTRIBUTING.md) · [模型权重和计算图](MODEL.md)

本版开放下载，供非商业使用。第三方组件和上游测试资料沿用各自许可。欢迎提交拉取请求，由仓库所有者审查并决定是否合并。

## 选择 1.2.1（R169）附件

从 [GitHub Releases](https://github.com/mdjs147/ReelName/releases/tag/v1.2.1) 下载附件，使用 `SHA256SUMS.txt` 校验。

| 附件 | 用途 |
| --- | --- |
| `ReelName.1.2.1.nupkg` | Windows x64，.NET 10 本地 NuGet 源，保留旧接口 |
| `ReelName-1.2.1-win-x64.zip` | 独立 EXE，支持单条命令、JSON Lines 和 HTTP。不需要安装 Python 或 .NET |
| `ReelName-1.2.1-linux-amd64.docker.tar.gz` | Docker 离线镜像，使用本机 HTTP 或标准输入输出 |
| `ReelName-1.2.1.safetensors` | 4 个神经网络的原始权重，供研究和继续训练 |
| `ReelName-1.2.1-onnx.zip` | 4 个独立 ONNX 计算图、输入编码与组件说明 |

最后两种附件仅包含神经网络。[模型组件说明](MODEL.md)提供 Safetensors 和 ONNX 的加载示例。任何语言要取得完整结果，可调用独立程序、容器 HTTP 或 .NET 包。下面的命令在附件所在目录运行。

### Windows x64

将独立包完整解压，保留同级运行目录。JSON Lines 每行一个请求，每行返回一个结果。大量文件建议复用一个进程。

```powershell
.\ReelName.exe "Example.Show.S02E03-E05.1080p.mkv"
.\ReelName.exe --parent "Green Lake/Season 02" "07.mkv"
'{"filename":"News.2025.12.14.1080p.mkv"}' | .\ReelName.exe --jsonl
.\ReelName.exe --serve
```

.NET 10 项目可单独使用 `dotnet add package ReelName --version 1.2.1 --source .`。入口为 `MediaNameTrainer.Standalone.MediaNameParser`，可调用 `ParseFileName`、`ParseFileNameWithAliases`、`ParseFileNameDetailed` 和 `ParseFileNames`。

### Linux x86-64 / Docker

```sh
docker load -i ReelName-1.2.1-linux-amd64.docker.tar.gz
docker run --rm --read-only --network none reelname:1.2.1 'Example.Show.S02E03-E05.1080p.mkv'
docker run --rm --read-only -p 127.0.0.1:8776:8776 reelname:1.2.1
```

如需自行构建，将发布的 `ReelName.1.2.1.nupkg` 放在仓库根目录，在 Linux x86-64 上执行 `docker build -t reelname:1.2.1 .`。`python smoke.py` 检查本机已启动的服务。镜像构建过程需要网络，推理过程离线运行。

### HTTP 接口

仅在可信本机使用，服务没有身份认证。`GET /health` 检查就绪状态。`POST /parse` 使用 UTF-8 JSON，最大 1 MiB。批量请求格式为 `{"items":[{"filename":"07.mkv","parent":"Green Lake/Season 02"}]}`，每批 1 至 128 条，结果按原顺序放在 `results` 数组中。

```sh
curl -H 'Content-Type: application/json' -d '{"filename":"Example.Show.S02E03-E05.1080p.mkv"}' http://127.0.0.1:8776/parse
```

单条返回含 `title`、`season`、`episodes`、`aliases`、`airDate`、`part`、`absolute`、`special`、`seasons`、`seasonEpisodes` 的对象。上述示例的片名为 `Example Show`，季号为 2，集号为 `[3,4,5]`。未知的标量返回 `null`，未知的列表返回 `[]`，跨季配对使用 `[季号,集号]`。

## 准确率及使用范围

公开版移除了外部片名库及派生索引。年份、数字和片名标点歧义较大的文件可能受影响。下面的结果来自 1.2.1 Windows 独立程序，按各组标注字段全部命中计。各数据集分别统计。

| 回放范围 | 命中 | 说明 |
| --- | ---: | --- |
| 历史核心文件 | 5,199 / 5,398（96.31%） | 已参与选模，不代表新片库的实际表现 |
| Sonarr 可比用例 | 656 / 663 | 固定的共同评分口径 |
| 公开上游测试集 | 1,925 / 2,659 | 9 个项目的公开命名断言，使用本仓库脚本可复测 |

公开集只保留经过筛选的上游测试用例。历史核心文件、原始训练数据及外部片名库不随仓库公开。
