using System;
using System.IO;
using System.Text.Json.Nodes;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.PlottingServices;

namespace ShimmyBridge
{
    /// <summary>
    /// Plot a layout to PDF through AutoCAD's own plot engine (DWG To PDF.pc3).
    /// UNVERIFIED until the live suite has run. Failures are reported with the step where they happened.
    /// </summary>
    internal static partial class Handlers
    {
        private static JsonNode? PlotPdf(JsonObject p)
        {
            Ctx.At("validate plot request");
            string layoutName = ValidLayoutName(ReqStr(p, "layout"));
            string path = ValidFilePath(ReqStr(p, "path"), ".pdf", mustExist: false);
            string? dir = Path.GetDirectoryName(path);
            if (dir != null)
            {
                Ctx.At("create folder " + dir);
                Directory.CreateDirectory(dir);
            }

            return WithDb((doc, db, tr) =>
            {
                Ctx.At("find layout " + layoutName);
                Layout layout = FindLayout(db, tr, layoutName);

                Ctx.At("build plot settings");
                PlotSettings ps = new PlotSettings(layout.ModelType);
                ps.CopyFrom(layout);
                PlotSettingsValidator psv = PlotSettingsValidator.Current;
                psv.RefreshLists(ps);

                // The layout's own paper is used (set by acad_create_layout, e.g. 30x42). Nothing is forced here.
                // Landscape and 100% (1:1) are set explicitly, so the PDF is the sheet's real size.
                string media = layout.CanonicalMediaName ?? "";
                Ctx.At("set plotter DWG To PDF.pc3 with layout paper " + media);
                psv.SetPlotConfigurationName(ps, PdfPlotter, string.IsNullOrEmpty(media) ? null : media);
                psv.RefreshLists(ps);

                Ctx.At("set landscape rotation for " + media);
                psv.SetPlotPaperUnits(ps, PlotPaperUnit.Inches);
                psv.SetPlotRotation(ps, RotationFor(media, true));

                Ctx.At("set plot scale 1:1");
                psv.SetUseStandardScale(ps, true);
                psv.SetStdScaleType(ps, StdScaleType.StdScale1To1);
                psv.SetPlotType(ps, Autodesk.AutoCAD.DatabaseServices.PlotType.Layout);

                Ctx.At("validate plot info");
                var pi = new PlotInfo { Layout = layout.ObjectId, OverrideSettings = ps };
                var piv = new PlotInfoValidator();
                piv.Validate(pi);

                Ctx.At("begin publish engine for " + path);
                try
                {
                    using (PlotEngine pe = PlotFactory.CreatePublishEngine())
                    {
                        pe.BeginPlot(null, null);
                        pe.BeginDocument(pi, doc.Name, null, 1, true, path);
                        var ppi = new PlotPageInfo();
                        Ctx.At("begin page");
                        pe.BeginPage(ppi, pi, true, null);
                        Ctx.At("generate graphics");
                        pe.BeginGenerateGraphics(null);
                        pe.EndGenerateGraphics(null);
                        Ctx.At("end page");
                        pe.EndPage(null);
                        Ctx.At("end document");
                        pe.EndDocument(null);
                        pe.EndPlot(null);
                    }
                }
                catch (Exception ex)
                {
                    Log.Error("Plot", $"plot of layout '{layoutName}' to {path} failed at step '{Ctx.Step}'", ex);
                    throw new BridgeException("plot_failed",
                        $"Plot failed at step '{Ctx.Step}': {ex.Message}. Check {Log.LogPath}.");
                }

                Log.Info("Plot", $"plotted layout '{layoutName}' to {path}");
                return new JsonObject { ["path"] = path, ["layout"] = layoutName, ["exists"] = File.Exists(path) };
            });
        }
    }
}
