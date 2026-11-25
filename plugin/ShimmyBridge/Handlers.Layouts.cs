using System;
using System.Collections.Generic;
using System.Collections.Specialized;
using System.Globalization;
using System.Linq;
using System.Text.Json.Nodes;
using System.Text.RegularExpressions;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;
using Autodesk.AutoCAD.PlottingServices;

namespace ShimmyBridge
{
    /// <summary>
    /// Layouts (paper space): list, create with a paper size, make current, add viewports.
    /// Paper sizes are matched against the plotter's own media names. If a size is missing, the error lists what exists.
    /// UNVERIFIED in AutoCAD 2027 until the live suite has run.
    /// </summary>
    internal static partial class Handlers
    {
        private const string PdfPlotter = "DWG To PDF.pc3";
        private const string DefaultMedia = "ANSI_A_(8.50_x_11.00_Inches)";
        private const string PlotStyleSheet = "acad.ctb";   // colour-dependent style; change per company profile

        private static readonly Dictionary<string, (double W, double H)> NamedSheets =
            new Dictionary<string, (double W, double H)>(StringComparer.OrdinalIgnoreCase)
            {
                ["24x36"] = (24, 36),
                ["30x42"] = (30, 42),
                ["letter"] = (8.5, 11),
                ["tabloid"] = (11, 17),
            };

        private static JsonNode? ListLayouts() => WithDb((doc, db, tr) =>
        {
            Ctx.At("open layout dictionary");
            var dict = (DBDictionary)tr.GetObject(db.LayoutDictionaryId, OpenMode.ForRead);
            var arr = new JsonArray();
            foreach (DBDictionaryEntry entry in dict)
            {
                Ctx.At("read layout " + entry.Key);
                var layout = (Layout)tr.GetObject(entry.Value, OpenMode.ForRead);
                arr.Add(LayoutJson(layout));
            }
            return new JsonObject
            {
                ["layouts"] = arr,
                ["count"] = arr.Count,
                ["current"] = LayoutManager.Current.CurrentLayout,
            };
        });

        private static JsonNode? CreateLayout(JsonObject p)
        {
            Ctx.At("validate layout request");
            string name = ValidLayoutName(ReqStr(p, "name"));
            string paper = (OptStr(p, "paper") ?? "24x36").Trim().ToLowerInvariant();
            bool landscape = OptBool(p, "landscape") ?? true;
            bool makeCurrent = OptBool(p, "make_current") ?? true;

            double w, h;
            if (paper == "custom")
            {
                w = ReqPositive(p, "width_in", 120);
                h = ReqPositive(p, "height_in", 120);
            }
            else if (NamedSheets.TryGetValue(paper, out var dims))
            {
                (w, h) = dims;
            }
            else
            {
                throw Bad("'paper' must be 24x36, 30x42, letter, tabloid or custom.");
            }
            if (landscape && h > w) (w, h) = (h, w);
            if (!landscape && w > h) (w, h) = (h, w);

            bool created = false;
            try
            {
                return WithDb((doc, db, tr) =>
                {
                    Ctx.At("check layout name");
                    var dict = (DBDictionary)tr.GetObject(db.LayoutDictionaryId, OpenMode.ForRead);
                    if (dict.Contains(name)) throw new BridgeException("already_exists", $"Layout '{name}' already exists.");

                    Ctx.At("create layout object");
                    ObjectId newId = LayoutManager.Current.CreateLayout(name);
                    created = true;
                    var layout = (Layout)tr.GetObject(newId, OpenMode.ForWrite);

                    Ctx.At("read plotter media list");
                    PlotSettings ps = new PlotSettings(layout.ModelType);
                    ps.CopyFrom(layout);
                    PlotSettingsValidator psv = PlotSettingsValidator.Current;
                    StringCollection devices = psv.GetPlotDeviceList();
                    if (!devices.Contains(PdfPlotter))
                    {
                        throw new BridgeException("plotter_missing",
                            $"Plotter '{PdfPlotter}' is not installed. Installed: {string.Join(", ", devices.Cast<string>().Take(12))}");
                    }
                    // Set the device with a known-good default media first; the real size is set below.
                    psv.SetPlotConfigurationName(ps, PdfPlotter, DefaultMedia);
                    psv.RefreshLists(ps);
                    StringCollection media = psv.GetCanonicalMediaNameList(ps);
                    var candidates = MediaCandidates(media, w, h);
                    if (candidates.Count == 0)
                    {
                        string available = string.Join(" | ", media.Cast<object>().Take(25).Select(o => o?.ToString()));
                        throw new BridgeException("paper_not_found",
                            $"No plotter paper {w:0.##} x {h:0.##} in is listed for {PdfPlotter}. Available (first 25): {available}");
                    }

                    // Try each matching paper name in turn. Record every rejection, so one run shows what works.
                    var attempts = new List<string>();
                    string? match = null;
                    foreach (string candidate in candidates)
                    {
                        // Each setting is its own step, so one run names the exact call AutoCAD refuses.
                        // All steps run even after a failure, so the whole picture comes back at once.
                        var stepErrors = new List<string>();
                        void Step(string label, Action act)
                        {
                            Ctx.At(label + " (" + candidate + ")");
                            try
                            {
                                act();
                            }
                            catch (Exception ex)
                            {
                                stepErrors.Add($"{label}: {ex.Message}");
                                Log.Warn("Layouts", $"paper '{candidate}' step '{label}' rejected: {ex.Message}");
                            }
                        }

                        Step("set plotter and media", () => psv.SetPlotConfigurationName(ps, PdfPlotter, candidate));
                        Step("set paper units", () => psv.SetPlotPaperUnits(ps, PlotPaperUnit.Inches));
                        Step("set rotation", () => psv.SetPlotRotation(ps, RotationFor(candidate, landscape)));
                        Step("set plot type", () => psv.SetPlotType(ps, Autodesk.AutoCAD.DatabaseServices.PlotType.Layout));
                        Step("set standard scale", () => psv.SetUseStandardScale(ps, true));
                        // 1:1, so the sheet prints at its real size (42 x 30 in for 30x42). Scale-to-fit changed the size.
                        Step("set plot scale 1:1", () => psv.SetStdScaleType(ps, StdScaleType.StdScale1To1));
                        // Standard practice: colour-dependent plot style table (acad.ctb) on every sheet.
                        Step("set plot style acad.ctb", () => psv.SetCurrentStyleSheet(ps, PlotStyleSheet));
                        // Centring is optional here: AutoCAD refuses it with scale-to-fit, and viewports position the drawing anyway.
                        try
                        {
                            Ctx.At("set centred (optional) (" + candidate + ")");
                            psv.SetPlotCentered(ps, true);
                        }
                        catch (Exception ex)
                        {
                            Log.Warn("Layouts", $"paper '{candidate}': centring not applied (optional): {ex.Message}");
                        }
                        Step("refresh lists", () => psv.RefreshLists(ps));
                        Step("copy settings to layout", () => layout.CopyFrom(ps));

                        if (stepErrors.Count == 0)
                        {
                            match = candidate;
                            break;
                        }
                        attempts.Add($"{candidate} [{string.Join("; ", stepErrors)}]");
                    }
                    if (match == null)
                    {
                        throw new BridgeException("paper_not_accepted",
                            $"No matching paper was accepted by {PdfPlotter}. Tried: {string.Join(" ; ", attempts)}");
                    }
                    Ctx.At("paper accepted " + match);

                    if (makeCurrent)
                    {
                        Ctx.At("make layout current");
                        LayoutManager.Current.CurrentLayout = name;
                    }
                    Log.Info("Layouts", $"created layout '{name}' on {match}");
                    return LayoutJson(layout);
                });
            }
            catch (Exception ex)
            {
                // Capture the step before cleanup changes it, so the error names the real failure.
                string failedStep = Ctx.Step;
                Log.Error("Layouts", $"create layout '{name}' failed at step '{failedStep}': {ex.Message}", ex);
                if (created)
                {
                    // Undo a half-made layout so a retry starts clean.
                    try
                    {
                        Ctx.At("cleanup half-made layout " + name);
                        LayoutManager.Current.DeleteLayout(name);
                        Log.Warn("Layouts", $"deleted half-made layout '{name}' after failure");
                    }
                    catch (Exception cleanup)
                    {
                        Log.Error("Layouts", $"could not delete half-made layout '{name}'", cleanup);
                    }
                }
                if (ex is BridgeException) throw;
                throw new BridgeException("layout_failed",
                    $"Creating layout '{name}' failed at step '{failedStep}': {ex.Message}");
            }
        }

        private static JsonNode? SetCurrentLayout(JsonObject p)
        {
            string name = ValidLayoutName(ReqStr(p, "name"));
            return WithDb((doc, db, tr) =>
            {
                Ctx.At("find layout " + name);
                Layout layout = FindLayout(db, tr, name);
                Ctx.At("set current layout");
                LayoutManager.Current.CurrentLayout = name;
                return LayoutJson(layout);
            });
        }

        private static JsonNode? AddViewport(JsonObject p)
        {
            Ctx.At("validate viewport request");
            string layoutName = ValidLayoutName(ReqStr(p, "layout"));
            Point3d center = ReqPoint(p, "center_in");
            double width = ReqPositive(p, "width_in", 120);
            double height = ReqPositive(p, "height_in", 120);
            double scaleFactor = ReqPositive(p, "scale_factor", 100000);   // drawing units per paper inch, e.g. 48 = 1/4" = 1'
            Point3d modelCenter = ReqPoint(p, "model_center");

            return WithDb((doc, db, tr) =>
            {
                Ctx.At("find layout " + layoutName);
                Layout layout = FindLayout(db, tr, layoutName);
                Ctx.At("open paper space for write");
                var psp = (BlockTableRecord)tr.GetObject(layout.BlockTableRecordId, OpenMode.ForWrite);

                Ctx.At("create viewport");
                var vp = new Viewport
                {
                    CenterPoint = new Point3d(center.X, center.Y, 0),
                    Width = width,
                    Height = height,
                };
                psp.AppendEntity(vp);
                tr.AddNewlyCreatedDBObject(vp, true);

                Ctx.At("set viewport view and scale 1:" + scaleFactor.ToString("0.###"));
                vp.ViewCenter = new Point2d(modelCenter.X, modelCenter.Y);
                vp.ViewHeight = height * scaleFactor;
                vp.CustomScale = 1.0 / scaleFactor;
                vp.On = true;

                Log.Info("Layouts", $"viewport on '{layoutName}' at {center.X},{center.Y} size {width}x{height} scale 1:{scaleFactor}");
                return new JsonObject
                {
                    ["handle"] = vp.Handle.ToString(),
                    ["layout"] = layoutName,
                    ["scale_factor"] = scaleFactor,
                };
            });
        }

        private static JsonObject LayoutJson(Layout layout) => new JsonObject
        {
            ["name"] = layout.LayoutName,
            ["tab_order"] = layout.TabOrder,
            ["is_model"] = layout.ModelType,
            ["handle"] = layout.Handle.ToString(),
        };

        private static Layout FindLayout(Database db, Transaction tr, string name)
        {
            var dict = (DBDictionary)tr.GetObject(db.LayoutDictionaryId, OpenMode.ForRead);
            if (!dict.Contains(name)) throw new BridgeException("not_found", $"Layout '{name}' does not exist.");
            return (Layout)tr.GetObject(dict.GetAt(name), OpenMode.ForRead);
        }

        /// <summary>
        /// Plot rotation that makes the paper come out landscape (or portrait), from the media's own size.
        /// A media named "30.00_x_42.00" is portrait as it stands; "42.00_x_30.00" is landscape. If the name has no
        /// size in it, the old rule is used (landscape = 90 degrees).
        /// </summary>
        internal static PlotRotation RotationFor(string? media, bool landscape)
        {
            var m = Regex.Match(media ?? "", @"(\d+(?:\.\d+)?)_x_(\d+(?:\.\d+)?)", RegexOptions.IgnoreCase);
            if (!m.Success)
            {
                return landscape ? PlotRotation.Degrees090 : PlotRotation.Degrees000;
            }
            double a = double.Parse(m.Groups[1].Value, CultureInfo.InvariantCulture);
            double b = double.Parse(m.Groups[2].Value, CultureInfo.InvariantCulture);
            bool nativeLandscape = a > b;
            return nativeLandscape == landscape ? PlotRotation.Degrees000 : PlotRotation.Degrees090;
        }

        /// <summary>Finds a plotter media name whose size matches w x h inches, in either orientation.</summary>
        private static string? FindMedia(StringCollection media, double w, double h)
        {
            string a = $"{w:0.00}_x_{h:0.00}";
            string b = $"{h:0.00}_x_{w:0.00}";
            foreach (object? item in media)
            {
                string name = item?.ToString() ?? "";
                if (name.Length > 0 && (name.Contains(a) || name.Contains(b))) return name;
            }
            return null;
        }

        /// <summary>All plotter media names whose size matches w x h inches, in either orientation, in plotter order.</summary>
        private static List<string> MediaCandidates(StringCollection media, double w, double h)
        {
            string a = $"{w:0.00}_x_{h:0.00}";
            string b = $"{h:0.00}_x_{w:0.00}";
            var list = new List<string>();
            foreach (object? item in media)
            {
                string name = item?.ToString() ?? "";
                if (name.Length > 0 && (name.Contains(a) || name.Contains(b))) list.Add(name);
            }
            return list;
        }

        private static string ValidLayoutName(string name)
        {
            if (string.IsNullOrWhiteSpace(name) || name.Length > 255)
            {
                throw Bad("Layout name must be 1 to 255 characters.");
            }
            if (name.IndexOfAny(new[] { '<', '>', '/', '\\', '"', ':', ';', '?', '*', '|', '=', '`' }) >= 0)
            {
                throw Bad("Layout name contains a character AutoCAD does not allow.");
            }
            return name;
        }
    }
}
