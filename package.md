# 映名 ReelName 1.3.2 · R283 公开版

Windows x64 / .NET 10，随包提供本地 CPU 推理环境。开放下载，供非商业使用。第三方组件按各自许可使用，见 `tools/win-x64/licenses`。本版默认使用本地片名索引，帮助区分数字片名、年份和季集，恢复别名、标点和分词。包内不含原始片名库或训练记录。在启动进程前设置环境变量 `REELNAME_TITLE_INDEXES=0` 可切换到 1.2.1 的无索引模式。

```powershell
dotnet add package ReelName --version 1.3.2 --source .
```

```csharp
using MediaNameTrainer.Standalone;
using var parser = new MediaNameParser();
var basic = parser.ParseFileName("Example.Show.S02E03-E05.1080p.mkv");
var date = parser.ParseFileNameDetailed("News.2025.12.14.1080p.mkv").AirDate;
var batch = parser.ParseFileNames([new MediaNameInput("07.mkv", "Green Lake/Season 02")]);
```

保留 `ParseFileNameWithAliases`。建议复用解析器实例，部署时完整保留 `MediaNameTrainer.Standalone` 子目录。详见 [使用说明](https://github.com/mdjs147/ReelName)。

本版使用 R283 的公开索引。仅从输入恢复拼写与标点，不包含通过分集标题反查剧名或补全未知片名后缀的参考表。与内部研究版的结果可能不同。

同一解析器会合并正在等候的单文件调用，每批至多 16 条，显式批量接口仍按 128 条分块。
