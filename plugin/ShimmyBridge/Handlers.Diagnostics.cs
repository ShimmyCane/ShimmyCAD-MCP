using System;
using System.Reflection;
using System.Text.Json.Nodes;
using AcApp = Autodesk.AutoCAD.ApplicationServices.Core.Application;

namespace ShimmyBridge
{
    /// <summary>
    /// Tells you where everything is: plugin file, log file, connection file, and the module map.
    /// Also returns the tail of the log so errors can be read without opening files.
    /// </summary>
    internal static partial class Handlers
    {
        /// <summary>Module map. Keep in step with the file list in README.md.</summary>
        private static readonly (string File, string Role)[] ModuleMap =
        {
            ("Plugin.cs", "AutoCAD entry point: loads, SHIMMYSTART / SHIMMYSTOP / SHIMMYSTATUS commands"),
            ("Log.cs", "Logging to file and command line; step context (Ctx) for error locations"),
            ("BridgeServer.cs", "Loopback TCP listener, token check, queue, runs requests on AutoCAD's idle loop"),
            ("Handlers.cs", "Dispatch, files (open/save/close), layers, lines, polylines, queries, shared helpers"),
            ("Handlers.Layouts.cs", "Layouts: list, create with paper size, set current, viewports"),
            ("Handlers.Markup.cs", "Markups: aligned dimensions, text labels, leaders with arrows"),
            ("Handlers.Geometry.cs", "Geometry export with coordinates, per-entity error trapping"),
            ("Handlers.Plot.cs", "PDF plot of a layout through AutoCAD's plot engine"),
            ("Handlers.Diagnostics.cs", "This report: module map, paths, versions, log tail"),
            ("server/shimmy_acad/server.py", "MCP tools (acad_*), logs each call with timing and errors"),
            ("server/shimmy_acad/bridge_client.py", "Talks to the plugin; surfaces module and step on errors"),
            ("server/shimmy_acad/policy.py", "Input checks and file-path rules, before AutoCAD sees anything"),
            ("server/shimmy_acad/sheet.py", "Renders a drawing's geometry and markups to an 8.5x11 PDF"),
            ("server/shimmy_acad/log.py", "Server logging setup (file + stderr for warnings)"),
        };

        private static JsonNode Diagnose(JsonObject p)
        {
            Ctx.At("read diagnostics arguments");
            int tailLines = Math.Clamp(OptInt(p, "log_lines") ?? 60, 0, 500);

            Ctx.At("read plugin assembly");
            var asm = typeof(Handlers).Assembly;

            Ctx.At("read documents");
            var docs = AcApp.DocumentManager;
            var activeName = docs.MdiActiveDocument?.Name;

            var modules = new JsonArray();
            foreach (var m in ModuleMap)
            {
                modules.Add(new JsonObject { ["file"] = m.File, ["role"] = m.Role });
            }

            var tail = new JsonArray();
            foreach (string line in Log.Tail(tailLines)) tail.Add(line);

            Ctx.At("read installed plotters");
            var plotters = new JsonArray();
            try
            {
                var devices = Autodesk.AutoCAD.DatabaseServices.PlotSettingsValidator.Current.GetPlotDeviceList();
                int shown = 0;
                foreach (object? d in devices)
                {
                    if (shown++ >= 15) break;
                    plotters.Add(d?.ToString() ?? "");
                }
            }
            catch (Exception ex)
            {
                Log.Warn("Diagnostics", "could not list plotters", ex);
                plotters.Add("error: " + ex.Message);
            }

            return new JsonObject
            {
                ["plugin_assembly"] = asm.GetName().Name,
                ["plugin_version"] = asm.GetName().Version?.ToString(),
                ["plugin_build"] = asm.GetCustomAttribute<AssemblyInformationalVersionAttribute>()?.InformationalVersion,
                ["plugin_file"] = asm.Location,
                ["plugin_base_dir"] = AppContext.BaseDirectory,
                ["acad_version"] = AcApp.Version.ToString(),
                ["open_documents"] = docs.Count,
                ["active_document"] = activeName,
                ["last_save_as_path"] = AcApp.DocumentManager.MdiActiveDocument is { } active ? BridgeSavePath(active) : null,
                ["log_file"] = Log.LogPath,
                ["log_min_level"] = Log.MinLevel.ToString(),
                ["connection_file"] = BridgeHost.Server.InfoPath,
                ["bridge_port"] = BridgeHost.Server.Port,
                ["bridge_running"] = BridgeHost.Server.IsRunning,
                ["modules"] = modules,
                ["plotters_sample"] = plotters,
                ["log_tail"] = tail,
            };
        }
    }
}
