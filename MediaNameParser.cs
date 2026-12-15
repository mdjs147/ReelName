using System.ComponentModel;
using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Text;
using System.Text.Json;

namespace MediaNameTrainer.Standalone;

public sealed record MediaNameResult(string? Title, int? Season, IReadOnlyList<decimal> Episodes);

public sealed record MediaNameResultWithAliases(string? Title, int? Season, IReadOnlyList<decimal> Episodes,
    IReadOnlyList<string> Aliases);

public sealed record MediaNameInput(string Filename, string? Parent = null);
public sealed record SeasonEpisode(int Season, decimal Episode);

public sealed record MediaNameDetails(string? Title, int? Season, IReadOnlyList<decimal> Episodes,
    IReadOnlyList<string> Aliases, string? AirDate, int? Part, IReadOnlyList<decimal> Absolute,
    IReadOnlyList<decimal> Special, IReadOnlyList<int> Seasons, IReadOnlyList<SeasonEpisode> SeasonEpisodes);

/// <summary>Parses media names with the bundled standalone worker. Reuse an instance for multiple files.</summary>
public sealed class MediaNameParser : IDisposable
{
    private static readonly UTF8Encoding Utf8 = new(false, true);
    private static readonly TimeSpan WorkerTimeout = TimeSpan.FromSeconds(60);
    private readonly Lock _gate = new();
    private Process? _worker;
    private string? _lastError;
    private bool _disposed;

    public MediaNameParser()
    {
        if (!OperatingSystem.IsWindows() || RuntimeInformation.ProcessArchitecture != Architecture.X64)
            throw new PlatformNotSupportedException("The standalone worker requires a Windows x64 process.");
        StartWorker();
    }

    /// <param name="filename">Original filename, including its extension.</param>
    /// <param name="parent">Optional actual parent directory of this file.</param>
    public MediaNameResult ParseFileName(string filename, string? parent = null) =>
        One(filename, parent, DecodeResult);

    /// <summary>Includes the title variants recognized by the model.</summary>
    public MediaNameResultWithAliases ParseFileNameWithAliases(string filename, string? parent = null) =>
        One(filename, parent, DecodeWithAliases);

    /// <summary>Includes a date, part, absolute ordinals and explicit season/episode pairs when identified.</summary>
    public MediaNameDetails ParseFileNameDetailed(string filename, string? parent = null) =>
        One(filename, parent, DecodeDetails);

    // Synchronous callers can enqueue before taking the pipe lock. A lock owner
    // drains already waiting singles, never sleeps to fill a batch, and keeps
    // each caller's projection paired with its input. No additional worker.
    private sealed class Pending(MediaNameInput input, Func<JsonElement, object> decode)
    {
        public readonly MediaNameInput Input = input;
        public readonly Func<JsonElement, object> Decode = decode;
        public object? Result;
        public System.Runtime.ExceptionServices.ExceptionDispatchInfo? Failure;
    }

    private readonly System.Collections.Concurrent.ConcurrentQueue<Pending> _pending = new();

    private T One<T>(string filename, string? parent, Func<JsonElement, T> decode)
    {
        ArgumentNullException.ThrowIfNull(filename);
        var mine = new Pending(new MediaNameInput(filename, parent), row => decode(row)!);
        _pending.Enqueue(mine);
        lock (_gate)
        {
            while (mine.Result is null && mine.Failure is null)
            {
                var batch = new List<Pending>(16);
                while (batch.Count < 16 && _pending.TryDequeue(out var next))
                    batch.Add(next);
                SendSingles(batch);
            }
            mine.Failure?.Throw();
            return (T)mine.Result!;
        }
    }

    private void SendSingles(List<Pending> batch)
    {
        try
        {
            int index = 0;
            var replies = Request(batch.Select(p => p.Input).ToArray(), row => batch[index++].Decode(row));
            for (int i = 0; i < batch.Count; i++)
                batch[i].Result = replies[i];
        }
        catch (InvalidOperationException) when (!_disposed && batch.Count > 1)
        {
            // A rejected input must not fail unrelated callers. The original
            // Request path consumes the rejection before returning control.
            foreach (var call in batch) SendSingles([call]);
        }
        catch (Exception ex)
        {
            foreach (var call in batch)
                call.Failure = System.Runtime.ExceptionServices.ExceptionDispatchInfo.Capture(ex);
        }
    }


    /// <summary>Parses in bounded batches and preserves input order, including duplicates.</summary>
    public IReadOnlyList<MediaNameDetails> ParseFileNames(IEnumerable<MediaNameInput> inputs)
    {
        ArgumentNullException.ThrowIfNull(inputs);
        lock (_gate) ObjectDisposedException.ThrowIf(_disposed, this);
        var values = new List<MediaNameDetails>();
        foreach (var batch in inputs.Chunk(128))
        {
            if (batch.Any(item => item?.Filename is null))
                throw new ArgumentException("Each item must have a filename.", nameof(inputs));
            values.AddRange(Request(batch, DecodeDetails));
        }
        return values.AsReadOnly();
    }

    private T[] Request<T>(MediaNameInput[] items, Func<JsonElement, T> decode)
    {
        lock (_gate)
        {
            ObjectDisposedException.ThrowIf(_disposed, this);
            if (_worker is null || _worker.HasExited)
            {
                StopWorker(graceful: false);
                StartWorker();
            }

            var process = _worker!;
            string request = JsonSerializer.Serialize(new { items }, JsonSerializerOptions.Web);
            string? workerError = null;
            try
            {
                using var reply = Exchange(process, request);
                var root = reply.RootElement;
                if (!root.TryGetProperty("error", out var error))
                {
                    if (!root.TryGetProperty("results", out var rows) || rows.ValueKind != JsonValueKind.Array ||
                        rows.GetArrayLength() != items.Length)
                        throw new InvalidDataException("Expected one result per filename.");
                    return rows.EnumerateArray().Select(decode).ToArray();
                }
                if (error.ValueKind != JsonValueKind.String)
                    throw new InvalidDataException("The standalone worker sent an invalid error response.");
                workerError = error.GetString();
            }
            catch (Exception ex) when (IsWorkerFailure(ex))
            {
                throw ResetAfterFailure("The standalone worker could not complete the request", ex);
            }

            // An error reply still consumed exactly one request and leaves the pipe synchronized.
            throw new InvalidOperationException($"The standalone worker rejected this input: {workerError}");
        }
    }

    public void Dispose()
    {
        lock (_gate)
        {
            if (_disposed) return;
            _disposed = true;
            StopWorker(graceful: true);
        }
    }

    private void StartWorker()
    {
        string directory = Path.Combine(AppContext.BaseDirectory, "MediaNameTrainer.Standalone");
        string executable = Path.Combine(directory, "python", "python.exe");
        string script = Path.Combine(directory, "worker.py");
        if (!File.Exists(executable)) throw new FileNotFoundException("Missing bundled standalone Python worker.", executable);
        if (!File.Exists(script)) throw new FileNotFoundException("Missing bundled standalone inference script.", script);
        var start = new ProcessStartInfo(executable)
        {
            WorkingDirectory = directory,
            UseShellExecute = false,
            CreateNoWindow = true,
            RedirectStandardInput = true,
            RedirectStandardOutput = true,
            RedirectStandardError = true,
            StandardInputEncoding = Utf8,
            StandardOutputEncoding = Utf8,
            StandardErrorEncoding = Encoding.UTF8,
            ArgumentList = { "-I", "-B", "-u", "-X", "utf8", script }
        };
        try
        {
            var process = Process.Start(start) ?? throw new IOException("Process creation returned no worker.");
            _worker = process;
            Volatile.Write(ref _lastError, null);
            process.ErrorDataReceived += (_, e) =>
            {
                if (e.Data is { Length: > 0 } line && ReferenceEquals(Volatile.Read(ref _worker), process))
                    Volatile.Write(ref _lastError, line[..Math.Min(1024, line.Length)]);
            };
            process.BeginErrorReadLine();
            process.StandardInput.AutoFlush = true;
            using var hello = Exchange(process);
            if (!hello.RootElement.TryGetProperty("ready", out var ready) || ready.ValueKind != JsonValueKind.True)
                throw new InvalidDataException("The standalone worker did not send a ready response.");
        }
        catch (Exception ex) when (IsWorkerFailure(ex))
        {
            throw ResetAfterFailure("The bundled standalone worker failed to start", ex);
        }
    }

    private static JsonDocument Exchange(Process process, string? request = null)
    {
        // A synchronous caller owns the pipe. Other callers may already occupy thread-pool threads.
        using var deadline = new CancellationTokenSource(WorkerTimeout);
        using var interrupt = deadline.Token.Register(static state =>
        {
            // Closing the child releases both a blocked write and a blocked read.
            var child = (Process)state!;
            try { child.Kill(entireProcessTree: true); }
            catch (InvalidOperationException) { }
            catch (Win32Exception)
            {
                // A descendant can exit during tree traversal. Terminate the worker directly.
                try { child.Kill(); }
                catch (InvalidOperationException) { }
                catch (Win32Exception) { }
            }
        }, process);
        string? line;
        try
        {
            if (request is not null) process.StandardInput.WriteLine(request);
            line = process.StandardOutput.ReadLine();
        }
        catch (IOException ex) when (deadline.IsCancellationRequested)
        {
            throw new TimeoutException("The standalone worker timed out.", ex);
        }
        if (deadline.IsCancellationRequested) throw new TimeoutException("The standalone worker timed out.");
        if (line is null) throw new EndOfStreamException("The standalone worker closed its output.");
        var message = JsonDocument.Parse(line);
        if (message.RootElement.ValueKind == JsonValueKind.Object) return message;
        message.Dispose();
        throw new InvalidDataException("The standalone worker response must be a JSON object.");
    }

    private static MediaNameResult DecodeResult(JsonElement root)
    {
        if (!root.TryGetProperty("title", out var title) || title.ValueKind is not (JsonValueKind.String or JsonValueKind.Null))
            throw new InvalidDataException("The standalone worker sent an invalid title.");
        if (!root.TryGetProperty("season", out var season) || season.ValueKind is not (JsonValueKind.Number or JsonValueKind.Null))
            throw new InvalidDataException("The standalone worker sent an invalid season.");
        if (!root.TryGetProperty("episodes", out var episodes) || episodes.ValueKind != JsonValueKind.Array)
            throw new InvalidDataException("The standalone worker sent an invalid episode list.");

        int? seasonNumber = null;
        if (season.ValueKind == JsonValueKind.Number)
            seasonNumber = season.TryGetInt32(out int n) ? n : throw new InvalidDataException("Invalid standalone season number.");
        var values = new decimal[episodes.GetArrayLength()];
        int index = 0;
        foreach (var episode in episodes.EnumerateArray())
        {
            if (episode.ValueKind != JsonValueKind.Number || !episode.TryGetDecimal(out decimal number))
                throw new InvalidDataException("Invalid standalone episode number.");
            values[index++] = number;
        }
        return new MediaNameResult(title.GetString(), seasonNumber, Array.AsReadOnly(values));
    }

    private static MediaNameResultWithAliases DecodeWithAliases(JsonElement root)
    {
        var primary = DecodeResult(root);
        if (!root.TryGetProperty("aliases", out var names) || names.ValueKind != JsonValueKind.Array)
            throw new InvalidDataException("The standalone worker sent an invalid alias list.");
        var aliases = new string[names.GetArrayLength()];
        int index = 0;
        foreach (var alias in names.EnumerateArray())
        {
            if (alias.ValueKind != JsonValueKind.String || string.IsNullOrWhiteSpace(alias.GetString()))
                throw new InvalidDataException("The standalone worker sent an invalid alias.");
            aliases[index++] = alias.GetString()!;
        }
        return new(primary.Title, primary.Season, primary.Episodes, Array.AsReadOnly(aliases));
    }

    private static MediaNameDetails DecodeDetails(JsonElement root)
    {
        var basic = DecodeWithAliases(root);
        static IReadOnlyList<T> ListOf<T>(JsonElement root, string key, Func<JsonElement, T> read) =>
            root.TryGetProperty(key, out var json)
                ? Array.AsReadOnly(json.EnumerateArray().Select(read).ToArray())
                : Array.Empty<T>();
        static SeasonEpisode Pair(JsonElement element) =>
            element.GetArrayLength() == 2
                ? new(element[0].GetInt32(), element[1].GetDecimal())
                : throw new InvalidDataException("Expected a season/episode pair.");
        return new(basic.Title, basic.Season, basic.Episodes, basic.Aliases,
            root.TryGetProperty("airDate", out var date) ? date.GetString() : null,
            root.TryGetProperty("part", out var part) ? part.GetInt32() : null,
            ListOf(root, "absolute", x => x.GetDecimal()), ListOf(root, "special", x => x.GetDecimal()),
            ListOf(root, "seasons", x => x.GetInt32()), ListOf(root, "seasonEpisodes", Pair));
    }

    private static bool IsWorkerFailure(Exception ex) =>
        ex is IOException or InvalidDataException or TimeoutException or JsonException or InvalidOperationException
            or Win32Exception or DecoderFallbackException or FormatException;

    private IOException ResetAfterFailure(string message, Exception cause)
    {
        string exit = _worker is { HasExited: true } ended ? $" (exit code {ended.ExitCode})" : "";
        string? error = Volatile.Read(ref _lastError);
        StopWorker(graceful: false);
        return new IOException($"{message}{exit}. {error ?? cause.Message}", cause);
    }

    private void StopWorker(bool graceful)
    {
        var process = _worker;
        _worker = null;
        if (process is null) return;
        using (process)
        {
            if (process.HasExited) return;
            if (graceful)
            {
                try { process.StandardInput.Close(); }
                catch (IOException) { }
                if (process.WaitForExit(1000)) return;
            }
            try { process.Kill(entireProcessTree: true); }
            catch (Exception ex) when ((ex is InvalidOperationException or Win32Exception) && process.HasExited) { return; }
            process.WaitForExit(2000);
        }
    }
}
