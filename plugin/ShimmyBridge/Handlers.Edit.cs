using System;
using System.Collections.Generic;
using System.Text.Json.Nodes;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;

namespace ShimmyBridge
{
    /// <summary>
    /// Edit operations (todo v0.3 and v0.4 and v0.5): move, copy, rotate, scale, mirror, erase, block insert and
    /// list, and hatch on a closed polyline. Every step is traced with Ctx, so a failure names where it happened.
    /// UNVERIFIED in AutoCAD 2027 until a live run. Erase needs confirm on the server side.
    /// </summary>
    internal static partial class Handlers
    {
        private static JsonNode? TransformEntity(JsonObject p)
        {
            string handle = ReqStr(p, "handle");
            string op = (OptStr(p, "op") ?? "").Trim().ToLowerInvariant();
            return WithDb((doc, db, tr) =>
            {
                ObjectId id = ResolveHandle(db, handle);
                Ctx.At("open entity for write " + handle);
                var ent = tr.GetObject(id, OpenMode.ForWrite) as Entity
                          ?? throw Bad($"Handle {handle} is not an entity.");

                switch (op)
                {
                    case "move":
                    {
                        var d = new Vector3d(ReqDouble(p, "dx"), ReqDouble(p, "dy"), OptDouble(p, "dz") ?? 0.0);
                        Ctx.At("move by " + d.X + "," + d.Y + "," + d.Z);
                        ent.TransformBy(Matrix3d.Displacement(d));
                        return EntityJson(ent);
                    }
                    case "copy":
                    {
                        var d = new Vector3d(ReqDouble(p, "dx"), ReqDouble(p, "dy"), OptDouble(p, "dz") ?? 0.0);
                        Ctx.At("clone " + handle);
                        var clone = (Entity)ent.Clone();
                        Ctx.At("move the copy");
                        clone.TransformBy(Matrix3d.Displacement(d));
                        AddToModelSpace(db, tr, clone, null, null);
                        return EntityJson(clone);
                    }
                    case "rotate":
                    {
                        Point3d b = ReqPoint(p, "base");
                        double radians = ReqDouble(p, "angle_deg") * Math.PI / 180.0;
                        Ctx.At("rotate by " + radians.ToString("0.0000") + " rad");
                        ent.TransformBy(Matrix3d.Rotation(radians, Vector3d.ZAxis, b));
                        return EntityJson(ent);
                    }
                    case "scale":
                    {
                        Point3d b = ReqPoint(p, "base");
                        double factor = ReqPositive(p, "factor", 1e6);
                        Ctx.At("scale by " + factor);
                        ent.TransformBy(Matrix3d.Scaling(factor, b));
                        return EntityJson(ent);
                    }
                    case "mirror":
                    {
                        Point3d a = ReqPoint(p, "p1");
                        Point3d c = ReqPoint(p, "p2");
                        Ctx.At("mirror about the line through p1 and p2");
                        ent.TransformBy(Matrix3d.Mirroring(new Line3d(a, c)));
                        return EntityJson(ent);
                    }
                    case "erase":
                    {
                        Ctx.At("erase " + handle);
                        ent.Erase();
                        Log.Info("Edit", $"erased {handle}");
                        return new JsonObject { ["erased"] = handle };
                    }
                    default:
                        throw Bad("'op' must be move, copy, rotate, scale, mirror or erase.");
                }
            });
        }

        private static JsonNode? InsertBlock(JsonObject p)
        {
            string name = ReqStr(p, "name");
            Point3d at = ReqPoint(p, "point");
            double rotation = OptDouble(p, "rotation_deg") ?? 0.0;
            double sx = OptDouble(p, "scale_x") ?? 1.0;
            double sy = OptDouble(p, "scale_y") ?? sx;
            double sz = OptDouble(p, "scale_z") ?? sx;
            if (sx == 0 || sy == 0 || sz == 0) throw Bad("Scale factors cannot be zero.");
            string? layer = OptStr(p, "layer");
            Dictionary<string, string> attributes = AttributeValues(p, "attributes", required: false);

            return WithDb((doc, db, tr) =>
            {
                Ctx.At("find block " + name);
                var bt = (BlockTable)tr.GetObject(db.BlockTableId, OpenMode.ForRead);
                if (!bt.Has(name))
                {
                    throw new BridgeException("not_found", $"Block '{name}' is not in this drawing. Use list_blocks first.");
                }
                var btr = (BlockTableRecord)tr.GetObject(bt[name], OpenMode.ForRead);
                Ctx.At("create block reference");
                var br = new BlockReference(at, bt[name])
                {
                    Rotation = rotation * Math.PI / 180.0,
                    ScaleFactors = new Scale3d(sx, sy, sz),
                };
                AddToModelSpace(db, tr, br, layer, null);
                AppendAttributes(tr, btr, br, attributes);
                Log.Info("Blocks", $"inserted '{name}' at {at.X},{at.Y} rot {rotation} scale {sx},{sy},{sz} attributes {attributes.Count}");
                var json = EntityJson(br);
                json["block"] = name;
                json["attributes_set"] = attributes.Count;
                return json;
            });
        }

        private static JsonNode? ListBlocks() => WithDb((doc, db, tr) =>
        {
            Ctx.At("open block table");
            var bt = (BlockTable)tr.GetObject(db.BlockTableId, OpenMode.ForRead);
            var arr = new JsonArray();
            foreach (ObjectId id in bt)
            {
                Ctx.At("read block record");
                var btr = (BlockTableRecord)tr.GetObject(id, OpenMode.ForRead);
                // Skip anonymous and layout records (names starting with '*'), such as *Model_Space and *Paper_Space.
                if (btr.Name.StartsWith("*", StringComparison.Ordinal)) continue;
                arr.Add(new JsonObject
                {
                    ["name"] = btr.Name,
                    ["has_attributes"] = btr.HasAttributeDefinitions,
                });
            }
            return new JsonObject { ["blocks"] = arr, ["count"] = arr.Count };
        });

        private static JsonNode? AddHatch(JsonObject p)
        {
            string handle = ReqStr(p, "boundary_handle");
            string pattern = (OptStr(p, "pattern") ?? "SOLID").Trim().ToUpperInvariant();
            double scale = OptDouble(p, "scale") ?? 1.0;
            double angle = OptDouble(p, "angle_deg") ?? 0.0;
            if (scale <= 0 || scale > 1000) throw Bad("'scale' must be greater than 0 and at most 1000.");
            string? layer = OptStr(p, "layer");
            int? colour = ValidColorIndex(OptInt(p, "color_index"), allowZero: true);

            return WithDb((doc, db, tr) =>
            {
                ObjectId id = ResolveHandle(db, handle);
                Ctx.At("read boundary " + handle);
                var boundary = tr.GetObject(id, OpenMode.ForRead) as Polyline
                               ?? throw Bad($"Handle {handle} is not a polyline. Hatch needs a closed polyline boundary.");
                if (!boundary.Closed) throw Bad($"Polyline {handle} is open. Close it before hatching.");

                Ctx.At("create hatch");
                var hatch = new Hatch();
                hatch.SetDatabaseDefaults();
                hatch.Associative = false;          // associative hatch is excluded for now (see todo.md)
                hatch.Normal = Vector3d.ZAxis;
                hatch.Elevation = 0.0;
                Ctx.At("set pattern " + pattern);
                hatch.SetHatchPattern(HatchPatternType.PreDefined, pattern);
                hatch.PatternScale = scale;
                hatch.PatternAngle = angle * Math.PI / 180.0;
                Ctx.At("append boundary loop");
                var loopIds = new ObjectIdCollection { id };
                hatch.AppendLoop(HatchLoopTypes.Default, loopIds);
                Ctx.At("evaluate hatch");
                hatch.EvaluateHatch(true);
                AddToModelSpace(db, tr, hatch, layer, colour);
                Log.Info("Hatch", $"hatched {handle} with '{pattern}' scale {scale} angle {angle}");
                var json = EntityJson(hatch);
                json["pattern"] = pattern;
                return json;
            });
        }
    }
}
