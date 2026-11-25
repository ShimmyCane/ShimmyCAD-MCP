using System;
using System.Collections.Generic;
using System.Text.Json.Nodes;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;

namespace ShimmyBridge
{
    /// <summary>
    /// Splines from fit points, and loading a named linetype from acad.lin (todo v0.1 extras, for the capability sheet).
    /// UNVERIFIED in AutoCAD 2027 until a live run.
    /// </summary>
    internal static partial class Handlers
    {
        private static JsonNode? AddSpline(JsonObject p)
        {
            Ctx.At("validate spline points");
            var arr = p["points"] as JsonArray ?? throw Bad("'points' must be a list of [x, y] fit points.");
            if (arr.Count < 3 || arr.Count > MaxVertices) throw Bad($"A spline needs 3 to {MaxVertices} fit points.");
            var pts = new Point3dCollection();
            foreach (JsonNode? node in arr)
            {
                var v = node as JsonArray;
                if (v == null || v.Count != 2) throw Bad("Each spline point must be [x, y].");
                pts.Add(new Point3d(Num(v[0], "point x"), Num(v[1], "point y"), 0));
            }
            string? layer = OptStr(p, "layer");
            int? colorIndex = ValidColorIndex(OptInt(p, "color_index"), allowZero: true);

            return WithDb((doc, db, tr) =>
            {
                Ctx.At("create spline with " + pts.Count + " fit points");
                // Tangents at the ends follow the first and last segments, so the curve starts and ends smoothly.
                Vector3d start = pts[1] - pts[0];
                Vector3d end = pts[pts.Count - 1] - pts[pts.Count - 2];
                var sp = new Spline(pts, start, end, 4, 0.0);
                AddToModelSpace(db, tr, sp, layer, colorIndex);
                Log.Info("Entities", $"added spline with {pts.Count} points");
                return EntityJson(sp);
            });
        }

        private static JsonNode? LoadLinetype(JsonObject p)
        {
            string name = ReqStr(p, "name");
            return WithDb((doc, db, tr) =>
            {
                Ctx.At("look up linetype " + name);
                var lt = (LinetypeTable)tr.GetObject(db.LinetypeTableId, OpenMode.ForRead);
                if (!lt.Has(name))
                {
                    Ctx.At("load linetype " + name + " from acad.lin");
                    try
                    {
                        db.LoadLineTypeFile(name, "acad.lin");
                    }
                    catch (Exception ex)
                    {
                        throw new BridgeException("not_found", $"Could not load linetype '{name}' from acad.lin: {ex.Message}");
                    }
                }
                return new JsonObject { ["name"] = name, ["loaded"] = true };
            });
        }
    }
}
