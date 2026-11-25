using System;
using System.Text.Json.Nodes;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;

namespace ShimmyBridge
{
    /// <summary>
    /// Round 8: fillet one corner of a polyline. The corner vertex becomes two tangent points joined by an arc
    /// (a bulge). Straight segments only. UNVERIFIED until a live run: the bulge sign is checked by the live test.
    /// </summary>
    internal static partial class Handlers
    {
        private static JsonNode? FilletPolylineCorner(JsonObject p)
        {
            Ctx.At("validate polyline fillet");
            string h = ReqStr(p, "handle");
            int index = (int)(OptDouble(p, "vertex_index") ?? -1);
            double r = ReqPositive(p, "radius", 1000.0);

            return WithDb((doc, db, tr) =>
            {
                Ctx.At("read polyline " + h);
                var pl = tr.GetObject(ResolveHandle(db, h), OpenMode.ForWrite) as Polyline
                         ?? throw Bad($"Handle {h} is not a polyline.");
                int n = pl.NumberOfVertices;
                if (index < 0 || index >= n) throw Bad($"vertex_index must be 0 to {n - 1}.");
                bool closed = pl.Closed;
                if (!closed && (index == 0 || index == n - 1))
                    throw Bad("An end vertex of an open polyline has no corner to fillet.");
                int prevI = index == 0 ? n - 1 : index - 1;
                int nextI = index == n - 1 ? 0 : index + 1;
                if (Math.Abs(pl.GetBulgeAt(prevI)) > 1e-9 || Math.Abs(pl.GetBulgeAt(index)) > 1e-9)
                    throw Bad("Only straight segments can be filleted (the two segments must have bulge 0).");

                Ctx.At("find the corner geometry");
                Point2d pa = pl.GetPoint2dAt(prevI);
                Point2d pp = pl.GetPoint2dAt(index);
                Point2d pb = pl.GetPoint2dAt(nextI);
                Vector2d a = (pa - pp).GetNormal();
                Vector2d b = (pb - pp).GetNormal();
                double cos = Math.Max(-1.0, Math.Min(1.0, a.DotProduct(b)));
                double theta = Math.Acos(cos);
                if (theta < 1e-6 || Math.Abs(theta - Math.PI) < 1e-6)
                    throw Bad("The corner is straight or doubles back: nothing to fillet.");
                double t = r / Math.Tan(theta / 2.0);
                if (t > pp.GetDistanceTo(pa) || t > pp.GetDistanceTo(pb))
                    throw Bad("The radius is too large for these segments.");
                Point2d t1 = pp + a * t;
                Point2d t2 = pp + b * t;

                Ctx.At("turn direction");
                Vector2d inDir = pp - pa;
                Vector2d outDir = pb - pp;
                double cross = inDir.X * outDir.Y - inDir.Y * outDir.X;
                double sweep = Math.PI - theta;
                double bulge = Math.Tan(sweep / 4.0) * (cross >= 0 ? 1.0 : -1.0);

                Ctx.At("replace the corner with tangent points and an arc");
                pl.SetPointAt(index, t1);
                pl.SetBulgeAt(index, bulge);
                pl.AddVertexAt(index + 1, t2, 0.0, 0.0, 0.0);
                Log.Info("Edit", $"fillet polyline {h} vertex {index} radius {r}");
                return new JsonObject
                {
                    ["handle"] = h,
                    ["vertex_index"] = index,
                    ["radius"] = r,
                    ["vertices"] = pl.NumberOfVertices,
                    ["bulge"] = bulge,
                };
            });
        }
    }
}
