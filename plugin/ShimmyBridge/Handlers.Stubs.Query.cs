#if !NOSTUBS
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.Json.Nodes;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;

namespace ShimmyBridge
{
    /// <summary>UNTESTED STUBS: blocks, xrefs, export, measuring, views. See Handlers.Stubs.cs and docs/STUBS.md.</summary>
    internal static partial class Handlers
    {
        /// <summary>A new file path for an export: must end as given, sit in an existing folder, and not exist yet.</summary>
        private static string NewFilePath(JsonObject p, string suffix)
        {
            string path = ReqStr(p, "path");
            if (!path.EndsWith(suffix, StringComparison.OrdinalIgnoreCase)) throw Bad($"path must end in {suffix}.");
            string? dir = Path.GetDirectoryName(path);
            if (string.IsNullOrEmpty(dir) || !Directory.Exists(dir)) throw new BridgeException("not_found", $"The folder does not exist: {dir}");
            if (File.Exists(path)) throw new BridgeException("already_exists", $"{Path.GetFileName(path)} already exists. Choose a new name; nothing is overwritten.");
            return path;
        }

        private static JsonNode? StubQuery(string method, JsonObject p)
        {
            switch (method)
            {
                case "block_counts":
                {
                    return WithDb((doc, db, tr) =>
                    {
                        var counts = new SortedDictionary<string, int>(StringComparer.OrdinalIgnoreCase);
                        foreach (Entity e in ModelEntities(db, tr, "INSERT", null, int.MaxValue))
                        {
                            var br = (BlockReference)e;
                            string name = br.IsDynamicBlock
                                ? ((BlockTableRecord)tr.GetObject(br.DynamicBlockTableRecord, OpenMode.ForRead)).Name : br.Name;
                            counts[name] = counts.TryGetValue(name, out int n) ? n + 1 : 1;
                        }
                        var arr = new JsonArray();
                        foreach (var kv in counts) arr.Add(new JsonObject { ["block"] = kv.Key, ["count"] = kv.Value });
                        return new JsonObject { ["blocks"] = arr, ["kinds"] = arr.Count, ["note"] = "Model space inserts only; nested blocks are not counted." };
                    });
                }
                case "rename_block":
                {
                    string oldName = ReqStr(p, "name"), to = ValidLayerName(ReqStr(p, "new_name"));
                    return WithDb((doc, db, tr) =>
                    {
                        var bt = (BlockTable)tr.GetObject(db.BlockTableId, OpenMode.ForRead);
                        if (!bt.Has(oldName)) throw new BridgeException("not_found", $"No block named '{oldName}'.");
                        if (bt.Has(to)) throw new BridgeException("already_exists", $"A block named '{to}' already exists.");
                        var rec = (BlockTableRecord)tr.GetObject(bt[oldName], OpenMode.ForWrite);
                        if (rec.IsLayout || rec.IsAnonymous || rec.IsFromExternalReference) throw Bad("That block cannot be renamed (layout, anonymous or xref).");
                        rec.Name = to;
                        return new JsonObject { ["renamed"] = oldName, ["to"] = to };
                    });
                }
                case "dynamic_block_properties":
                {
                    string handle = ReqStr(p, "handle");
                    return WithDb((doc, db, tr) =>
                    {
                        var br = tr.GetObject(ResolveHandle(db, handle), OpenMode.ForRead) as BlockReference ?? throw Bad("That handle is not a block reference.");
                        if (!br.IsDynamicBlock) throw Bad("That block is not a dynamic block.");
                        var arr = new JsonArray();
                        foreach (DynamicBlockReferenceProperty prop in br.DynamicBlockReferencePropertyCollection)
                        {
                            var allowed = new JsonArray();
                            try { foreach (object o in prop.GetAllowedValues()) allowed.Add(o?.ToString()); } catch { /* none listed */ }
                            arr.Add(new JsonObject { ["name"] = prop.PropertyName, ["value"] = prop.Value?.ToString(),
                                ["read_only"] = prop.ReadOnly, ["allowed_values"] = allowed });
                        }
                        return new JsonObject { ["properties"] = arr, ["count"] = arr.Count };
                    });
                }
                case "set_dynamic_block_property":
                {
                    string handle = ReqStr(p, "handle"), name = ReqStr(p, "name"), value = ReqStr(p, "value");
                    return WithDb((doc, db, tr) =>
                    {
                        var br = tr.GetObject(ResolveHandle(db, handle), OpenMode.ForWrite) as BlockReference ?? throw Bad("That handle is not a block reference.");
                        foreach (DynamicBlockReferenceProperty prop in br.DynamicBlockReferencePropertyCollection)
                        {
                            if (!string.Equals(prop.PropertyName, name, StringComparison.OrdinalIgnoreCase)) continue;
                            if (prop.ReadOnly) throw Bad($"Property '{name}' is read only.");
                            object was = prop.Value;
                            prop.Value = Convert.ChangeType(value, was.GetType(), System.Globalization.CultureInfo.InvariantCulture);
                            return new JsonObject { ["property"] = prop.PropertyName, ["was"] = was.ToString(), ["now"] = prop.Value?.ToString() };
                        }
                        throw new BridgeException("not_found", $"No dynamic property '{name}'. Use dynamic_block_properties to list them.");
                    });
                }
                case "list_xrefs":
                {
                    return WithDb((doc, db, tr) =>
                    {
                        var arr = new JsonArray();
                        foreach (ObjectId id in (BlockTable)tr.GetObject(db.BlockTableId, OpenMode.ForRead))
                        {
                            var b = (BlockTableRecord)tr.GetObject(id, OpenMode.ForRead);
                            if (!b.IsFromExternalReference) continue;
                            arr.Add(new JsonObject { ["name"] = b.Name, ["path"] = b.PathName, ["status"] = b.XrefStatus.ToString(),
                                ["overlay"] = b.IsFromOverlayReference, ["file_exists"] = File.Exists(b.PathName) });
                        }
                        return new JsonObject { ["xrefs"] = arr, ["count"] = arr.Count };
                    });
                }
                case "set_xref_path":
                {
                    string name = ReqStr(p, "name"), path = ReqStr(p, "path");
                    if (!path.EndsWith(".dwg", StringComparison.OrdinalIgnoreCase) || !File.Exists(path)) throw new BridgeException("not_found", $"Not found, or not a .dwg: {path}");
                    return WithDb((doc, db, tr) =>
                    {
                        var bt = (BlockTable)tr.GetObject(db.BlockTableId, OpenMode.ForRead);
                        if (!bt.Has(name)) throw new BridgeException("not_found", $"No xref named '{name}'.");
                        var rec = (BlockTableRecord)tr.GetObject(bt[name], OpenMode.ForWrite);
                        if (!rec.IsFromExternalReference) throw Bad($"'{name}' is not an xref.");
                        string was = rec.PathName;
                        rec.PathName = path;
                        return new JsonObject { ["xref"] = name, ["was"] = was, ["now"] = path, ["note"] = "Reload the xref to see the change." };
                    });
                }
                case "export_dwg_copy":
                {
                    string path = NewFilePath(p, ".dwg");
                    Point3d basePt = p["base_point"] != null ? ReqPoint(p, "base_point") : Point3d.Origin;
                    return WithDb((doc, db, tr) =>
                    {
                        var ids = HandleIds(db, p, "handles");
                        using (var target = new Database(true, true))
                        {
                            db.Wblock(target, new ObjectIdCollection(ids.ToArray()), basePt, DuplicateRecordCloning.Replace);
                            target.SaveAs(path, DwgVersion.Current);
                        }
                        return new JsonObject { ["file"] = path, ["entities"] = ids.Count, ["file_exists"] = File.Exists(path) };
                    });
                }
                case "export_dxf":
                {
                    string path = NewFilePath(p, ".dxf");
                    int precision = Math.Clamp(OptInt(p, "precision") ?? 16, 0, 16);
                    return WithDb((doc, db, tr) =>
                    {
                        db.DxfOut(path, precision, DwgVersion.Current);
                        return new JsonObject { ["file"] = path, ["file_exists"] = File.Exists(path), ["note"] = "Writes the drawing as it is now, saved or not." };
                    });
                }
                case "entity_measure":
                {
                    string handle = ReqStr(p, "handle");
                    return WithDb((doc, db, tr) =>
                    {
                        var ent = OpenEntity(tr, ResolveHandle(db, handle), false);
                        var r = new JsonObject { ["handle"] = handle, ["type"] = ent.GetRXClass().DxfName };
                        if (ent is Curve c)
                        {
                            r["length"] = CurveLength(c);
                            try { r["area"] = c.Area; } catch { r["area"] = null; }   // open curves have no area
                        }
                        else if (ent is Hatch h) r["area"] = h.Area;
                        else if (ent is Region g) r["area"] = g.Area;
                        try { var b = ent.GeometricExtents; r["min"] = PointJson(b.MinPoint); r["max"] = PointJson(b.MaxPoint); } catch { /* no extents */ }
                        return r;
                    });
                }
                case "measure_distance":
                {
                    Point3d a = ReqPoint(p, "p1"), b = ReqPoint(p, "p2");
                    Vector3d d = b - a;
                    StubHandled = true;
                    return new JsonObject { ["distance"] = a.DistanceTo(b), ["dx"] = d.X, ["dy"] = d.Y, ["dz"] = d.Z,
                        ["angle_deg"] = Math.Atan2(d.Y, d.X) * 180.0 / Math.PI };
                }
                case "save_view":
                case "restore_view":
                case "list_views":
                {
                    string? name = method == "list_views" ? null : ReqStr(p, "name");
                    return WithDb((doc, db, tr) =>
                    {
                        var vt = (ViewTable)tr.GetObject(db.ViewTableId, method == "save_view" ? OpenMode.ForWrite : OpenMode.ForRead);
                        if (method == "list_views")
                        {
                            var arr = new JsonArray();
                            foreach (ObjectId id in vt) arr.Add(((ViewTableRecord)tr.GetObject(id, OpenMode.ForRead)).Name);
                            return new JsonObject { ["views"] = arr, ["count"] = arr.Count };
                        }
                        if (method == "restore_view")
                        {
                            if (!vt.Has(name!)) throw new BridgeException("not_found", $"No saved view '{name}'.");
                            doc.Editor.SetCurrentView((ViewTableRecord)tr.GetObject(vt[name!], OpenMode.ForRead));
                            return new JsonObject { ["restored"] = name };
                        }
                        if (vt.Has(name!)) ((ViewTableRecord)tr.GetObject(vt[name!], OpenMode.ForWrite)).Erase();
                        ViewTableRecord rec = doc.Editor.GetCurrentView();
                        rec.Name = name!;
                        vt.Add(rec);
                        tr.AddNewlyCreatedDBObject(rec, true);
                        return new JsonObject { ["saved"] = name };
                    });
                }
                default:
                    return null;
            }
        }
    }
}
#endif
