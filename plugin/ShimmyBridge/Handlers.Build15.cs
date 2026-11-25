using System;
using System.Collections.Generic;
using System.Text.Json.Nodes;
using Autodesk.AutoCAD.ApplicationServices;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;

namespace ShimmyBridge
{
    /// <summary>
    /// Round 17: query an object's properties; select (or deselect) objects by properties (layer, colour, type,
    /// linetype, lineweight). UNVERIFIED until a live run.
    /// </summary>
    internal static partial class Handlers
    {
        /// <summary>A property filter from the request; null fields do not filter.</summary>
        private sealed class PropFilter
        {
            public string? Dxf;
            public string? Layer;
            public int? Color;
            public string? Linetype;
            public int? Lineweight;

            public bool Matches(Entity ent)
            {
                if (Dxf != null && !string.Equals(ent.GetRXClass().DxfName, Dxf, StringComparison.OrdinalIgnoreCase)) return false;
                if (Layer != null && !string.Equals(ent.Layer, Layer, StringComparison.OrdinalIgnoreCase)) return false;
                if (Color != null && ent.ColorIndex != Color.Value) return false;
                if (Linetype != null && !string.Equals(ent.Linetype, Linetype, StringComparison.OrdinalIgnoreCase)) return false;
                if (Lineweight != null && (int)ent.LineWeight != Lineweight.Value) return false;
                return true;
            }

            public bool Any => Dxf != null || Layer != null || Color != null || Linetype != null || Lineweight != null;
        }

        private static PropFilter ReadFilter(JsonObject p)
        {
            return new PropFilter
            {
                Dxf = ResolveType(OptStr(p, "type")),
                Layer = OptStr(p, "layer"),
                Color = OptDouble(p, "color") is double c ? (int)c : (int?)null,
                Linetype = OptStr(p, "linetype"),
                Lineweight = OptDouble(p, "lineweight") is double w ? (int)w : (int?)null,
            };
        }

        private static JsonNode? QueryProperties(JsonObject p)
        {
            Ctx.At("validate query");
            string h = ReqStr(p, "handle");
            return WithDb((doc, db, tr) =>
            {
                Ctx.At("read properties of " + h);
                var ent = tr.GetObject(ResolveHandle(db, h), OpenMode.ForRead) as Entity
                          ?? throw Bad($"Handle {h} is not an entity.");
                var json = new JsonObject
                {
                    ["handle"] = h,
                    ["type"] = ent.GetRXClass().DxfName,
                    ["layer"] = ent.Layer,
                    ["color"] = ent.ColorIndex,
                    ["linetype"] = ent.Linetype,
                    ["linetype_scale"] = ent.LinetypeScale,
                    ["lineweight"] = (int)ent.LineWeight,
                    ["visible"] = ent.Visible,
                };
                try
                {
                    Extents3d ext = ent.GeometricExtents;
                    json["min"] = new JsonArray(ext.MinPoint.X, ext.MinPoint.Y, ext.MinPoint.Z);
                    json["max"] = new JsonArray(ext.MaxPoint.X, ext.MaxPoint.Y, ext.MaxPoint.Z);
                }
                catch (Autodesk.AutoCAD.Runtime.Exception) { }
                return json;
            });
        }

        /// <summary>Every object in model space that matches the properties (layer, colour, type, linetype, lineweight).</summary>
        private static JsonNode? SelectByProperties(JsonObject p)
        {
            Ctx.At("validate select by properties");
            PropFilter f = ReadFilter(p);
            if (!f.Any) throw Bad("Give at least one property: type, layer, color, linetype or lineweight.");
            return WithDb((doc, db, tr) =>
            {
                Ctx.At("scan model space");
                var bt = (BlockTable)tr.GetObject(db.BlockTableId, OpenMode.ForRead);
                var ms = (BlockTableRecord)tr.GetObject(bt[BlockTableRecord.ModelSpace], OpenMode.ForRead);
                var handles = new JsonArray();
                int count = 0;
                foreach (ObjectId id in ms)
                {
                    if (!(tr.GetObject(id, OpenMode.ForRead) is Entity ent)) continue;
                    if (!f.Matches(ent)) continue;
                    handles.Add(ent.Handle.ToString());
                    count++;
                }
                Log.Info("Edit", $"select by properties: {count} object(s)");
                return new JsonObject { ["count"] = count, ["handles"] = handles };
            });
        }

        /// <summary>Remove from a list of handles every object that matches the properties; the rest are kept.</summary>
        private static JsonNode? Deselect(JsonObject p)
        {
            Ctx.At("validate deselect");
            if (!(p["handles"] is JsonArray hs) || hs.Count == 0) throw Bad("'handles' must list the objects to deselect from.");
            PropFilter f = ReadFilter(p);
            if (!f.Any) throw Bad("Give at least one property to remove: type, layer, color, linetype or lineweight.");
            return WithDb((doc, db, tr) =>
            {
                var kept = new JsonArray();
                int removed = 0;
                foreach (JsonNode? n in hs)
                {
                    string h = n?.GetValue<string>() ?? throw Bad("Each handle must be a string.");
                    Ctx.At("check " + h);
                    var ent = tr.GetObject(ResolveHandle(db, h), OpenMode.ForRead) as Entity;
                    if (ent != null && f.Matches(ent)) { removed++; continue; }
                    kept.Add(h);
                }
                return new JsonObject { ["removed"] = removed, ["kept"] = kept.Count, ["handles"] = kept };
            });
        }
    }
}
