using System;
using System.Text.Json.Nodes;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;

namespace ShimmyBridge
{
    /// <summary>
    /// Circles, polyarcs (an arc drawn as a polyline), and offsets of an existing curve. Entities go to model space.
    /// UNVERIFIED in AutoCAD 2027 until a live run.
    /// </summary>
    internal static partial class Handlers
    {
        private static JsonNode? AddCircle(JsonObject p)
        {
            Ctx.At("validate circle");
            Point3d center = ReqPoint(p, "center");
            double radius = ReqPositive(p, "radius", 1000);
            string? layer = OptStr(p, "layer");
            int? colorIndex = ValidColorIndex(OptInt(p, "color_index"), allowZero: true);

            return WithDb((doc, db, tr) =>
            {
                Ctx.At("create circle");
                var circle = new Circle(center, Vector3d.ZAxis, radius);
                AddToModelSpace(db, tr, circle, layer, colorIndex);
                Log.Info("Entities", $"added circle radius {radius} at {center.X},{center.Y}");
                return EntityJson(circle);
            });
        }

        private static JsonNode? AddPolyarc(JsonObject p)
        {
            Ctx.At("validate polyarc");
            Point3d center = ReqPoint(p, "center");
            double radius = ReqPositive(p, "radius", 1000);
            double startDeg = ReqDouble(p, "start_deg");
            double endDeg = ReqDouble(p, "end_deg");
            string? layer = OptStr(p, "layer");
            int? colorIndex = ValidColorIndex(OptInt(p, "color_index"), allowZero: true);

            // Counter-clockwise sweep from start to end, between 0 and 360 degrees.
            double a0 = startDeg * Math.PI / 180.0;
            double sweep = (endDeg - startDeg) * Math.PI / 180.0;
            while (sweep <= 0) sweep += 2 * Math.PI;
            while (sweep > 2 * Math.PI) sweep -= 2 * Math.PI;
            if (sweep >= 2 * Math.PI - 1e-9) throw Bad("A full turn is a circle. Use add_circle.");

            return WithDb((doc, db, tr) =>
            {
                Ctx.At("create polyarc");
                var start = new Point2d(center.X + radius * Math.Cos(a0), center.Y + radius * Math.Sin(a0));
                var end = new Point2d(center.X + radius * Math.Cos(a0 + sweep), center.Y + radius * Math.Sin(a0 + sweep));
                var pl = new Polyline();
                pl.AddVertexAt(0, start, Math.Tan(sweep / 4.0), 0, 0);
                pl.AddVertexAt(1, end, 0, 0, 0);
                AddToModelSpace(db, tr, pl, layer, colorIndex);
                Log.Info("Entities", $"added polyarc radius {radius} from {startDeg} to {endDeg} deg");
                return EntityJson(pl);
            });
        }

        private static JsonNode? OffsetEntity(JsonObject p)
        {
            Ctx.At("validate offset");
            string handle = ReqStr(p, "handle");
            double distance = ReqDouble(p, "distance");
            if (Math.Abs(distance) < 1e-9) throw Bad("'distance' must not be zero.");

            return WithDb((doc, db, tr) =>
            {
                Ctx.At("resolve handle " + handle);
                ObjectId id = ResolveHandle(db, handle);
                var curve = tr.GetObject(id, OpenMode.ForRead) as Curve
                            ?? throw Bad($"Handle {handle} is not a line, polyline, circle or arc, so it cannot be offset.");
                string layer = curve.Layer;
                Ctx.At("offset curve by " + distance);
                DBObjectCollection parts = curve.GetOffsetCurves(distance);
                var handles = new JsonArray();
                foreach (DBObject obj in parts)
                {
                    var e = (Entity)obj;
                    AddToModelSpace(db, tr, e, layer, null);
                    handles.Add(e.Handle.ToString());
                }
                Log.Info("Entities", $"offset {handle} by {distance}: {handles.Count} curve(s)");
                return new JsonObject { ["source"] = handle, ["handles"] = handles, ["count"] = handles.Count };
            });
        }
    }
}
