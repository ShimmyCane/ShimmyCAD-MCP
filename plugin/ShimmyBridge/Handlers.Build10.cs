using System;
using System.Collections.Generic;
using System.Text.Json.Nodes;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;

namespace ShimmyBridge
{
    /// <summary>
    /// Round 12: override the text a dimension shows; trim a circle at its two crossings with a line (the kept piece
    /// becomes an arc). UNVERIFIED until a live run.
    /// </summary>
    internal static partial class Handlers
    {
        private static JsonNode? SetDimensionText(JsonObject p)
        {
            Ctx.At("validate dimension text");
            string h = ReqStr(p, "handle");
            string text = OptStr(p, "text") ?? "";
            return WithDb((doc, db, tr) =>
            {
                Ctx.At("open dimension " + h);
                var dim = tr.GetObject(ResolveHandle(db, h), OpenMode.ForWrite) as Dimension
                          ?? throw Bad($"Handle {h} is not a dimension.");
                Ctx.At("set dimension text");
                dim.DimensionText = text;
                Log.Info("Markup", $"dimension {h} text set to '{text}'");
                return new JsonObject { ["handle"] = h, ["text"] = text };
            });
        }

        private static JsonNode? TrimCircleByLine(JsonObject p)
        {
            Ctx.At("validate circle trim");
            string h = ReqStr(p, "handle");
            string cut = ReqStr(p, "cutting_handle");
            Point3d keep = ReqPoint(p, "keep_point");

            return WithDb((doc, db, tr) =>
            {
                Ctx.At("read circle and line");
                var circle = tr.GetObject(ResolveHandle(db, h), OpenMode.ForWrite) as Circle ?? throw Bad($"Handle {h} is not a circle.");
                var line = tr.GetObject(ResolveHandle(db, cut), OpenMode.ForRead) as Line ?? throw Bad($"Cutting handle {cut} is not a line.");
                Point3d c = circle.Center;
                double r = circle.Radius;
                Point3d p0 = line.StartPoint;
                Vector3d d = line.EndPoint - line.StartPoint;
                Ctx.At("line and circle crossings");
                Vector3d f = p0 - c;
                double qa = d.DotProduct(d);
                double qb = 2.0 * f.DotProduct(d);
                double qc = f.DotProduct(f) - r * r;
                double disc = qb * qb - 4.0 * qa * qc;
                if (qa < 1e-12 || disc <= 0) throw Bad("The line must cross the circle at two points.");
                double sq = Math.Sqrt(disc);
                var angles = new List<double>();
                foreach (double t in new[] { (-qb - sq) / (2.0 * qa), (-qb + sq) / (2.0 * qa) })
                {
                    Point3d q = p0 + d * t;
                    angles.Add(Math.Atan2(q.Y - c.Y, q.X - c.X));
                }
                double a1 = Mod2Pi(angles[0]);
                double a2 = Mod2Pi(angles[1]);
                Ctx.At("keep the piece with the keep point");
                double phi = Mod2Pi(Math.Atan2(keep.Y - c.Y, keep.X - c.X));
                double start = a1, end = a2;
                if (!AngleInArc(phi, a1, a2)) { start = a2; end = a1; }
                var arc = new Arc(c, r, start, end);
                AddToModelSpace(db, tr, arc, circle.Layer, null);
                circle.Erase();
                Log.Info("Edit", $"trim circle {h} at {cut}: kept arc {start:0.###} to {end:0.###} rad");
                return EntityJson(arc);
            });
        }
    }
}
