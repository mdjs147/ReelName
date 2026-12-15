# 映名 ReelName 1.3.1（R283）· Windows x64

本版开放下载，供非商业使用，默认启用本地片名索引，无需下载片名库。完整解压，保留 `runtime` 目录，不需要安装 Python 或 .NET。命令在解压目录运行。

```powershell
.\ReelName.exe "Example.Show.S02E03-E05.1080p.mkv"
.\ReelName.exe --parent "Green Lake/Season 02" "07.mkv"
'{"filename":"News.2025.12.14.1080p.mkv"}' | .\ReelName.exe --jsonl
.\ReelName.exe --serve
```

如需复现 1.2.1 的无索引行为，可在启动前设置 `$env:REELNAME_TITLE_INDEXES='0'`。删除该变量并重新启动即可恢复索引。

使用 UTF-8。`--jsonl` 从标准输入逐行读取 JSON，解析时复用一个进程。`--serve` 默认在 `127.0.0.1:8776` 运行本地服务，未启用身份认证，请勿暴露到公网。`GET /health` 查询状态。`POST /parse` 的内容类型为 `application/json`，请求体与 JSON Lines 的每行对象相同。请求大小不超过 1 MiB。

单条输入示例为 `{"filename":"07.mkv","parent":"Green Lake/Season 02"}`。`filename` 传原始文件名，`parent` 为可选的真实父目录。批量示例为 `{"items":[{"filename":"07.mkv"},{"filename":"08.mkv"}]}`，每批 1 至 128 个输入。

输出为 JSON。单条包含 `title`、`season`、`episodes`、`aliases`、`airDate`、`part`、`absolute`、`special`、`seasons`、`seasonEpisodes`，未知的可选值返回 `null` 或空数组。批量输出的 `results` 列表与输入顺序一致。详见 [接口和容器说明](https://github.com/mdjs147/ReelName)。许可、依赖及使用范围见 `runtime/licenses` 和 `runtime/model/release.json`。

本版使用 R283 的公开索引。仅从输入恢复拼写与标点，不包含通过分集标题反查剧名或补全未知片名后缀的参考表。与内部研究版的结果可能不同。

本地服务将正在等待的小请求合并为最多 16 个文件的推理批次。单个请求仍支持 128 个文件。队列满时返回 HTTP 503，请稍后重试。
