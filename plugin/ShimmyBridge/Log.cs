using System;
using System.IO;
using System.Text;
using AcApp = Autodesk.AutoCAD.ApplicationServices.Core.Application;

namespace ShimmyBridge
{
    /// <summary>
    /// File and command-line logging. Verbose by default (DEBUG). Set SHIMMY_LOG_LEVEL=INFO to quieten.
    /// Every line carries the module name in [brackets] so you can see which part of the plugin spoke.
    /// Logging must never throw: a broken log must not break the bridge.
    /// </summary>
    internal enum LogLevel { Debug = 0, Info = 1, Warn = 2, Error = 3 }

    internal static class Log
    {
        private static readonly object Gate = new object();
        private const long MaxBytes = 5L * 1024 * 1024;

        public static LogLevel MinLevel { get; } = ReadLevel();

        public static string LogDir => Path.Combine(
            Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "ShimmyACAD2027", "logs");

        public static string LogPath => Path.Combine(LogDir, "bridge.log");

        private static LogLevel ReadLevel()
        {
            string? raw = Environment.GetEnvironmentVariable("SHIMMY_LOG_LEVEL");
            return Enum.TryParse(raw ?? "DEBUG", true, out LogLevel level) ? level : LogLevel.Debug;
        }

        public static void Debug(string module, string message) => Write(LogLevel.Debug, module, message, null, false);

        public static void Info(string module, string message) => Write(LogLevel.Info, module, message, null, true);

        public static void Warn(string module, string message, Exception? ex = null) =>
            Write(LogLevel.Warn, module, message, ex, true);

        public static void Error(string module, string message, Exception? ex = null) =>
            Write(LogLevel.Error, module, message, ex, true);

        private static void Write(LogLevel level, string module, string message, Exception? ex, bool echo)
        {
            if (level < MinLevel) return;
            try
            {
                var sb = new StringBuilder();
                sb.Append(DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss.fff"));
                sb.Append(' ').Append(level.ToString().ToUpperInvariant().PadRight(5));
                sb.Append(" [").Append(module).Append("] ").Append(message);
                if (ex != null)
                {
                    sb.AppendLine().Append("    ").Append(ex.GetType().FullName).Append(": ").Append(ex.Message);
                    sb.AppendLine().Append(ex.StackTrace);
                }
                string line = sb.ToString() + Environment.NewLine;

                lock (Gate)
                {
                    Directory.CreateDirectory(LogDir);
                    var fi = new FileInfo(LogPath);
                    if (fi.Exists && fi.Length > MaxBytes)
                    {
                        File.Move(LogPath, LogPath + ".1", true);
                    }
                    File.AppendAllText(LogPath, line, Encoding.UTF8);
                }

                if (echo) Echo(level, module, message);
            }
            catch (Exception)
            {
                // Swallowed on purpose: logging failures must not affect AutoCAD or the bridge.
            }
        }

        private static void Echo(LogLevel level, string module, string message)
        {
            try
            {
                AcApp.DocumentManager.MdiActiveDocument?.Editor?.WriteMessage(
                    $"\n[ShimmyBridge {level}] [{module}] {message}\n");
            }
            catch (Exception)
            {
                // No editor available (e.g. during startup). The file log still has the line.
            }
        }

        public static string[] Tail(int lines)
        {
            try
            {
                if (!File.Exists(LogPath)) return Array.Empty<string>();
                string[] all = File.ReadAllLines(LogPath);
                int skip = Math.Max(0, all.Length - Math.Max(0, lines));
                string[] tail = new string[all.Length - skip];
                Array.Copy(all, skip, tail, 0, tail.Length);
                return tail;
            }
            catch (Exception)
            {
                return Array.Empty<string>();
            }
        }
    }

    /// <summary>
    /// Where we are right now. Handlers set a step before each risky call, so an error can say
    /// "module X, method Y, step Z" instead of a bare AutoCAD message.
    /// </summary>
    internal static class Ctx
    {
        public static string Module { get; private set; } = "Bridge";
        public static string Method { get; private set; } = "-";
        public static string Step { get; private set; } = "idle";

        public static void Begin(string module, string method)
        {
            Module = module;
            Method = method;
            Step = "begin";
        }

        public static void At(string step)
        {
            Step = step;
            Log.Debug(Module, $"[{Method}] step: {step}");
        }

        public static void End()
        {
            Log.Debug(Module, $"[{Method}] end");
            Step = "idle";
        }
    }
}
