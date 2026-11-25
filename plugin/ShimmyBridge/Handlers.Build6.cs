using System;
using System.Text.Json.Nodes;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;

namespace ShimmyBridge
{
    /// <summary>
    /// Round 9 (approved list): radial, diameter and rotated dimensions; extend, break and chamfer for lines;
    /// xref detach and reload. UNVERIFIED until a live run. Lines only for extend, break and chamfer.
    /// </summary>
    internal static partial class Handlers
    {
        private static JsonNode? AddRadialDimension(JsonObject p)
        {
            Ctx.At("validate radial dimension");
            string h = ReqStr(p, "handle");
            double leader = ReqPositive(p, "leader_in", 100.0);
            string? layer = OptStr(p, "layer");
            return WithDb((doc, db, tr) =>
            {
                Ctx.At("read circle or arc " + h);
                var ent = tr.GetObject(ResolveHandle(db, h), OpenMode.ForRead);
                Point3d centre; double radius;
                if (ent is Circle c) { centre = c.Center; radius = c.Radius; }
                else if (ent is Arc a) { centre = a.Center; radius = a.Radius; }
                else throw Bad($"Handle {h} is not a circle or arc.");
                Ctx.At("create radial dimension");
                var chord = new Point3d(centre.X + radius, centre.Y, centre.Z);
                var dim = new RadialDimension(centre, chord, leader, "<>", db.Dimstyle);
                AddToModelSpace(db, tr, dim, layer, null);
                Log.Info("Markup", $"radial dimension on {h}");
                var json = EntityJson(dim);
                json["radius"] = radius;
                return json;
            });
        }

        private static JsonNode? AddDiameterDimension(JsonObject p)
        {
            Ctx.At("validate diameter dimension");
            string h = ReqStr(p, "handle");
            double leader = ReqPositive(p, "leader_in", 100.0);
            string? layer = OptStr(p, "layer");
            return WithDb((doc, db, tr) =>
            {
                Ctx.At("read circle or arc " + h);
                var ent = tr.GetObject(ResolveHandle(db, h), OpenMode.ForRead);
                Point3d centre; double radius;
                if (ent is Circle c) { centre = c.Center; radius = c.Radius; }
                else if (ent is Arc a) { centre = a.Center; radius = a.Radius; }
                else throw Bad($"Handle {h} is not a circle or arc.");
                Ctx.At("create diameter dimension");
                var p1 = new Point3d(centre.X - radius, centre.Y, centre.Z);
                var p2 = new Point3d(centre.X + radius, centre.Y, centre.Z);
                var dim = new DiametricDimension(p1, p2, leader, "<>", db.Dimstyle);
                AddToModelSpace(db, tr, dim, layer, null);
                Log.Info("Markup", $"diameter dimension on {h}");
                var json = EntityJson(dim);
                json["diameter"] = radius * 2.0;
                return json;
            });
        }

        private static JsonNode? AddRotatedDimension(JsonObject p)
        {
            Ctx.At("validate rotated dimension");
            Point3d x1 = ReqPoint(p, "p1");
            Point3d x2 = ReqPoint(p, "p2");
            Point3d dimLine = ReqPoint(p, "dim_point");
            double angle = OptDouble(p, "angle_deg") ?? 0.0;
            string? layer = OptStr(p, "layer");
            if (x1.DistanceTo(x2) < 1e-9) throw Bad("p1 and p2 must be different points.");
            return WithDb((doc, db, tr) =>
            {
                Ctx.At("create rotated dimension");
                var dim = new RotatedDimension(angle * Math.PI / 180.0, x1, x2, dimLine, "<>", db.Dimstyle);
                AddToModelSpace(db, tr, dim, layer, null);
                Log.Info("Markup", $"rotated dimension {angle} deg");
                return EntityJson(dim);
            });
        }

        /// <summary>The corner of two infinite lines and the endpoint of each line nearer to it.</summary>
        private static bool CornerOf(Line a, Line b, out Point3d corner)
        {
            corner = Point3d.Origin;
            Vector3d d1 = a.EndPoint - a.StartPoint;
            Vector3d d2 = b.EndPoint - b.StartPoint;
            double cross = d1.X * d2.Y - d1.Y * d2.X;
            if (Math.Abs(cross) < 1e-9) return false;
            Vector3d w = b.StartPoint - a.StartPoint;
            double s = (w.X * d2.Y - w.Y * d2.X) / cross;
            corner = a.StartPoint + d1 * s;
            return true;
        }

        private static JsonNode? ExtendLine(JsonObject p)
        {
            Ctx.At("validate extend");
            string h = ReqStr(p, "handle");
            string boundary = ReqStr(p, "boundary_handle");
            return WithDb((doc, db, tr) =>
            {
                var line = tr.GetObject(ResolveHandle(db, h), OpenMode.ForWrite) as Line ?? throw Bad($"Handle {h} is not a line.");
                var edge = tr.GetObject(ResolveHandle(db, boundary), OpenMode.ForRead) as Line ?? throw Bad($"Boundary {boundary} is not a line.");
                Ctx.At("find where the boundary is met");
                if (!CornerOf(line, edge, out Point3d x)) throw Bad("The boundary is parallel to the line: nothing to extend to.");
                bool startNear = line.StartPoint.DistanceTo(x) <= line.EndPoint.DistanceTo(x);
                Point3d near = startNear ? line.StartPoint : line.EndPoint;
                Point3d far = startNear ? line.EndPoint : line.StartPoint;
                // x must lie beyond the near end (on the side away from the far end), or the line is not extended to it.
                if ((x - near).DotProduct(near - far) < 0) throw Bad("The boundary is not beyond that end of the line.");
                Ctx.At("move the end to the boundary");
                if (startNear) line.StartPoint = x; else line.EndPoint = x;
                Log.Info("Edit", $"extend {h} to {boundary}");
                return EntityJson(line);
            });
        }

        private static JsonNode? BreakLine(JsonObject p)
        {
            Ctx.At("validate break");
            string h = ReqStr(p, "handle");
            Point3d p1 = ReqPoint(p, "point1");
            Point3d p2 = ReqPoint(p, "point2");
            return WithDb((doc, db, tr) =>
            {
                var line = tr.GetObject(ResolveHandle(db, h), OpenMode.ForWrite) as Line ?? throw Bad($"Handle {h} is not a line.");
                Vector3d d = line.EndPoint - line.StartPoint;
                double len2 = d.DotProduct(d);
                if (len2 < 1e-12) throw Bad("The line has no length.");
                double t1 = (p1 - line.StartPoint).DotProduct(d) / len2;
                double t2 = (p2 - line.StartPoint).DotProduct(d) / len2;
                if (t1 > t2) { double tmp = t1; t1 = t2; t2 = tmp; }
                if (t1 <= 0 || t2 >= 1) throw Bad("Both break points must lie within the line.");
                Ctx.At("split the line");
                Point3d end = line.EndPoint;
                Point3d cut1 = line.StartPoint + d * t1;
                Point3d cut2 = line.StartPoint + d * t2;
                line.EndPoint = cut1;
                var rest = new Line(cut2, end);
                AddToModelSpace(db, tr, rest, line.Layer, null);
                Log.Info("Edit", $"break {h} between {t1:0.###} and {t2:0.###}");
                return new JsonObject { ["kept"] = h, ["new"] = EntityJson(rest) };
            });
        }

        private static JsonNode? ChamferLines(JsonObject p)
        {
            Ctx.At("validate chamfer");
            string h1 = ReqStr(p, "handle1");
            string h2 = ReqStr(p, "handle2");
            double d1 = ReqPositive(p, "distance1", 1000.0);
            double d2 = ReqPositive(p, "distance2", 1000.0);
            return WithDb((doc, db, tr) =>
            {
                var l1 = tr.GetObject(ResolveHandle(db, h1), OpenMode.ForWrite) as Line ?? throw Bad($"Handle {h1} is not a line.");
                var l2 = tr.GetObject(ResolveHandle(db, h2), OpenMode.ForWrite) as Line ?? throw Bad($"Handle {h2} is not a line.");
                Ctx.At("find the corner");
                if (!CornerOf(l1, l2, out Point3d x)) throw Bad("The two lines are parallel: no chamfer.");
                bool near1Start = l1.StartPoint.DistanceTo(x) <= l1.EndPoint.DistanceTo(x);
                bool near2Start = l2.StartPoint.DistanceTo(x) <= l2.EndPoint.DistanceTo(x);
                Point3d far1 = near1Start ? l1.EndPoint : l1.StartPoint;
                Point3d far2 = near2Start ? l2.EndPoint : l2.StartPoint;
                Vector3d a = (far1 - x).GetNormal();
                Vector3d b = (far2 - x).GetNormal();
                if (d1 > far1.DistanceTo(x) || d2 > far2.DistanceTo(x)) throw Bad("The chamfer distances are too large for these lines.");
                Point3d t1 = x + a * d1;
                Point3d t2 = x + b * d2;
                Ctx.At("trim the lines and add the chamfer line");
                if (near1Start) l1.StartPoint = t1; else l1.EndPoint = t1;
                if (near2Start) l2.StartPoint = t2; else l2.EndPoint = t2;
                var chamfer = new Line(t1, t2);
                AddToModelSpace(db, tr, chamfer, l1.Layer, null);
                Log.Info("Edit", $"chamfer {h1} and {h2} at {d1}, {d2}");
                return EntityJson(chamfer);
            });
        }

        private static JsonNode? DetachXref(JsonObject p)
        {
            Ctx.At("validate detach");
            string name = ReqStr(p, "name");
            return WithDb((doc, db, tr) =>
            {
                var bt = (BlockTable)tr.GetObject(db.BlockTableId, OpenMode.ForRead);
                if (!bt.Has(name)) throw new BridgeException("not_found", $"No xref named '{name}'.");
                var btr = (BlockTableRecord)tr.GetObject(bt[name], OpenMode.ForRead);
                if (!btr.IsFromExternalReference && !btr.IsFromOverlayReference) throw Bad($"'{name}' is not an xref.");
                Ctx.At("detach " + name);
                db.DetachXref(bt[name]);
                Log.Info("Blocks", $"detached xref '{name}'");
                return new JsonObject { ["name"] = name, ["detached"] = true };
            });
        }

        private static JsonNode? ReloadXref(JsonObject p)
        {
            Ctx.At("validate reload");
            string name = ReqStr(p, "name");
            return WithDb((doc, db, tr) =>
            {
                var bt = (BlockTable)tr.GetObject(db.BlockTableId, OpenMode.ForRead);
                if (!bt.Has(name)) throw new BridgeException("not_found", $"No xref named '{name}'.");
                var btr = (BlockTableRecord)tr.GetObject(bt[name], OpenMode.ForRead);
                if (!btr.IsFromExternalReference && !btr.IsFromOverlayReference) throw Bad($"'{name}' is not an xref.");
                Ctx.At("reload " + name);
                db.ReloadXrefs(new ObjectIdCollection { bt[name] });
                Log.Info("Blocks", $"reloaded xref '{name}'");
                return new JsonObject { ["name"] = name, ["reloaded"] = true };
            });
        }
    }
}
