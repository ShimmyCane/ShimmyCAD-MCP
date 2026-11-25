using System;
using System.Collections.Concurrent;
using System.Diagnostics;
using System.IO;
using System.Net;
using System.Net.Sockets;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using System.Threading;
using System.Threading.Tasks;
using AcApp = Autodesk.AutoCAD.ApplicationServices.Core.Application;

namespace ShimmyBridge
{
    /// <summary>
    /// Local JSON-lines server. Listens on 127.0.0.1 only, on a random port, with a random token per run.
    /// Requests are queued and executed on AutoCAD's main thread from the Idle event, because the AutoCAD API
    /// must not be called from other threads.
    /// Wire format (one JSON object per line, UTF-8):
    ///   request:  {"id":"1","token":"...","method":"ping","params":{}}
    ///   response: {"id":"1","ok":true,"result":{...}}
    ///   error:    {"id":"1","ok":false,"error":{"code":"...","message":"...","module":"...","step":"..."}}
    /// </summary>
    internal sealed class BridgeServer
    {
        private const string Module = "Bridge";
        public const int ProtocolVersion = 1;
        private const int MaxLineChars = 1 << 20; // 1 MiB per request
        private const int MaxParamLogChars = 300;
        private static readonly TimeSpan RequestTimeout = TimeSpan.FromSeconds(60);

        private readonly ConcurrentQueue<Job> _queue = new ConcurrentQueue<Job>();
        private readonly object _gate = new object();
        private TcpListener? _listener;
        private CancellationTokenSource? _cts;
        private string _token = "";

        public bool IsRunning => _listener != null;
        public int Port { get; private set; }

        /// <summary>Connection info (port, token) for the MCP server. Lives in the user's profile.</summary>
        public string InfoPath { get; } = Path.Combine(
            Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
            "ShimmyACAD2027", "bridge.json");

        public void Start()
        {
            lock (_gate)
            {
                if (IsRunning)
                {
                    Log.Info(Module, $"already running on port {Port}");
                    return;
                }

                try
                {
                    _token = Convert.ToHexString(RandomNumberGenerator.GetBytes(32));
                    var listener = new TcpListener(IPAddress.Loopback, 0);
                    listener.Start();
                    _listener = listener;
                    Port = ((IPEndPoint)listener.LocalEndpoint).Port;
                    _cts = new CancellationTokenSource();

                    WriteInfoFile();
                    AcApp.Idle += OnIdle;
                    var ct = _cts.Token;
                    _ = Task.Run(() => AcceptLoopAsync(listener, ct));
                    Log.Info(Module, $"listening on 127.0.0.1:{Port}; connection info at {InfoPath}");
                }
                catch (Exception ex)
                {
                    Log.Error(Module, "failed to start the listener", ex);
                    throw;
                }
            }
        }

        public void Stop()
        {
            lock (_gate)
            {
                if (!IsRunning)
                {
                    Log.Info(Module, "stop requested but not running");
                    return;
                }

                AcApp.Idle -= OnIdle;
                _cts?.Cancel();
                try { _listener?.Stop(); }
                catch (Exception ex) { Log.Warn(Module, "listener stop raised an error", ex); }
                _listener = null;
                _cts = null;
                Port = 0;
                _token = "";

                int stranded = 0;
                while (_queue.TryDequeue(out Job? job))
                {
                    stranded++;
                    job.Tcs.TrySetResult(new Outcome(null, "bridge_stopped", "The bridge was stopped.", Module, "stop"));
                }
                if (stranded > 0) Log.Warn(Module, $"{stranded} queued request(s) cancelled by stop");

                try
                {
                    if (File.Exists(InfoPath)) File.Delete(InfoPath);
                }
                catch (IOException ex)
                {
                    Log.Warn(Module, $"could not delete {InfoPath}; token is dead anyway", ex);
                }
                Log.Info(Module, "stopped");
            }
        }

        private void WriteInfoFile()
        {
            string? dir = Path.GetDirectoryName(InfoPath);
            if (dir != null) Directory.CreateDirectory(dir);

            var info = new JsonObject
            {
                ["protocol"] = ProtocolVersion,
                ["port"] = Port,
                ["token"] = _token,
                ["pid"] = Environment.ProcessId,
                ["started_utc"] = DateTime.UtcNow.ToString("o"),
            };
            File.WriteAllText(InfoPath, info.ToJsonString());
            Log.Debug(Module, $"wrote connection info (token not logged) to {InfoPath}");
        }

        private async Task AcceptLoopAsync(TcpListener listener, CancellationToken ct)
        {
            Log.Debug(Module, "accept loop started");
            while (!ct.IsCancellationRequested)
            {
                TcpClient client;
                try
                {
                    client = await listener.AcceptTcpClientAsync(ct).ConfigureAwait(false);
                }
                catch (OperationCanceledException)
                {
                    break;
                }
                catch (Exception ex)
                {
                    if (ct.IsCancellationRequested) break;
                    Log.Warn(Module, "accept failed; retrying in 250 ms", ex);
                    await Task.Delay(250, ct).ConfigureAwait(false);
                    continue;
                }

                Log.Debug(Module, $"client connected from {client.Client.RemoteEndPoint}");
                _ = Task.Run(() => HandleClientAsync(client, ct));
            }
            Log.Debug(Module, "accept loop ended");
        }

        private async Task HandleClientAsync(TcpClient client, CancellationToken ct)
        {
            try
            {
                using (client)
                using (NetworkStream stream = client.GetStream())
                using (var reader = new StreamReader(stream, new UTF8Encoding(false), false, 4096, leaveOpen: true))
                using (var writer = new StreamWriter(stream, new UTF8Encoding(false), 4096, leaveOpen: true)
                       { AutoFlush = true, NewLine = "\n" })
                {
                    while (!ct.IsCancellationRequested)
                    {
                        string? line = await reader.ReadLineAsync().ConfigureAwait(false);
                        if (line == null) break;

                        string response = line.Length > MaxLineChars
                            ? ErrorLine(null, "bad_request", "Request is too large.", Module, "size check")
                            : await ProcessLineAsync(line).ConfigureAwait(false);

                        await writer.WriteLineAsync(response).ConfigureAwait(false);
                    }
                }
            }
            catch (Exception ex)
            {
                Log.Warn(Module, "client connection ended with an error", ex);
            }
        }

        private async Task<string> ProcessLineAsync(string line)
        {
            JsonObject? req;
            try
            {
                req = JsonNode.Parse(line) as JsonObject;
            }
            catch (JsonException ex)
            {
                Log.Warn(Module, "request is not valid JSON", ex);
                return ErrorLine(null, "bad_request", "Request is not valid JSON.", Module, "parse");
            }

            if (req == null)
            {
                Log.Warn(Module, "request is not a JSON object");
                return ErrorLine(null, "bad_request", "Request must be a JSON object.", Module, "parse");
            }

            string? id = Str(req["id"]);

            // Constant-time token check. The token itself is never logged.
            byte[] given = Encoding.UTF8.GetBytes(Str(req["token"]) ?? "");
            byte[] expected = Encoding.UTF8.GetBytes(_token);
            if (given.Length != expected.Length || !CryptographicOperations.FixedTimeEquals(given, expected))
            {
                Log.Warn(Module, $"rejected request id={id}: token missing or wrong");
                return ErrorLine(id, "bad_token", "Token missing or wrong.", Module, "auth");
            }

            string method = Str(req["method"]) ?? "";
            JsonObject parameters = req["params"] as JsonObject ?? new JsonObject();
            string paramText = parameters.ToJsonString();
            if (paramText.Length > MaxParamLogChars) paramText = paramText.Substring(0, MaxParamLogChars) + "...";
            Log.Debug(Module, $"request id={id} method={method} params={paramText}");

            var job = new Job(method, parameters, id);
            _queue.Enqueue(job);

            Task finished = await Task.WhenAny(job.Tcs.Task, Task.Delay(RequestTimeout)).ConfigureAwait(false);
            if (finished != job.Tcs.Task)
            {
                Log.Error(Module, $"request id={id} method={method} timed out after {RequestTimeout.TotalSeconds:0} s; AutoCAD idle loop may be blocked by a dialog");
                return ErrorLine(id, "timeout", "AutoCAD did not respond in time. Check for an open dialog.", Module, "wait for AutoCAD idle");
            }

            Outcome outcome = await job.Tcs.Task.ConfigureAwait(false);
            if (outcome.ErrorCode != null)
            {
                Log.Warn(Module, $"request id={id} method={method} failed: [{outcome.ErrorCode}] at {outcome.Module}/{outcome.Step}: {outcome.ErrorMessage}");
                return ErrorLine(id, outcome.ErrorCode, outcome.ErrorMessage ?? "Error.",
                    outcome.Module ?? Module, outcome.Step ?? "unknown");
            }

            Log.Debug(Module, $"request id={id} method={method} ok in {job.Elapsed.TotalMilliseconds:0} ms");
            return new JsonObject
            {
                ["id"] = id,
                ["ok"] = true,
                ["result"] = outcome.Result,
            }.ToJsonString();
        }

        /// <summary>Runs queued requests on AutoCAD's main thread. Never lets an exception escape into AutoCAD.</summary>
        private void OnIdle(object? sender, EventArgs e)
        {
            // Limit work per idle tick so AutoCAD's UI stays responsive.
            int budget = 10;
            while (budget-- > 0 && _queue.TryDequeue(out Job? job))
            {
                Outcome outcome;
                var sw = Stopwatch.StartNew();
                try
                {
                    Ctx.Begin(Handlers.ModuleFor(job.Method), job.Method);
                    JsonNode? result = Handlers.Dispatch(job.Method, job.Params);
                    Ctx.End();
                    outcome = new Outcome(result, null, null, null, null);
                }
                catch (BridgeException bx)
                {
                    Log.Error(bx.Module, $"[{bx.Code}] {bx.Message} (method {job.Method}, step {bx.Step})");
                    outcome = new Outcome(null, bx.Code, bx.Message, bx.Module, bx.Step);
                }
                catch (Exception ex)
                {
                    Log.Error(Ctx.Module, $"unexpected error in method {job.Method} at step '{Ctx.Step}': {ex.Message}", ex);
                    outcome = new Outcome(null, "internal", ex.Message, Ctx.Module, Ctx.Step);
                }
                sw.Stop();
                job.Elapsed = sw.Elapsed;
                job.Tcs.TrySetResult(outcome);
            }
        }

        private static string ErrorLine(string? id, string code, string message, string module, string step) =>
            new JsonObject
            {
                ["id"] = id,
                ["ok"] = false,
                ["error"] = new JsonObject
                {
                    ["code"] = code,
                    ["message"] = message,
                    ["module"] = module,
                    ["step"] = step,
                },
            }.ToJsonString();

        private static string? Str(JsonNode? node) =>
            node is JsonValue v && v.TryGetValue(out string? s) ? s : null;

        private sealed class Job
        {
            public Job(string method, JsonObject parameters, string? id)
            {
                Method = method;
                Params = parameters;
                Id = id;
            }

            public string Method { get; }
            public JsonObject Params { get; }
            public string? Id { get; }
            public TimeSpan Elapsed { get; set; }
            public TaskCompletionSource<Outcome> Tcs { get; } =
                new TaskCompletionSource<Outcome>(TaskCreationOptions.RunContinuationsAsynchronously);
        }

        internal sealed record Outcome(
            JsonNode? Result,
            string? ErrorCode,
            string? ErrorMessage,
            string? Module,
            string? Step);
    }
}
