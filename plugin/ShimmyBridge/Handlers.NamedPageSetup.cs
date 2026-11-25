using System.Collections.Generic;
using System.Text.Json.Nodes;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.PlottingServices;
using PlotType = Autodesk.AutoCAD.DatabaseServices.PlotType;
using PlotRotation = Autodesk.AutoCAD.DatabaseServices.PlotRotation;
using StdScaleType = Autodesk.AutoCAD.DatabaseServices.StdScaleType;

namespace ShimmyBridge
{
    /// <summary>
    /// Named page setups: create one (plotter, paper, landscape, 1:1, layout area, centred) and apply it to layouts.
    /// Creating a setup does not change any layout until apply_page_setup runs. UNVERIFIED until a live run.
    /// </summary>
    internal static partial class Handlers
    {
        private const int MaxPageSetupName = 64;

        private static JsonNode? CreatePageSetup(JsonObject p)
        {
            Ctx.At("validate named page setup");
            string name = ReqStr(p, "name").Trim();
            if (name.Length == 0 || name.Length > MaxPageSetupName) throw Bad($"'name' must be 1 to {MaxPageSetupName} characters.");
            string plotter = OptStr(p, "plotter") ?? "DWG To PDF.pc3";
            string paper = OptStr(p, "paper") ?? "ARCH_E1_(30.00_x_42.00_Inches)";
            bool centred = p["centred"] is JsonValue cv && cv.TryGetValue(out bool cb) ? cb : true;

            return WithDb((doc, db, tr) =>
            {
                Ctx.At("open named page setups");
                var dict = (DBDictionary)tr.GetObject(db.PlotSettingsDictionaryId, OpenMode.ForWrite);
                if (dict.Contains(name)) throw new BridgeException("bad_request", $"A page setup named '{name}' already exists.");

                Ctx.At("create page setup " + name);
                var ps = new PlotSettings(false);
                ps.PlotSettingsName = name;
                ps.AddToPlotSettingsDictionary(db);
                tr.AddNewlyCreatedDBObject(ps, true);

                PlotSettingsValidator psv = PlotSettingsValidator.Current;
                Ctx.At("set plotter and paper");
                psv.SetPlotConfigurationName(ps, plotter, paper);
                psv.SetPlotRotation(ps, PlotRotation.Degrees090);
                psv.SetUseStandardScale(ps, true);
                psv.SetStdScaleType(ps, StdScaleType.StdScale1To1);
                psv.SetPlotType(ps, PlotType.Layout);
                if (centred)
                {
                    Ctx.At("set centred");
                    psv.SetPlotCentered(ps, true);
                }
                psv.RefreshLists(ps);
                Log.Info("Layouts", $"named page setup '{name}' created");
                return new JsonObject { ["name"] = name, ["plotter"] = plotter, ["paper"] = paper, ["centred"] = ps.PlotCentered, ["plot_type"] = ps.PlotType.ToString() };
            });
        }

        private static JsonNode? ApplyPageSetup(JsonObject p)
        {
            Ctx.At("validate apply page setup");
            string name = ReqStr(p, "name").Trim();
            var layouts = p["layouts"] as JsonArray ?? throw Bad("'layouts' must be a list of layout names.");
            if (layouts.Count == 0 || layouts.Count > 50) throw Bad("'layouts' must have 1 to 50 names.");
            var names = new List<string>();
            foreach (JsonNode? n in layouts) names.Add(ValidLayoutName(n?.ToString() ?? ""));

            return WithDb((doc, db, tr) =>
            {
                Ctx.At("open named page setups");
                var dict = (DBDictionary)tr.GetObject(db.PlotSettingsDictionaryId, OpenMode.ForRead);
                if (!dict.Contains(name)) throw new BridgeException("not_found", $"No page setup named '{name}'.");
                var source = (PlotSettings)tr.GetObject(dict.GetAt(name), OpenMode.ForRead);
                var done = new JsonArray();
                foreach (string layoutName in names)
                {
                    Ctx.At("find layout " + layoutName);
                    Layout found = FindLayout(db, tr, layoutName);
                    Ctx.At("apply to " + layoutName);
                    var lay = (Layout)tr.GetObject(found.ObjectId, OpenMode.ForWrite);
                    lay.CopyFrom(source);
                    PlotSettingsValidator.Current.RefreshLists(lay);
                    done.Add(layoutName);
                }
                Log.Info("Layouts", $"page setup '{name}' applied to {done.Count} layout(s)");
                return new JsonObject { ["name"] = name, ["applied_to"] = done };
            });
        }
    }
}
