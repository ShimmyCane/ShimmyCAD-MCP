using System;
using System.IO;
using System.Text.Json.Nodes;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;

namespace ShimmyBridge
{
    /// <summary>
    /// Round 6 build tools: fillet two lines, trim a line to another line, an associative hatch, and an image
    /// underlay. UNVERIFIED in AutoCAD 2026 until a live run. Lines only for fillet and trim.
    /// </summary>
    internal static partial class Handlers
    {
        /// <summary>Intersection of two infinite lines in the XY plane, or null when they are parallel.</summary>
        private static Point3d? IntersectLines(Line a, Line b)
        {
            Vector3d d1 = a.EndPoint - a.StartPoint;
            Vector3d d2 = b.EndPoint - b.StartPoint;
            double cross = d1.X * d2.Y - d1.Y * d2.X;
            if (Math.Abs(cross) < 1e-9) return null;
            Vector3d w = b.StartPoint - a.StartPoint;
            double s = (w.X * d2.Y - w.Y * d2.X) / cross;
            return a.StartPoint + d1 * s;
        }

        private static JsonNode? FilletLines(JsonObject p)
        {
            Ctx.At("validate fillet");
            string h1 = ReqStr(p, "handle1");
            string h2 = ReqStr(p, "handle2");
            double r = ReqPositive(p, "radius", 1000.0);

            return WithDb((doc, db, tr) =>
            {
                Ctx.At("read lines");
                var l1 = tr.GetObject(ResolveHandle(db, h1), OpenMode.ForWrite) as Line ?? throw Bad($"Handle {h1} is not a line.");
                var l2 = tr.GetObject(ResolveHandle(db, h2), OpenMode.ForWrite) as Line ?? throw Bad($"Handle {h2} is not a line.");
                Ctx.At("find the corner");
                Point3d? cornerOpt = IntersectLines(l1, l2);
                if (cornerOpt == null) throw Bad("The two lines are parallel: no fillet.");
                Point3d x = cornerOpt.Value;

                // Each line keeps its far end; its near end (to the corner) is replaced by the tangent point.
                bool near1Start = l1.StartPoint.DistanceTo(x) <= l1.EndPoint.DistanceTo(x);
                bool near2Start = l2.StartPoint.DistanceTo(x) <= l2.EndPoint.DistanceTo(x);
                Point3d far1 = near1Start ? l1.EndPoint : l1.StartPoint;
                Point3d far2 = near2Start ? l2.EndPoint : l2.StartPoint;
                Vector3d a = (far1 - x).GetNormal();
                Vector3d b = (far2 - x).GetNormal();
                double theta = Math.Acos(Math.Max(-1.0, Math.Min(1.0, a.DotProduct(b))));
                if (theta < 1e-6 || Math.Abs(theta - Math.PI) < 1e-6) throw Bad("The lines do not form a corner.");
                double t = r / Math.Tan(theta / 2.0);
                if (t > far1.DistanceTo(x) || t > far2.DistanceTo(x)) throw Bad("The radius is too large for these lines.");
                Point3d t1 = x + a * t;
                Point3d t2 = x + b * t;
                Vector3d bisector = (a + b).GetNormal();
                Point3d centre = x + bisector * (r / Math.Sin(theta / 2.0));

                Ctx.At("trim the lines to the tangent points");
                if (near1Start) l1.StartPoint = t1; else l1.EndPoint = t1;
                if (near2Start) l2.StartPoint = t2; else l2.EndPoint = t2;

                Ctx.At("draw the arc");
                double start = Math.Atan2((t1 - centre).Y, (t1 - centre).X);
                double end = Math.Atan2((t2 - centre).Y, (t2 - centre).X);
                double sweep = end - start;
                while (sweep < 0) sweep += 2 * Math.PI;
                while (sweep >= 2 * Math.PI) sweep -= 2 * Math.PI;
                if (sweep > Math.PI) { double tmp = start; start = end; end = tmp; }
                var arc = new Arc(centre, r, start, end);
                AddToModelSpace(db, tr, arc, l1.Layer, null);
                Log.Info("Edit", $"fillet {h1} and {h2} radius {r}");
                return new JsonObject { ["arc"] = EntityJson(arc), ["radius"] = r };
            });
        }

        private static JsonNode? TrimLine(JsonObject p)
        {
            Ctx.At("validate trim");
            string h = ReqStr(p, "handle");
            string cut = ReqStr(p, "cutting_handle");
            Point3d keep = ReqPoint(p, "keep_point");

            return WithDb((doc, db, tr) =>
            {
                Ctx.At("read lines");
                var line = tr.GetObject(ResolveHandle(db, h), OpenMode.ForWrite) as Line ?? throw Bad($"Handle {h} is not a line.");
                var cutter = tr.GetObject(ResolveHandle(db, cut), OpenMode.ForRead) as Line ?? throw Bad($"Cutting handle {cut} is not a line.");
                Ctx.At("find where the cutting line crosses");
                Point3d? xOpt = IntersectLines(line, cutter);
                if (xOpt == null) throw Bad("The cutting line is parallel: nothing to trim.");
                Point3d x = xOpt.Value;
                double len = line.Length;
                if (x.DistanceTo(line.StartPoint) > len + 1e-6 && x.DistanceTo(line.EndPoint) > len + 1e-6)
                    throw Bad("The cutting line does not cross this line.");
                Ctx.At("keep the part on the keep_point side");
                if (keep.DistanceTo(line.StartPoint) <= keep.DistanceTo(line.EndPoint)) line.EndPoint = x;
                else line.StartPoint = x;
                Log.Info("Edit", $"trim {h} at {cut}");
                return EntityJson(line);
            });
        }

        private static JsonNode? AddAssociativeHatch(JsonObject p)
        {
            Ctx.At("validate associative hatch");
            string bh = ReqStr(p, "boundary_handle");
            string pattern = (OptStr(p, "pattern") ?? "SOLID").Trim();
            double scale = OptDouble(p, "scale") ?? 1.0;
            double angle = OptDouble(p, "angle_deg") ?? 0.0;
            string? layer = OptStr(p, "layer");

            return WithDb((doc, db, tr) =>
            {
                Ctx.At("read boundary " + bh);
                var boundary = tr.GetObject(ResolveHandle(db, bh), OpenMode.ForRead) as Entity
                               ?? throw Bad($"Handle {bh} is not an entity.");
                Ctx.At("create associative hatch");
                var hatch = new Hatch();
                hatch.SetDatabaseDefaults();
                hatch.Normal = Vector3d.ZAxis;
                hatch.Elevation = 0.0;
                if (pattern.ToUpperInvariant() == "SOLID")
                    hatch.SetHatchPattern(HatchPatternType.PreDefined, "SOLID");
                else
                    hatch.SetHatchPattern(HatchPatternType.PreDefined, pattern);
                hatch.PatternScale = scale;
                hatch.PatternAngle = angle * Math.PI / 180.0;
                AddToModelSpace(db, tr, hatch, layer, null);
                Ctx.At("link the hatch to its boundary");
                hatch.Associative = true;
                hatch.AppendLoop(HatchLoopTypes.Default, new ObjectIdCollection { boundary.ObjectId });
                // Round 9: islands are inner closed boundaries; each is one more loop in the same hatch.
                if (p["island_handles"] is JsonArray islands)
                {
                    foreach (JsonNode? node in islands)
                    {
                        string ih = node?.GetValue<string>() ?? throw Bad("Each island handle must be a string.");
                        Ctx.At("add island " + ih);
                        var island = tr.GetObject(ResolveHandle(db, ih), OpenMode.ForRead) as Entity
                                     ?? throw Bad($"Island {ih} is not an entity.");
                        hatch.AppendLoop(HatchLoopTypes.Default, new ObjectIdCollection { island.ObjectId });
                    }
                }
                hatch.EvaluateHatch(true);
                Log.Info("Hatch", $"associative hatch '{pattern}' on {bh}");
                var json = EntityJson(hatch);
                json["associative"] = true;
                // Round 8 readback: the hatch's own extents. Move the boundary and read again: if the hatch
                // follows its boundary, these extents move with it.
                Ctx.At("read hatch extents");
                var ext = hatch.GeometricExtents;
                json["extents_min"] = new JsonArray(ext.MinPoint.X, ext.MinPoint.Y);
                json["extents_max"] = new JsonArray(ext.MaxPoint.X, ext.MaxPoint.Y);
                return json;
            });
        }

        private static JsonNode? AttachImage(JsonObject p)
        {
            Ctx.At("validate image");
            string path = ReqStr(p, "path");
            Point3d at = ReqPoint(p, "point");
            double width = ReqPositive(p, "width_in", 1000.0);
            string? layer = OptStr(p, "layer");
            if (!File.Exists(path)) throw new BridgeException("not_found", $"Image file not found: {path}");

            return WithDb((doc, db, tr) =>
            {
                // Round 8: use AutoCAD's own helpers for the image dictionary (RasterImageDef.GetImageDictionary and
                // CreateImageDictionary exist in acdbmgd). Hand-made dictionaries failed with eNotInDatabase.
                Ctx.At("image dictionary");
                ObjectId dictId = RasterImageDef.GetImageDictionary(db);
                if (dictId.IsNull) dictId = RasterImageDef.CreateImageDictionary(db);
                var dict = (DBDictionary)tr.GetObject(dictId, OpenMode.ForWrite);
                Ctx.At("image definition");
                // Sample order: put the new definition into the dictionary, then add it, then set its file and load it.
                var def = new RasterImageDef();
                ObjectId defId = dict.SetAt("SHIMMY_" + Guid.NewGuid().ToString("N"), def);
                tr.AddNewlyCreatedDBObject(def, true);
                def.SourceFileName = path;
                def.Load();
                Ctx.At("image entity");
                double aspect = def.Size.Y / def.Size.X;
                var img = new RasterImage { ImageDefId = defId };
                img.Orientation = new CoordinateSystem3d(at, Vector3d.XAxis * width, Vector3d.YAxis * (width * aspect));
                AddToModelSpace(db, tr, img, layer, null);
                // Note: the image-to-definition reactor is not set here; a live run must show whether the image draws.
                Log.Info("Images", $"attached image {path} at {at.X},{at.Y} width {width}");
                var json = EntityJson(img);
                json["image"] = Path.GetFileName(path);
                return json;
            });
        }
    }
}
