using System;
using System.Collections.Generic;
using System.Text.Json.Nodes;
using Autodesk.AutoCAD.ApplicationServices;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;

namespace ShimmyBridge
{
    /// <summary>
    /// Round 9 (remaining items): trim an arc at its crossing with a line; redefine a block's contents;
    /// send a raw command line (only when the server's flag is on; this file only runs what it is sent).
    /// UNVERIFIED until a live run. Circles are not trimmed yet (an arc is needed).
    /// </summary>
    internal static partial class Handlers
    {
        private static bool AngleInArc(double angle, double start, double end)
        {
            double sweep = Mod2Pi(end - start);
            double offset = Mod2Pi(angle - start);
            return offset <= sweep + 1e-9;
        }

        private static double Mod2Pi(double a)
        {
            double twoPi = 2.0 * Math.PI;
            a %= twoPi;
            if (a < 0) a += twoPi;
            return a;
        }

        private static JsonNode? TrimArcByLine(JsonObject p)
        {
            Ctx.At("validate arc trim");
            string h = ReqStr(p, "handle");
            string cut = ReqStr(p, "cutting_handle");
            Point3d keep = ReqPoint(p, "keep_point");

            return WithDb((doc, db, tr) =>
            {
                Ctx.At("read arc and line");
                var arc = tr.GetObject(ResolveHandle(db, h), OpenMode.ForWrite) as Arc ?? throw Bad($"Handle {h} is not an arc.");
                var line = tr.GetObject(ResolveHandle(db, cut), OpenMode.ForRead) as Line ?? throw Bad($"Cutting handle {cut} is not a line.");
                Point3d c = arc.Center;
                double r = arc.Radius;
                Point3d p0 = line.StartPoint;
                Vector3d d = line.EndPoint - line.StartPoint;
                Ctx.At("line and circle crossings");
                // |p0 + t*d - c|^2 = r^2, a quadratic in t.
                Vector3d f = p0 - c;
                double qa = d.DotProduct(d);
                double qb = 2.0 * f.DotProduct(d);
                double qc = f.DotProduct(f) - r * r;
                double disc = qb * qb - 4.0 * qa * qc;
                if (qa < 1e-12 || disc < 0) throw Bad("The line does not cross the arc's circle.");
                double sq = Math.Sqrt(disc);
                var crossings = new List<double>();
                foreach (double t in new[] { (-qb - sq) / (2.0 * qa), (-qb + sq) / (2.0 * qa) })
                {
                    Point3d q = p0 + d * t;
                    double ang = Math.Atan2(q.Y - c.Y, q.X - c.X);
                    if (AngleInArc(ang, arc.StartAngle, arc.EndAngle)) crossings.Add(ang);
                }
                if (crossings.Count == 0) throw Bad("The line does not cross this arc.");
                if (crossings.Count > 1) throw Bad("The line crosses the arc twice. Use a line that crosses it once.");
                double theta = crossings[0];
                Ctx.At("keep the side of the keep point");
                double phi = Math.Atan2(keep.Y - c.Y, keep.X - c.X);
                if (AngleInArc(phi, arc.StartAngle, theta))
                    arc.EndAngle = theta;     // keep start..theta
                else
                    arc.StartAngle = theta;   // keep theta..end
                Log.Info("Edit", $"trim arc {h} at {cut}");
                return EntityJson(arc);
            });
        }

        private static JsonNode? RedefineBlock(JsonObject p)
        {
            Ctx.At("validate block redefine");
            string name = ReqStr(p, "name");
            Point3d basePt = ReqPoint(p, "base_point");
            if (!(p["handles"] is JsonArray handles) || handles.Count == 0)
                throw Bad("'handles' must list at least one entity handle.");

            return WithDb((doc, db, tr) =>
            {
                Ctx.At("open block " + name);
                var bt = (BlockTable)tr.GetObject(db.BlockTableId, OpenMode.ForRead);
                if (!bt.Has(name)) throw new BridgeException("not_found", $"No block named '{name}'.");
                var btr = (BlockTableRecord)tr.GetObject(bt[name], OpenMode.ForWrite);
                if (btr.IsLayout || btr.IsAnonymous || btr.IsFromExternalReference)
                    throw Bad($"'{name}' cannot be redefined (it is a layout, anonymous or an xref).");

                Ctx.At("read the new contents");
                var sources = new List<Entity>();
                foreach (JsonNode? node in handles)
                {
                    string handle = node?.GetValue<string>() ?? throw Bad("Each handle must be a string.");
                    var src = tr.GetObject(ResolveHandle(db, handle), OpenMode.ForRead) as Entity
                              ?? throw Bad($"Handle {handle} is not an entity.");
                    sources.Add(src);
                }

                Ctx.At("erase the old contents");
                var old = new List<ObjectId>();
                foreach (ObjectId id in btr) old.Add(id);
                int erased = 0;
                foreach (ObjectId id in old)
                {
                    var e = tr.GetObject(id, OpenMode.ForWrite) as Entity;
                    if (e == null || e is AttributeDefinition) continue;
                    e.Erase();
                    erased++;
                }

                Ctx.At("add the new contents");
                foreach (Entity src in sources)
                {
                    var clone = (Entity)src.Clone();
                    btr.AppendEntity(clone);
                    tr.AddNewlyCreatedDBObject(clone, true);
                }
                btr.Origin = basePt;
                Log.Info("Blocks", $"redefined block '{name}': {erased} old, {sources.Count} new");
                return new JsonObject { ["name"] = name, ["erased"] = erased, ["entities"] = sources.Count };
            });
        }

        private static JsonNode? SendCommandLine(JsonObject p)
        {
            Ctx.At("validate command");
            string line = ReqStr(p, "command");
            Document doc = Application.DocumentManager.MdiActiveDocument;
            if (doc == null) throw new BridgeException("no_document", "No drawing is open.");
            Ctx.At("queue command line");
            doc.SendStringToExecute(line + "\n", true, false, false);
            Log.Info("Edit", "raw command queued: " + line);
            return new JsonObject { ["queued"] = line };
        }
    }
}
