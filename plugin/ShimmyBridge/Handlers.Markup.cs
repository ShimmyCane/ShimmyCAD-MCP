using System;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;
using System.Text.Json.Nodes;

namespace ShimmyBridge
{
    /// <summary>
    /// Markups drawn on top of the linework: aligned dimensions (measured by AutoCAD), text labels, leaders with arrows.
    /// Default colour red (1) and layer "0" so they stand out. Each markup is traced by step for diagnostics.
    /// </summary>
    internal static partial class Handlers
    {
        private const int DefaultMarkupColor = 1;   // red
        private const double MinTextHeight = 0.01;
        private const double MaxTextHeight = 10.0;
        private const int MaxMarkupText = 255;

        private static JsonNode? AddMarkup(JsonObject p)
        {
            Ctx.At("validate markup kind");
            string kind = (OptStr(p, "kind") ?? "").Trim().ToLowerInvariant();
            string? layer = OptStr(p, "layer");
            int color = ValidColorIndex(OptInt(p, "color_index") ?? DefaultMarkupColor, allowZero: false) ?? DefaultMarkupColor;

            switch (kind)
            {
                case "dimension":
                    return AddDimension(p, layer, color);
                case "label":
                    return AddLabel(p, layer, color);
                case "leader":
                    return AddLeader(p, layer, color);
                default:
                    throw Bad("'kind' must be dimension, label or leader.");
            }
        }

        private static JsonNode? AddDimension(JsonObject p, string? layer, int color)
        {
            string handle = ReqStr(p, "target_handle");
            double offset = OptDouble(p, "offset_in") ?? 1.0;
            if (offset < -100 || offset > 100) throw Bad("'offset_in' must be between -100 and 100 inches.");

            return WithDb((doc, db, tr) =>
            {
                ObjectId id = ResolveHandle(db, handle);
                Ctx.At("read target entity");
                var line = tr.GetObject(id, OpenMode.ForRead) as Line
                           ?? throw Bad($"Handle {handle} is not a LINE. Dimensions currently work on lines.");

                Point3d s = line.StartPoint;
                Point3d e = line.EndPoint;
                Vector3d dir = e - s;
                double len = dir.Length;
                if (len < 1e-9) throw Bad($"Line {handle} has zero length; nothing to dimension.");

                Ctx.At("compute dimension line position");
                Vector3d normal = new Vector3d(-dir.Y / len, dir.X / len, 0);
                Point3d mid = s + dir * 0.5;
                Point3d dimLoc = mid + normal * offset;

                Ctx.At("create aligned dimension");
                var dim = new AlignedDimension(s, e, dimLoc, "<>", db.Dimstyle);
                AddToModelSpace(db, tr, dim, layer, color);

                Log.Info("Markup", $"dimension on {handle}: length {len:0.###} in");
                return new JsonObject
                {
                    ["handle"] = dim.Handle.ToString(),
                    ["kind"] = "dimension",
                    ["target_handle"] = handle,
                    ["measured"] = len,
                };
            });
        }

        private static JsonNode? AddLabel(JsonObject p, string? layer, int color)
        {
            Ctx.At("validate label");
            string text = ValidMarkupText(ReqStr(p, "text"));
            Point3d at = ReqPoint(p, "point");
            double height = OptDouble(p, "height_in") ?? 0.25;
            if (height < MinTextHeight || height > MaxTextHeight) throw Bad($"'height_in' must be {MinTextHeight} to {MaxTextHeight}.");

            return WithDb((doc, db, tr) =>
            {
                Ctx.At("create text label");
                var t = new DBText
                {
                    TextString = text,
                    Position = at,
                    Height = height,
                };
                AddToModelSpace(db, tr, t, layer, color);
                return new JsonObject { ["handle"] = t.Handle.ToString(), ["kind"] = "label" };
            });
        }

        private static JsonNode? AddLeader(JsonObject p, string? layer, int color)
        {
            Ctx.At("validate leader");
            string text = ValidMarkupText(ReqStr(p, "text"));
            Point3d tip = ReqPoint(p, "start");     // arrow tip, points at the linework
            Point3d anchor = ReqPoint(p, "end");    // where the text sits
            double height = OptDouble(p, "height_in") ?? 0.25;
            if (height < MinTextHeight || height > MaxTextHeight) throw Bad($"'height_in' must be {MinTextHeight} to {MaxTextHeight}.");

            return WithDb((doc, db, tr) =>
            {
                Ctx.At("create leader");
                var leader = new Leader();
                leader.SetDatabaseDefaults();
                leader.AppendVertex(tip);
                leader.AppendVertex(anchor);
                leader.HasArrowHead = true;
                AddToModelSpace(db, tr, leader, layer, color);

                Ctx.At("create leader text");
                var t = new DBText { TextString = text, Position = anchor, Height = height };
                AddToModelSpace(db, tr, t, layer, color);
                return new JsonObject { ["handle"] = leader.Handle.ToString(), ["text_handle"] = t.Handle.ToString(), ["kind"] = "leader" };
            });
        }

        private static string ValidMarkupText(string text)
        {
            if (string.IsNullOrWhiteSpace(text) || text.Length > MaxMarkupText)
            {
                throw Bad($"Markup text must be 1 to {MaxMarkupText} characters.");
            }
            return text;
        }
    }
}
