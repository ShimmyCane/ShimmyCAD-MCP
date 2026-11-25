using System;
using System.Collections.Generic;
using System.Text.Json.Nodes;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;

namespace ShimmyBridge
{
    /// <summary>
    /// Returns what is drawn, with coordinates, so the server can render a PDF or check results.
    /// Each entity is described in its own try/catch: one bad entity is logged and skipped, not fatal.
    /// </summary>
    internal static partial class Handlers
    {
        private static JsonNode? GetGeometry(JsonObject p)
        {
            Ctx.At("read space argument");
            string space = (OptStr(p, "space") ?? "model").Trim();
            int limit = Math.Clamp(OptInt(p, "limit") ?? 5000, 1, 20000);

            return WithDb((doc, db, tr) =>
            {
                BlockTableRecord btr;
                Layout? layout = null;
                if (string.Equals(space, "model", StringComparison.OrdinalIgnoreCase))
                {
                    Ctx.At("open model space");
                    var bt = (BlockTable)tr.GetObject(db.BlockTableId, OpenMode.ForRead);
                    btr = (BlockTableRecord)tr.GetObject(bt[BlockTableRecord.ModelSpace], OpenMode.ForRead);
                }
                else
                {
                    Ctx.At("open paper space " + space);
                    layout = FindLayout(db, tr, space);
                    btr = (BlockTableRecord)tr.GetObject(layout.BlockTableRecordId, OpenMode.ForRead);
                }

                var items = new JsonArray();
                var skipped = new JsonObject();
                int errors = 0;
                Ctx.At("walk entities in " + space);
                foreach (ObjectId id in btr)
                {
                    if (items.Count >= limit) break;
                    Entity? ent = null;
                    try
                    {
                        ent = tr.GetObject(id, OpenMode.ForRead) as Entity;
                        if (ent == null) continue;
                        JsonObject? described = Describe(ent);
                        if (described != null)
                        {
                            items.Add(described);
                        }
                        else
                        {
                            string kind = ent.GetRXClass().DxfName;
                            skipped[kind] = (skipped[kind]?.GetValue<int>() ?? 0) + 1;
                        }
                    }
                    catch (Exception ex)
                    {
                        errors++;
                        string where = ent == null ? "unknown" : ent.GetRXClass().DxfName + " " + ent.Handle;
                        Log.Warn("Geometry", $"could not describe {where} at step '{Ctx.Step}': {ex.Message}", ex);
                    }
                }

                if (errors > 0) Log.Warn("Geometry", $"{errors} entit(ies) could not be described; see log");
                var result = new JsonObject
                {
                    ["space"] = space,
                    ["items"] = items,
                    ["count"] = items.Count,
                    ["skipped_types"] = skipped,
                    ["entity_errors"] = errors,
                };
                if (layout != null)
                {
                    Ctx.At("read paper size of " + space);
                    var paper = layout.PlotPaperSize;
                    // PlotPaperSize is a Point2d here: X is the width, Y the height, in inches.
                    result["paper_size"] = new JsonObject { ["width"] = paper.X, ["height"] = paper.Y };
                }
                return result;
            });
        }

        /// <summary>Describes one entity with coordinates. Returns null for types we do not render.</summary>
        private static JsonObject? Describe(Entity ent)
        {
            string handle = ent.Handle.ToString();
            string layer = ent.Layer;
            int color = ent.ColorIndex;

            switch (ent)
            {
                case Line l:
                    return new JsonObject
                    {
                        ["type"] = "line", ["handle"] = handle, ["layer"] = layer, ["color_index"] = color,
                        ["start"] = PointJson(l.StartPoint), ["end"] = PointJson(l.EndPoint),
                    };

                case Polyline pl:
                    var verts = new JsonArray();
                    for (int i = 0; i < pl.NumberOfVertices; i++)
                    {
                        Point2d pt = pl.GetPoint2dAt(i);
                        verts.Add(new JsonArray { pt.X, pt.Y, pl.GetBulgeAt(i) });
                    }
                    return new JsonObject
                    {
                        ["type"] = "polyline", ["handle"] = handle, ["layer"] = layer, ["color_index"] = color,
                        ["closed"] = pl.Closed, ["vertices"] = verts,
                    };

                case Circle c:
                    return new JsonObject
                    {
                        ["type"] = "circle", ["handle"] = handle, ["layer"] = layer, ["color_index"] = color,
                        ["center"] = PointJson(c.Center), ["radius"] = c.Radius,
                    };

                case Arc a:
                    return new JsonObject
                    {
                        ["type"] = "arc", ["handle"] = handle, ["layer"] = layer, ["color_index"] = color,
                        ["center"] = PointJson(a.Center), ["radius"] = a.Radius,
                        ["start_angle"] = a.StartAngle, ["end_angle"] = a.EndAngle,
                    };

                case DBText t:
                    return new JsonObject
                    {
                        ["type"] = "text", ["handle"] = handle, ["layer"] = layer, ["color_index"] = color,
                        ["position"] = PointJson(t.Position), ["height"] = t.Height,
                        ["rotation"] = t.Rotation, ["text"] = t.TextString,
                    };

                case MText m:
                    return new JsonObject
                    {
                        ["type"] = "mtext", ["handle"] = handle, ["layer"] = layer, ["color_index"] = color,
                        ["position"] = PointJson(m.Location), ["height"] = m.TextHeight, ["text"] = m.Contents,
                    };

                case AlignedDimension d:
                    return new JsonObject
                    {
                        ["type"] = "dimension", ["handle"] = handle, ["layer"] = layer, ["color_index"] = color,
                        ["xline1"] = PointJson(d.XLine1Point), ["xline2"] = PointJson(d.XLine2Point),
                        ["dim_line"] = PointJson(d.DimLinePoint),
                        ["measurement"] = d.Measurement, ["text"] = d.DimensionText,
                    };

                case Viewport vp:
                    return new JsonObject
                    {
                        ["type"] = "viewport", ["handle"] = handle, ["layer"] = layer, ["color_index"] = color,
                        ["center"] = PointJson(vp.CenterPoint), ["width"] = vp.Width, ["height"] = vp.Height,
                        ["on"] = vp.On,
                        ["number"] = vp.Number,
                        ["view_center"] = new JsonArray { vp.ViewCenter.X, vp.ViewCenter.Y },
                        ["view_height"] = vp.ViewHeight,
                        ["custom_scale"] = vp.CustomScale,
                    };

                default:
                    return null;
            }
        }

        private static JsonNode? AddText(JsonObject p)
        {
            Point3d pt = ReqPoint(p, "point");
            string text = OptStr(p, "text") ?? "";
            double height = OptDouble(p, "height") ?? 0.25;
            string? layer = OptStr(p, "layer");
            int? colorIndex = ValidColorIndex(OptInt(p, "color_index"), allowZero: true);

            return WithDb((doc, db, tr) =>
            {
                Ctx.At("create DBText entity");
                var dbt = new DBText();
                dbt.SetDatabaseDefaults(db);
                dbt.Position = pt;
                dbt.TextString = text;
                dbt.Height = height;
                string? style = OptStr(p, "style");
                if (style != null) dbt.TextStyleId = ResolveTextStyleId(db, tr, style);

                Ctx.At("add to model space");
                AddToModelSpace(db, tr, dbt, layer, colorIndex);

                return EntityJson(dbt);
            });
        }
    }
}
