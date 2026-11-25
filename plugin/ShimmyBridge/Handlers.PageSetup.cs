using System.Text.Json.Nodes;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.PlottingServices;
using PlotType = Autodesk.AutoCAD.DatabaseServices.PlotType;

namespace ShimmyBridge
{
    /// <summary>
    /// Page setup of a layout: read it, or set "Center the plot" and the plot area type.
    /// Uses the same validator as the plot tool. UNVERIFIED in AutoCAD 2026 until a live run.
    /// </summary>
    internal static partial class Handlers
    {
        private static JsonNode? GetPageSetup(JsonObject p)
        {
            Ctx.At("validate page setup read");
            string name = ValidLayoutName(ReqStr(p, "layout"));
            return WithDb((doc, db, tr) =>
            {
                Ctx.At("find layout " + name);
                Layout lay = FindLayout(db, tr, name);
                return PageSetupJson(lay);
            });
        }

        private static JsonNode? SetPageSetup(JsonObject p)
        {
            Ctx.At("validate page setup change");
            string name = ValidLayoutName(ReqStr(p, "layout"));
            bool? centred = p["centred"] is JsonValue cv && cv.TryGetValue(out bool cb) ? cb : (bool?)null;
            string? plotType = OptStr(p, "plot_type");
            PlotType? type = plotType == null ? (PlotType?)null : MapPlotType(plotType);
            if (centred == null && type == null) throw Bad("Give 'centred' and/or 'plot_type'.");

            return WithDb((doc, db, tr) =>
            {
                Ctx.At("find layout " + name);
                Layout found = FindLayout(db, tr, name);
                Ctx.At("open layout for write " + name);
                var lay = (Layout)tr.GetObject(found.ObjectId, OpenMode.ForWrite);
                PlotSettingsValidator psv = PlotSettingsValidator.Current;
                if (centred.HasValue)
                {
                    Ctx.At("set centred");
                    psv.SetPlotCentered(lay, centred.Value);
                }
                if (type.HasValue)
                {
                    Ctx.At("set plot type");
                    psv.SetPlotType(lay, type.Value);
                }
                Ctx.At("refresh plot lists");
                psv.RefreshLists(lay);
                Log.Info("Layouts", $"page setup changed on '{name}'");
                return PageSetupJson(lay);
            });
        }

        private static PlotType MapPlotType(string value)
        {
            switch (value.Trim().ToLowerInvariant())
            {
                case "layout": return PlotType.Layout;
                case "extents": return PlotType.Extents;
                case "limits": return PlotType.Limits;
                case "display": return PlotType.Display;
                default: throw Bad("'plot_type' must be layout, extents, limits or display.");
            }
        }

        private static JsonObject PageSetupJson(Layout lay) => new JsonObject
        {
            ["layout"] = lay.LayoutName,
            ["centred"] = lay.PlotCentered,
            ["plot_type"] = lay.PlotType.ToString(),
            ["paper"] = lay.CanonicalMediaName,
            ["plotter"] = lay.PlotConfigurationName,
            ["rotation"] = lay.PlotRotation.ToString(),
        };
    }
}
