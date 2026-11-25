using System;
using System.Text.Json.Nodes;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;

namespace ShimmyBridge
{
    /// <summary>
    /// Round 10: a true arc entity (ARC), and an extents readback for any entity (used by the hatch follow test).
    /// UNVERIFIED until a live run.
    /// </summary>
    internal static partial class Handlers
    {
        private static JsonNode? AddArc(JsonObject p)
        {
            Ctx.At("validate arc");
            Point3d centre = ReqPoint(p, "center");
            double radius = ReqPositive(p, "radius", 1000.0);
            double startDeg = ReqDouble(p, "start_deg");
            double endDeg = ReqDouble(p, "end_deg");
            string? layer = OptStr(p, "layer");
            int? colour = OptDouble(p, "color_index") is double cd ? (int)cd : (int?)null;
            if (Math.Abs(endDeg - startDeg) >= 360.0) throw Bad("An arc must be less than a full turn; use add_circle for a circle.");
            return WithDb((doc, db, tr) =>
            {
                Ctx.At("create arc");
                var arc = new Arc(centre, radius, startDeg * Math.PI / 180.0, endDeg * Math.PI / 180.0);
                AddToModelSpace(db, tr, arc, layer, colour);
                Log.Info("Geometry", $"arc at {centre.X},{centre.Y} radius {radius}");
                return EntityJson(arc);
            });
        }

        private static JsonNode? EntityExtents(JsonObject p)
        {
            Ctx.At("validate extents");
            string h = ReqStr(p, "handle");
            return WithDb((doc, db, tr) =>
            {
                Ctx.At("read extents of " + h);
                var ent = tr.GetObject(ResolveHandle(db, h), OpenMode.ForRead) as Entity
                          ?? throw Bad($"Handle {h} is not an entity.");
                Extents3d ext;
                try
                {
                    ext = ent.GeometricExtents;
                }
                catch (Autodesk.AutoCAD.Runtime.Exception ex)
                {
                    throw new BridgeException("no_extents", $"No extents for {h}: {ex.Message}");
                }
                return new JsonObject
                {
                    ["handle"] = h,
                    ["type"] = ent.GetType().Name,
                    ["min"] = new JsonArray(ext.MinPoint.X, ext.MinPoint.Y, ext.MinPoint.Z),
                    ["max"] = new JsonArray(ext.MaxPoint.X, ext.MaxPoint.Y, ext.MaxPoint.Z),
                };
            });
        }
    }
}
