using System;
using System.Collections.Generic;
using System.Text.Json.Nodes;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;

namespace ShimmyBridge
{
    /// <summary>
    /// Text placed on a layout's paper space (a title, a date, a version log), not in model space.
    /// Markup tools write to model space only, so this is separate. UNVERIFIED in AutoCAD 2027 until a live run.
    /// </summary>
    internal static partial class Handlers
    {
        private const int MaxSheetItems = 50;

        private static JsonNode? AddSheetText(JsonObject p)
        {
            Ctx.At("validate sheet text");
            string layoutName = ValidLayoutName(ReqStr(p, "layout"));
            var items = p["items"] as JsonArray ?? throw Bad("'items' must be a list of {text, point, height_in}.");
            if (items.Count == 0 || items.Count > MaxSheetItems) throw Bad($"'items' must have 1 to {MaxSheetItems} entries.");

            var parsed = new List<(string text, Point3d at, double height)>();
            foreach (JsonNode? node in items)
            {
                var o = node as JsonObject ?? throw Bad("Each item must be an object with text, point and height_in.");
                string text = ValidMarkupText(ReqStr(o, "text"));
                Point3d at = ReqPoint(o, "point");
                double height = OptDouble(o, "height_in") ?? 0.25;
                if (height < MinTextHeight || height > MaxTextHeight) throw Bad($"'height_in' must be {MinTextHeight} to {MaxTextHeight}.");
                parsed.Add((text, at, height));
            }

            return WithDb((doc, db, tr) =>
            {
                Ctx.At("find layout " + layoutName);
                Layout layout = FindLayout(db, tr, layoutName);
                Ctx.At("open paper space of " + layoutName);
                var psp = (BlockTableRecord)tr.GetObject(layout.BlockTableRecordId, OpenMode.ForWrite);
                var handles = new JsonArray();
                foreach (var item in parsed)
                {
                    Ctx.At("create sheet text");
                    var t = new DBText { TextString = item.text, Position = item.at, Height = item.height };
                    psp.AppendEntity(t);
                    tr.AddNewlyCreatedDBObject(t, true);
                    handles.Add(t.Handle.ToString());
                }
                Log.Info("Layouts", $"added {parsed.Count} text item(s) to '{layoutName}'");
                return new JsonObject { ["layout"] = layoutName, ["handles"] = handles, ["count"] = handles.Count };
            });
        }
    }
}
