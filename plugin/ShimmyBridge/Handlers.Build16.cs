using System;
using System.Collections.Generic;
using System.Text.Json.Nodes;
using Autodesk.AutoCAD.ApplicationServices;
using Autodesk.AutoCAD.Colors;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;

namespace ShimmyBridge
{
    /// <summary>
    /// Round 17 (high priority): object transparency (opacity) for any entity, and convert a closed polyline into a
    /// revision cloud (scalloped bulge arcs that bow outward). Any closed shape can be converted.
    /// UNVERIFIED until a live run.
    /// </summary>
    internal static partial class Handlers
    {
        private static JsonNode? SetTransparency(JsonObject p)
        {
            Ctx.At("validate transparency");
            string h = ReqStr(p, "handle");
            double percent = ReqDouble(p, "percent"); // 0 = opaque, 90 = very faint
            if (percent < 0 || percent > 90) throw Bad("'percent' must be 0 to 90.");
            return WithDb((doc, db, tr) =>
            {
                Ctx.At("set transparency of " + h);
                var ent = tr.GetObject(ResolveHandle(db, h), OpenMode.ForWrite) as Entity
                          ?? throw Bad($"Handle {h} is not an entity.");
                byte alpha = (byte)Math.Round(255.0 * (100.0 - percent) / 100.0);
                ent.Transparency = new Transparency(alpha);
                Log.Info("Edit", $"transparency of {h} set to {percent}%");
                return new JsonObject { ["handle"] = h, ["transparency_percent"] = percent };
            });
        }

        /// <summary>
        /// Convert a closed polyline into a revision cloud. The outline is sampled every arc_length_in along its length,
        /// and each span becomes a bulge arc that bows OUTWARD (the sign of the bulge follows the polyline's winding).
        /// </summary>
        private static JsonNode? ConvertToRevisionCloud(JsonObject p)
        {
            Ctx.At("validate revision cloud");
            string h = ReqStr(p, "handle");
            double arc = OptDouble(p, "arc_length_in") ?? 0.8;
            double bulge = OptDouble(p, "bulge") ?? 0.5;
            bool erase = p["erase_source"]?.GetValue<bool>() ?? false;
            if (arc <= 0.05 || arc > 20) throw Bad("'arc_length_in' must be 0.05 to 20.");
            if (bulge < 0.05 || bulge > 1.0) throw Bad("'bulge' must be 0.05 to 1 (1 = half-circle bumps).");
            return WithDb((doc, db, tr) =>
            {
                Ctx.At("read source " + h);
                var src = tr.GetObject(ResolveHandle(db, h), OpenMode.ForRead) as Polyline
                          ?? throw Bad($"Handle {h} is not a 2D polyline. Draw the shape with acad_add_polyline first.");
                if (!src.Closed) throw Bad("The polyline must be closed (closed=true).");

                Ctx.At("sample the outline");
                double len = src.Length;
                int n = Math.Max(3, (int)Math.Round(len / arc));
                var pts = new List<Point2d>(n);
                for (int k = 0; k < n; k++)
                {
                    Point3d q = src.GetPointAtDist(len * k / n);
                    pts.Add(new Point2d(q.X, q.Y));
                }

                // Shoelace area: positive = counter-clockwise. A counter-clockwise bulge arc bows to the right of its
                // chord, which is outside the shape; for a clockwise shape the sign flips.
                double area = 0;
                for (int i = 0; i < n; i++)
                {
                    Point2d a = pts[i], b = pts[(i + 1) % n];
                    area += a.X * b.Y - b.X * a.Y;
                }
                double sign = area >= 0 ? 1.0 : -1.0;

                Ctx.At("build the cloud");
                var pl = new Polyline(n);
                for (int i = 0; i < n; i++) pl.AddVertexAt(i, pts[i], sign * bulge, 0.0, 0.0);
                pl.Closed = true;
                AddToModelSpace(db, tr, pl, src.Layer, null);
                string newHandle = pl.Handle.ToString();

                if (erase)
                {
                    Ctx.At("erase source " + h);
                    src.UpgradeOpen();
                    src.Erase();
                }
                Log.Info("Markup", $"revision cloud from {h}: {n} bumps, arc {arc} in, bulge {bulge}, erase_source={erase}");
                return new JsonObject
                {
                    ["handle"] = newHandle,
                    ["source"] = h,
                    ["bumps"] = n,
                    ["arc_length_in"] = arc,
                    ["bulge"] = bulge,
                    ["source_erased"] = erase,
                };
            });
        }
    }
}
