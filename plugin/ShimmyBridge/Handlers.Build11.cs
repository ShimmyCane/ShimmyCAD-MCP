using System;
using System.Collections.Generic;
using System.Text.Json.Nodes;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;

namespace ShimmyBridge
{
    /// <summary>
    /// Round 13 (high priority): refresh an associative hatch from its linked boundary; fillet a line with an arc;
    /// fillet two arcs. Arcs only for the curved side (circles must be arcs first). UNVERIFIED until a live run.
    /// </summary>
    internal static partial class Handlers
    {
        /// <summary>Re-append the hatch's linked boundaries as its loops (so they read the boundary's current shape), then evaluate.</summary>
        private static JsonNode? RefreshHatch(JsonObject p)
        {
            Ctx.At("validate refresh hatch");
            string h = ReqStr(p, "handle");
            return WithDb((doc, db, tr) =>
            {
                Ctx.At("open hatch " + h);
                var hatch = tr.GetObject(ResolveHandle(db, h), OpenMode.ForWrite) as Hatch
                            ?? throw Bad($"Handle {h} is not a hatch.");
                ObjectIdCollection linked = hatch.GetAssociatedObjectIds();
                if (linked.Count == 0) throw new BridgeException("not_linked", $"Hatch {h} is not linked to a boundary.");
                Ctx.At("remove the old loops");
                int loops = hatch.NumberOfLoops;
                for (int i = loops - 1; i >= 0; i--) hatch.RemoveLoopAt(i);
                Ctx.At("append the linked boundaries again");
                var ids = new ObjectIdCollection();
                foreach (ObjectId id in linked) ids.Add(id);
                hatch.Associative = true;
                hatch.AppendLoop(HatchLoopTypes.Default, ids);
                Ctx.At("evaluate hatch");
                hatch.EvaluateHatch(true);
                Extents3d ext = hatch.GeometricExtents;
                Log.Info("Hatch", $"refreshed hatch {h} from {linked.Count} boundary(ies)");
                return new JsonObject
                {
                    ["handle"] = h,
                    ["linked_objects"] = linked.Count,
                    ["loops"] = hatch.NumberOfLoops,
                    ["min"] = new JsonArray(ext.MinPoint.X, ext.MinPoint.Y, ext.MinPoint.Z),
                    ["max"] = new JsonArray(ext.MaxPoint.X, ext.MaxPoint.Y, ext.MaxPoint.Z),
                };
            });
        }

        private static Point3d ArcEndPoint(Arc a, double angle) =>
            new Point3d(a.Center.X + a.Radius * Math.Cos(angle), a.Center.Y + a.Radius * Math.Sin(angle), a.Center.Z);

        /// <summary>Set the arc end nearest to the tangent point to the tangent point's angle, and keep the rest.</summary>
        private static void TrimArcToTangent(Arc arc, Point3d tangent, string label)
        {
            double angle = Math.Atan2(tangent.Y - arc.Center.Y, tangent.X - arc.Center.X);
            if (!AngleInArc(angle, arc.StartAngle, arc.EndAngle))
                throw Bad($"The fillet point is not on the {label} arc: choose a radius or a side where it is.");
            Point3d s = ArcEndPoint(arc, arc.StartAngle);
            Point3d e = ArcEndPoint(arc, arc.EndAngle);
            if (s.DistanceTo(tangent) <= e.DistanceTo(tangent)) arc.StartAngle = angle;
            else arc.EndAngle = angle;
        }

        private static JsonNode? FilletLineArc(JsonObject p)
        {
            Ctx.At("validate fillet line and arc");
            string hl = ReqStr(p, "line_handle");
            string ha = ReqStr(p, "arc_handle");
            double r = ReqPositive(p, "radius", 1000.0);
            Point3d keep = ReqPoint(p, "keep_point");
            return WithDb((doc, db, tr) =>
            {
                Ctx.At("read line and arc");
                var line = tr.GetObject(ResolveHandle(db, hl), OpenMode.ForWrite) as Line ?? throw Bad($"{hl} is not a line.");
                var arc = tr.GetObject(ResolveHandle(db, ha), OpenMode.ForWrite) as Arc ?? throw Bad($"{ha} is not an arc (a circle must be trimmed to an arc first).");
                Vector3d dir = (line.EndPoint - line.StartPoint).GetNormal();
                Vector3d nrm = new Vector3d(-dir.Y, dir.X, 0);
                Point3d P0 = line.StartPoint;
                Point3d C = arc.Center;
                double R = arc.Radius;
                Ctx.At("fillet centre candidates");
                // Fillet centre F = P0 + a*dir + s*r*nrm, with |F - C| = R + r (the fillet sits outside the arc).
                var candidates = new List<Point3d>();
                foreach (double sgn in new[] { 1.0, -1.0 })
                {
                    Vector3d w = (P0 - C) + nrm * (sgn * r);
                    double qb = 2.0 * w.DotProduct(dir);
                    double qc = w.DotProduct(w) - (R + r) * (R + r);
                    double disc = qb * qb - 4.0 * qc;
                    if (disc < 0) continue;
                    double sq = Math.Sqrt(disc);
                    foreach (double a in new[] { (-qb - sq) / 2.0, (-qb + sq) / 2.0 })
                        candidates.Add(P0 + dir * a + nrm * (sgn * r));
                }
                if (candidates.Count == 0) throw Bad("No fillet fits between this line and this arc with that radius.");
                Point3d F = candidates[0];
                foreach (var c in candidates) if (c.DistanceTo(keep) < F.DistanceTo(keep)) F = c;
                Point3d t1 = P0 + dir * ((F - P0).DotProduct(dir));   // foot of F on the line
                Point3d t2 = C + (F - C) * (R / (R + r));              // point on the arc, toward F
                Ctx.At("trim the line and the arc");
                double lineLen = line.Length;
                if (t1.DistanceTo(line.StartPoint) > lineLen + 1e-6 && t1.DistanceTo(line.EndPoint) > lineLen + 1e-6)
                    throw Bad("The fillet point is not on the line.");
                if (line.StartPoint.DistanceTo(t1) <= line.EndPoint.DistanceTo(t1)) line.StartPoint = t1; else line.EndPoint = t1;
                TrimArcToTangent(arc, t2, "arc");
                Ctx.At("draw the fillet arc");
                double a1 = Math.Atan2(t1.Y - F.Y, t1.X - F.X);
                double a2 = Math.Atan2(t2.Y - F.Y, t2.X - F.X);
                double sweep = Mod2Pi(a2 - a1);
                double start = sweep <= Math.PI ? a1 : a2;
                double end = sweep <= Math.PI ? a2 : a1;
                var fillet = new Arc(F, r, start, end);
                AddToModelSpace(db, tr, fillet, line.Layer, null);
                Log.Info("Edit", $"fillet line {hl} and arc {ha} radius {r}");
                return new JsonObject { ["fillet"] = EntityJson(fillet), ["tangent_on_line"] = new JsonArray(t1.X, t1.Y), ["tangent_on_arc"] = new JsonArray(t2.X, t2.Y) };
            });
        }

        private static JsonNode? FilletArcArc(JsonObject p)
        {
            Ctx.At("validate fillet two arcs");
            string h1 = ReqStr(p, "arc1_handle");
            string h2 = ReqStr(p, "arc2_handle");
            double r = ReqPositive(p, "radius", 1000.0);
            Point3d keep = ReqPoint(p, "keep_point");
            return WithDb((doc, db, tr) =>
            {
                Ctx.At("read arcs");
                var a1 = tr.GetObject(ResolveHandle(db, h1), OpenMode.ForWrite) as Arc ?? throw Bad($"{h1} is not an arc.");
                var a2 = tr.GetObject(ResolveHandle(db, h2), OpenMode.ForWrite) as Arc ?? throw Bad($"{h2} is not an arc.");
                Point3d C1 = a1.Center, C2 = a2.Center;
                double R1 = a1.Radius + r, R2 = a2.Radius + r;
                Ctx.At("fillet centre candidates");
                // |F - C1| = R1 and |F - C2| = R2 (both fillet to the outside of the arcs).
                double d = C1.DistanceTo(C2);
                if (d < 1e-9 || d > R1 + R2 || d < Math.Abs(R1 - R2)) throw Bad("No fillet fits between these two arcs with that radius.");
                double aa = (R1 * R1 - R2 * R2 + d * d) / (2.0 * d);
                double hh = Math.Sqrt(Math.Max(0.0, R1 * R1 - aa * aa));
                Vector3d u = (C2 - C1) / d;
                Vector3d perp = new Vector3d(-u.Y, u.X, 0);
                Point3d m = C1 + u * aa;
                Point3d F1 = m + perp * hh, F2 = m - perp * hh;
                Point3d F = F1.DistanceTo(keep) <= F2.DistanceTo(keep) ? F1 : F2;
                Point3d t1 = C1 + (F - C1) * (a1.Radius / (a1.Radius + r));
                Point3d t2 = C2 + (F - C2) * (a2.Radius / (a2.Radius + r));
                Ctx.At("trim both arcs");
                TrimArcToTangent(a1, t1, "first");
                TrimArcToTangent(a2, t2, "second");
                Ctx.At("draw the fillet arc");
                double s1 = Math.Atan2(t1.Y - F.Y, t1.X - F.X);
                double s2 = Math.Atan2(t2.Y - F.Y, t2.X - F.X);
                double sweep = Mod2Pi(s2 - s1);
                double start = sweep <= Math.PI ? s1 : s2;
                double end = sweep <= Math.PI ? s2 : s1;
                var fillet = new Arc(F, r, start, end);
                AddToModelSpace(db, tr, fillet, a1.Layer, null);
                Log.Info("Edit", $"fillet arcs {h1} and {h2} radius {r}");
                return new JsonObject { ["fillet"] = EntityJson(fillet) };
            });
        }
    }
}
