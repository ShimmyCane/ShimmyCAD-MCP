#if !NOSTUBS
using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using System.Text.Json.Nodes;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;

namespace ShimmyBridge
{
    /// <summary>UNTESTED STUBS: editing. See Handlers.Stubs.cs and docs/STUBS.md.</summary>
    internal static partial class Handlers
    {
        private static List<ObjectId> HandleIds(Database db, JsonObject p, string key, int min = 1, int max = 5000)
        {
            var arr = p[key] as JsonArray ?? throw Bad($"'{key}' must be a list of handles.");
            if (arr.Count < min || arr.Count > max) throw Bad($"'{key}' needs {min} to {max} handles.");
            return arr.Select(n => ResolveHandle(db, n?.ToString() ?? "")).ToList();
        }

        private static Entity OpenEntity(Transaction tr, ObjectId id, bool write) =>
            tr.GetObject(id, write ? OpenMode.ForWrite : OpenMode.ForRead) as Entity
            ?? throw Bad("That handle is not an entity.");

        private static double CurveLength(Curve c) =>
            c.GetDistanceAtParameter(c.EndParam) - c.GetDistanceAtParameter(c.StartParam);

        private static JsonNode? StubEdit(string method, JsonObject p)
        {
            switch (method)
            {
                case "explode_entity":
                {
                    string handle = ReqStr(p, "handle");
                    return WithDb((doc, db, tr) =>
                    {
                        var ent = OpenEntity(tr, ResolveHandle(db, handle), true);
                        var parts = new DBObjectCollection();
                        ent.Explode(parts);
                        var owner = (BlockTableRecord)tr.GetObject(ent.OwnerId, OpenMode.ForWrite);
                        var made = new JsonArray();
                        foreach (DBObject o in parts)
                        {
                            var part = (Entity)o;
                            owner.AppendEntity(part);
                            tr.AddNewlyCreatedDBObject(part, true);
                            made.Add(EntityJson(part));
                        }
                        ent.Erase();
                        return new JsonObject { ["exploded"] = handle, ["parts"] = made, ["count"] = made.Count };
                    });
                }
                case "join_entities":
                {
                    return WithDb((doc, db, tr) =>
                    {
                        var ids = HandleIds(db, p, "handles", 2);
                        var first = tr.GetObject(ids[0], OpenMode.ForWrite);
                        var pl = first as Polyline ?? throw Bad("The first handle must be a polyline. Convert it with polyline_edit op=convert first.");
                        var others = new List<Entity>();
                        for (int i = 1; i < ids.Count; i++) others.Add(OpenEntity(tr, ids[i], true));
                        pl.JoinEntities(others.ToArray());
                        foreach (Entity e in others) if (!e.IsErased) e.Erase();
                        return EntityJson(pl);
                    });
                }
                case "lengthen_line":
                {
                    string handle = ReqStr(p, "handle");
                    double delta = ReqDouble(p, "delta");               // positive grows, negative shortens
                    bool atStart = string.Equals(OptStr(p, "end"), "start", StringComparison.OrdinalIgnoreCase);
                    return WithDb((doc, db, tr) =>
                    {
                        var line = OpenEntity(tr, ResolveHandle(db, handle), true) as Line ?? throw Bad("Only a line can be lengthened by this stub.");
                        Vector3d dir = (line.EndPoint - line.StartPoint).GetNormal();
                        if (line.Length + delta <= 1e-9) throw Bad("That would make the line zero length or less.");
                        if (atStart) line.StartPoint = line.StartPoint - dir * delta; else line.EndPoint = line.EndPoint + dir * delta;
                        return EntityJson(line);
                    });
                }
                case "divide_curve":
                case "measure_curve":
                {
                    string handle = ReqStr(p, "handle");
                    string? layer = OptStr(p, "layer");
                    return WithDb((doc, db, tr) =>
                    {
                        var c = OpenEntity(tr, ResolveHandle(db, handle), false) as Curve ?? throw Bad("That entity is not a curve.");
                        double total = CurveLength(c), start = c.GetDistanceAtParameter(c.StartParam);
                        var dists = new List<double>();
                        if (method == "divide_curve")
                        {
                            int n = (int)ReqDouble(p, "segments");
                            if (n < 2 || n > 5000) throw Bad("segments must be 2 to 5000.");
                            for (int i = 1; i < n; i++) dists.Add(total * i / n);
                        }
                        else
                        {
                            double step = ReqPositive(p, "interval", 1e6);
                            if (total / step > 5000) throw Bad("That would place more than 5000 points.");
                            for (double d = step; d < total - 1e-9; d += step) dists.Add(d);
                        }
                        var made = new JsonArray();
                        foreach (double d in dists)
                        {
                            var pt = new DBPoint(c.GetPointAtDist(start + d));
                            AddToModelSpace(db, tr, pt, layer, null);
                            made.Add(EntityJson(pt));
                        }
                        return new JsonObject { ["points"] = made, ["count"] = made.Count, ["curve_length"] = total };
                    });
                }
                case "polyline_edit":
                {
                    string handle = ReqStr(p, "handle");
                    string op = (OptStr(p, "op") ?? "").ToLowerInvariant();
                    return WithDb((doc, db, tr) =>
                    {
                        var id = ResolveHandle(db, handle);
                        if (op == "convert")
                        {
                            // Line or arc to polyline. The member name is from memory: checked at run time.
                            var src = OpenEntity(tr, id, true);
                            var owner = (BlockTableRecord)tr.GetObject(src.OwnerId, OpenMode.ForWrite);
                            var np = new Polyline();
                            dynamic dp = np;
                            dp.ConvertFrom(src, false);
                            owner.AppendEntity(np);
                            tr.AddNewlyCreatedDBObject(np, true);
                            src.Erase();
                            return EntityJson(np);
                        }
                        var pl = OpenEntity(tr, id, true) as Polyline ?? throw Bad("That entity is not a lightweight polyline.");
                        switch (op)
                        {
                            case "close": pl.Closed = true; break;
                            case "open": pl.Closed = false; break;
                            case "reverse": pl.ReverseCurve(); break;
                            case "width": pl.ConstantWidth = ReqDouble(p, "width"); break;
                            default: throw Bad("op must be close, open, reverse, width or convert.");
                        }
                        return EntityJson(pl);
                    });
                }
                case "set_properties":
                {
                    string handle = ReqStr(p, "handle");
                    string? layer = OptStr(p, "layer"), linetype = OptStr(p, "linetype");
                    int? colour = ValidColorIndex(OptInt(p, "color_index"), allowZero: true);
                    int? weight = OptInt(p, "lineweight_hundredths_mm");
                    double? scale = OptDouble(p, "linetype_scale");
                    return WithDb((doc, db, tr) =>
                    {
                        var ent = OpenEntity(tr, ResolveHandle(db, handle), true);
                        var changed = new JsonArray();
                        if (layer != null)
                        {
                            var lt = (LayerTable)tr.GetObject(db.LayerTableId, OpenMode.ForRead);
                            if (!lt.Has(layer)) throw new BridgeException("not_found", $"Layer '{layer}' does not exist.");
                            ent.Layer = layer; changed.Add("layer");
                        }
                        if (linetype != null)
                        {
                            var ltt = (LinetypeTable)tr.GetObject(db.LinetypeTableId, OpenMode.ForRead);
                            if (!ltt.Has(linetype)) throw new BridgeException("not_found", $"Linetype '{linetype}' is not loaded.");
                            ent.Linetype = linetype; changed.Add("linetype");
                        }
                        if (colour.HasValue) { ent.ColorIndex = (short)colour.Value; changed.Add("color_index"); }
                        if (weight.HasValue) { ent.LineWeight = (LineWeight)weight.Value; changed.Add("lineweight"); }
                        if (scale.HasValue) { ent.LinetypeScale = scale.Value; changed.Add("linetype_scale"); }
                        if (changed.Count == 0) throw Bad("Nothing to change: give layer, linetype, color_index, lineweight_hundredths_mm or linetype_scale.");
                        return new JsonObject { ["handle"] = handle, ["changed"] = changed };
                    });
                }
                case "draw_order":
                {
                    string op = (OptStr(p, "op") ?? "").ToLowerInvariant();
                    return WithDb((doc, db, tr) =>
                    {
                        var ids = HandleIds(db, p, "handles");
                        var owner = (BlockTableRecord)tr.GetObject(OpenEntity(tr, ids[0], false).OwnerId, OpenMode.ForRead);
                        var dot = (DrawOrderTable)tr.GetObject(owner.DrawOrderTableId, OpenMode.ForWrite);
                        var coll = new ObjectIdCollection(ids.ToArray());
                        switch (op)
                        {
                            case "top": dot.MoveToTop(coll); break;
                            case "bottom": dot.MoveToBottom(coll); break;
                            case "above": dot.MoveAbove(coll, ResolveHandle(db, ReqStr(p, "target"))); break;
                            case "below": dot.MoveBelow(coll, ResolveHandle(db, ReqStr(p, "target"))); break;
                            default: throw Bad("op must be top, bottom, above or below.");
                        }
                        return new JsonObject { ["moved"] = ids.Count, ["op"] = op };
                    });
                }
                case "group_entities":
                {
                    string name = ReqStr(p, "name");
                    return WithDb((doc, db, tr) =>
                    {
                        var ids = HandleIds(db, p, "handles");
                        var groups = (DBDictionary)tr.GetObject(db.GroupDictionaryId, OpenMode.ForWrite);
                        if (groups.Contains(name)) throw new BridgeException("already_exists", $"A group named '{name}' already exists.");
                        var g = new Group(name, true);
                        groups.SetAt(name, g);
                        tr.AddNewlyCreatedDBObject(g, true);
                        foreach (ObjectId id in ids) g.Append(id);
                        return new JsonObject { ["group"] = name, ["members"] = ids.Count };
                    });
                }
                case "ungroup":
                {
                    string name = ReqStr(p, "name");
                    return WithDb((doc, db, tr) =>
                    {
                        var groups = (DBDictionary)tr.GetObject(db.GroupDictionaryId, OpenMode.ForRead);
                        if (!groups.Contains(name)) throw new BridgeException("not_found", $"No group named '{name}'.");
                        ((Group)tr.GetObject(groups.GetAt(name), OpenMode.ForWrite)).Erase();
                        return new JsonObject { ["ungrouped"] = name, ["note"] = "The entities stay; only the group is removed." };
                    });
                }
                case "list_groups":
                {
                    return WithDb((doc, db, tr) =>
                    {
                        var groups = (DBDictionary)tr.GetObject(db.GroupDictionaryId, OpenMode.ForRead);
                        var arr = new JsonArray();
                        foreach (DBDictionaryEntry e in groups)
                        {
                            var g = (Group)tr.GetObject(e.Value, OpenMode.ForRead);
                            arr.Add(new JsonObject { ["name"] = e.Key, ["members"] = g.NumEntities });
                        }
                        return new JsonObject { ["groups"] = arr, ["count"] = arr.Count };
                    });
                }
                case "purge_unused":
                {
                    bool dryRun = OptBool(p, "dry_run") ?? true;
                    return WithDb((doc, db, tr) =>
                    {
                        var found = new JsonObject();
                        int total = 0;
                        foreach (string kind in new[] { "layers", "blocks", "linetypes", "text_styles", "dim_styles" })
                        {
                            ObjectId tableId = kind switch
                            {
                                "layers" => db.LayerTableId, "blocks" => db.BlockTableId, "linetypes" => db.LinetypeTableId,
                                "text_styles" => db.TextStyleTableId, _ => db.DimStyleTableId,
                            };
                            var candidates = new ObjectIdCollection();
                            foreach (ObjectId id in (SymbolTable)tr.GetObject(tableId, OpenMode.ForRead))
                            {
                                if (kind == "blocks" && tr.GetObject(id, OpenMode.ForRead) is BlockTableRecord b &&
                                    (b.IsLayout || b.IsAnonymous || b.Name.StartsWith("*"))) continue;
                                candidates.Add(id);
                            }
                            // Database.Purge takes the candidates and leaves only those nothing uses.
                            MethodInfo? purge = typeof(Database).GetMethod("Purge", new[] { typeof(ObjectIdCollection) });
                            if (purge == null) throw new BridgeException("not_supported", "Database.Purge was not found in this AutoCAD.");
                            object? ret = purge.Invoke(db, new object[] { candidates });
                            var unused = ret as ObjectIdCollection ?? candidates;
                            var names = new JsonArray();
                            foreach (ObjectId id in unused)
                            {
                                var rec = (SymbolTableRecord)tr.GetObject(id, dryRun ? OpenMode.ForRead : OpenMode.ForWrite);
                                names.Add(rec.Name);
                                if (!dryRun) rec.Erase();
                            }
                            found[kind] = names;
                            total += names.Count;
                        }
                        return new JsonObject { ["dry_run"] = dryRun, ["unused"] = found, ["count"] = total,
                            ["note"] = dryRun ? "Nothing was removed. Run again with dry_run=false." : "Removed. One pass only: run again to catch items that were used by what was just removed." };
                    });
                }
                case "find_replace_text":
                {
                    string find = ReqStr(p, "find");
                    string replace = OptStr(p, "replace") ?? "";
                    bool dryRun = OptBool(p, "dry_run") ?? true;
                    var cmp = (OptBool(p, "case_sensitive") ?? false) ? StringComparison.Ordinal : StringComparison.OrdinalIgnoreCase;
                    string? layer = OptStr(p, "layer");
                    if (find.Length == 0) throw Bad("find must not be empty.");
                    return WithDb((doc, db, tr) =>
                    {
                        int hits = 0;
                        var samples = new JsonArray();
                        foreach (Entity e in ModelEntities(db, tr, null, layer, int.MaxValue))
                        {
                            string? text = e is DBText t ? t.TextString : e is MText m ? m.Contents : null;
                            if (text == null || text.IndexOf(find, cmp) < 0) continue;
                            hits++;
                            if (samples.Count < 10) samples.Add(new JsonObject { ["handle"] = e.Handle.ToString(), ["text"] = text });
                            if (dryRun) continue;
                            var w = (Entity)tr.GetObject(e.ObjectId, OpenMode.ForWrite);
                            string next = ReplaceText(text, find, replace, cmp);
                            if (w is DBText wt) wt.TextString = next; else if (w is MText wm) wm.Contents = next;
                        }
                        return new JsonObject { ["dry_run"] = dryRun, ["matches"] = hits, ["samples"] = samples,
                            ["note"] = "Single-line and multiline text in model space only. Attributes, tables, dimensions and layouts are not searched." };
                    });
                }
                case "scale_to_length":
                {
                    string handle = ReqStr(p, "handle");
                    double target = ReqPositive(p, "length", 1e7);
                    return WithDb((doc, db, tr) =>
                    {
                        var c = OpenEntity(tr, ResolveHandle(db, handle), true) as Curve ?? throw Bad("That entity is not a curve.");
                        double now = CurveLength(c);
                        if (now < 1e-9) throw Bad("The curve has no length.");
                        c.TransformBy(Matrix3d.Scaling(target / now, c.StartPoint));
                        return new JsonObject { ["handle"] = handle, ["old_length"] = now, ["new_length"] = target };
                    });
                }
                default:
                    return null;
            }
        }

        private static string ReplaceText(string text, string find, string replace, StringComparison cmp)
        {
            var sb = new System.Text.StringBuilder();
            int at = 0;
            while (true)
            {
                int i = text.IndexOf(find, at, cmp);
                if (i < 0) { sb.Append(text, at, text.Length - at); break; }
                sb.Append(text, at, i - at).Append(replace);
                at = i + find.Length;
            }
            return sb.ToString();
        }
    }
}
#endif
