# 映名 ReelName 1.2.1 · R169 公开版

Windows x64 / .NET 10，随包提供本地 CPU 推理环境。开放下载，供非商业使用。第三方组件按各自许可使用，见 `tools/win-x64/licenses`。本版移除了外部片名库和相关索引，不包含原始训练记录。依赖片名库的数字片名、跨语言别名及拼写修复可能与研究版不同。

```powershell
dotnet add package ReelName --version 1.2.1 --source .
```

```csharp
using MediaNameTrainer.Standalone;
using var parser = new MediaNameParser();
var basic = parser.ParseFileName("Example.Show.S02E03-E05.1080p.mkv");
var date = parser.ParseFileNameDetailed("News.2025.12.14.1080p.mkv").AirDate;
var batch = parser.ParseFileNames([new MediaNameInput("07.mkv", "Green Lake/Season 02")]);
```

保留 `ParseFileNameWithAliases`。建议复用解析器实例，部署时完整保留 `MediaNameTrainer.Standalone` 子目录。详见 [使用说明](https://github.com/mdjs147/ReelName)。
