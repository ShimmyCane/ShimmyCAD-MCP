#if !NOSTUBS
using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using System.Text.Json.Nodes;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;
using AcAppCore = Autodesk.AutoCAD.ApplicationServices.Core.Application;

namespace ShimmyBridge
{
    /// <summary>UNTESTED STUBS: layers, styles, settings, layouts. See Handlers.Stubs.cs and docs/STUBS.md.</summary>
    internal static partial class Handlers
    {
        // System variables a tool may read or set. Anything else is refused: this is not a way to run commands.
        private static readonly HashSet<string> SafeVariables = new HashSet<string>(StringComparer.OrdinalIgnoreCase)
        {
            "LTSCALE", "PSLTSCALE", "CELTSCALE", "PDMODE", "PDSIZE", "DIMSCALE", "TEXTSIZE", "MIRRTEXT", "MEASUREMENT", "LWDISPLAY",
        };

        /// <summary>Which of these symbol table records nothing uses. Database.Purge keeps only the unused ones.</summary>
        private static ObjectIdCollection UnusedOf(Database db, ObjectIdCollection candidates)
        {
            MethodInfo? purge = typeof(Database).GetMethod("Purge", new[] { typeof(ObjectIdCollection) });
            if (purge == null) throw new BridgeException("not_supported", "Database.Purge was not found in this AutoCAD.");
            object? ret = purge.Invoke(db, new object[] { candidates });
            return ret as ObjectIdCollection ?? candidates;
        }

        private static JsonNode? StubStyle(string method, JsonObject p)
        {
            switch (method)
            {
                case "delete_layer":
                {
                    string name = ReqStr(p, "name");
                    if (name == "0" || name.Equals("Defpoints", StringComparison.OrdinalIgnoreCase))
                        throw Bad($"Layer '{name}' cannot be deleted.");
                    return WithDb((doc, db, tr) =>
                    {
                        var lt = (LayerTable)tr.GetObject(db.LayerTableId, OpenMode.ForRead);
                        if (!lt.Has(name)) throw new BridgeException("not_found", $"Layer '{name}' does not exist.");
                        ObjectId id = lt[name];
                        if (db.Clayer == id) throw new BridgeException("in_use", $"Layer '{name}' is the current layer. Make another layer current first.");
                        var unused = UnusedOf(db, new ObjectIdCollection(new[] { id }));
                        if (unused.Count == 0)
                            throw new BridgeException("in_use", $"Layer '{name}' still has objects on it, or something refers to it. Move or erase them first.");
                        ((LayerTableRecord)tr.GetObject(id, OpenMode.ForWrite)).Erase();
                        return new JsonObject { ["deleted"] = name };
                    });
                }
                case "rename_layer":
                {
                    string oldName = ReqStr(p, "name");
                    string to = ValidLayerName(ReqStr(p, "new_name"));
                    if (oldName == "0") throw Bad("Layer 0 cannot be renamed.");
                    return WithDb((doc, db, tr) =>
                    {
                        var lt = (LayerTable)tr.GetObject(db.LayerTableId, OpenMode.ForRead);
                        if (!lt.Has(oldName)) throw new BridgeException("not_found", $"Layer '{oldName}' does not exist.");
                        if (lt.Has(to)) throw new BridgeException("already_exists", $"Layer '{to}' already exists.");
                        ((LayerTableRecord)tr.GetObject(lt[oldName], OpenMode.ForWrite)).Name = to;
                        return new JsonObject { ["renamed"] = oldName, ["to"] = to };
                    });
                }
                case "layer_usage":
                {
                    return WithDb((doc, db, tr) =>
                    {
                        var counts = new SortedDictionary<string, int>(StringComparer.OrdinalIgnoreCase);
                        foreach (ObjectId id in (LayerTable)tr.GetObject(db.LayerTableId, OpenMode.ForRead))
                            counts[((LayerTableRecord)tr.GetObject(id, OpenMode.ForRead)).Name] = 0;
                        foreach (Entity e in ModelEntities(db, tr, null, null, int.MaxValue))
                            counts[e.Layer] = counts.TryGetValue(e.Layer, out int n) ? n + 1 : 1;
                        var arr = new JsonArray();
                        foreach (var kv in counts) arr.Add(new JsonObject { ["layer"] = kv.Key, ["entities"] = kv.Value });
                        return new JsonObject { ["layers"] = arr, ["count"] = arr.Count, ["note"] = "Model space only." };
                    });
                }
                case "list_text_styles":
                {
                    return WithDb((doc, db, tr) =>
                    {
                        var arr = new JsonArray();
                        foreach (ObjectId id in (TextStyleTable)tr.GetObject(db.TextStyleTableId, OpenMode.ForRead))
                        {
                            var s = (TextStyleTableRecord)tr.GetObject(id, OpenMode.ForRead);
                            arr.Add(new JsonObject { ["name"] = s.Name, ["font_file"] = s.FileName, ["height"] = s.TextSize,
                                ["width_factor"] = s.XScale, ["oblique_deg"] = s.ObliquingAngle * 180.0 / Math.PI });
                        }
                        var cur = (TextStyleTableRecord)tr.GetObject(db.Textstyle, OpenMode.ForRead);
                        return new JsonObject { ["styles"] = arr, ["count"] = arr.Count, ["current"] = cur.Name };
                    });
                }
                case "create_text_style":
                {
                    string name = ValidLayerName(ReqStr(p, "name"));     // same character rules as a layer name
                    string font = ReqStr(p, "font");                     // e.g. simplex.shx or arial.ttf
                    double height = OptDouble(p, "height") ?? 0.0;
                    double width = OptDouble(p, "width_factor") ?? 1.0;
                    double oblique = (OptDouble(p, "oblique_deg") ?? 0.0) * Math.PI / 180.0;
                    return WithDb((doc, db, tr) =>
                    {
                        var tt = (TextStyleTable)tr.GetObject(db.TextStyleTableId, OpenMode.ForWrite);
                        if (tt.Has(name)) throw new BridgeException("already_exists", $"Text style '{name}' already exists.");
                        var rec = new TextStyleTableRecord { Name = name, FileName = font, TextSize = height, XScale = width, ObliquingAngle = oblique };
                        tt.Add(rec);
                        tr.AddNewlyCreatedDBObject(rec, true);
                        return new JsonObject { ["created"] = name, ["font_file"] = font };
                    });
                }
                case "set_current_text_style":
                {
                    string name = ReqStr(p, "name");
                    return WithDb((doc, db, tr) =>
                    {
                        var tt = (TextStyleTable)tr.GetObject(db.TextStyleTableId, OpenMode.ForRead);
                        if (!tt.Has(name)) throw new BridgeException("not_found", $"No text style '{name}'.");
                        db.Textstyle = tt[name];
                        return new JsonObject { ["current"] = name };
                    });
                }
                case "list_dim_styles":
                {
                    return WithDb((doc, db, tr) =>
                    {
                        var arr = new JsonArray();
                        foreach (ObjectId id in (DimStyleTable)tr.GetObject(db.DimStyleTableId, OpenMode.ForRead))
                            arr.Add(((DimStyleTableRecord)tr.GetObject(id, OpenMode.ForRead)).Name);
                        var cur = (DimStyleTableRecord)tr.GetObject(db.Dimstyle, OpenMode.ForRead);
                        return new JsonObject { ["styles"] = arr, ["count"] = arr.Count, ["current"] = cur.Name };
                    });
                }
                case "create_dim_style":
                {
                    string name = ValidLayerName(ReqStr(p, "name"));
                    string? copyFrom = OptStr(p, "copy_from");
                    return WithDb((doc, db, tr) =>
                    {
                        var dt = (DimStyleTable)tr.GetObject(db.DimStyleTableId, OpenMode.ForWrite);
                        if (dt.Has(name)) throw new BridgeException("already_exists", $"Dimension style '{name}' already exists.");
                        var rec = new DimStyleTableRecord { Name = name };
                        if (copyFrom != null)
                        {
                            if (!dt.Has(copyFrom)) throw new BridgeException("not_found", $"No dimension style '{copyFrom}'.");
                            rec.CopyFrom(tr.GetObject(dt[copyFrom], OpenMode.ForRead));
                            rec.Name = name;
                        }
                        dynamic d = rec;                                 // dimension variable names are checked at run time
                        double? v;
                        if ((v = OptDouble(p, "text_height")) != null) d.Dimtxt = v.Value;
                        if ((v = OptDouble(p, "arrow_size")) != null) d.Dimasz = v.Value;
                        if ((v = OptDouble(p, "overall_scale")) != null) d.Dimscale = v.Value;
                        if ((v = OptDouble(p, "extension_offset")) != null) d.Dimexo = v.Value;
                        if ((v = OptDouble(p, "extension_beyond")) != null) d.Dimexe = v.Value;
                        if ((v = OptDouble(p, "text_gap")) != null) d.Dimgap = v.Value;
                        int? dec = OptInt(p, "decimals");
                        if (dec != null) d.Dimdec = dec.Value;
                        dt.Add(rec);
                        tr.AddNewlyCreatedDBObject(rec, true);
                        return new JsonObject { ["created"] = name, ["copied_from"] = copyFrom };
                    });
                }
                case "set_current_dim_style":
                {
                    string name = ReqStr(p, "name");
                    return WithDb((doc, db, tr) =>
                    {
                        var dt = (DimStyleTable)tr.GetObject(db.DimStyleTableId, OpenMode.ForRead);
                        if (!dt.Has(name)) throw new BridgeException("not_found", $"No dimension style '{name}'.");
                        var rec = (DimStyleTableRecord)tr.GetObject(dt[name], OpenMode.ForRead);
                        db.Dimstyle = dt[name];
                        dynamic dd = db;
                        dd.SetDimstyleData(rec);                        // applies the style's settings to the drawing
                        return new JsonObject { ["current"] = name };
                    });
                }
                case "list_linetypes":
                {
                    return WithDb((doc, db, tr) =>
                    {
                        var arr = new JsonArray();
                        foreach (ObjectId id in (LinetypeTable)tr.GetObject(db.LinetypeTableId, OpenMode.ForRead))
                        {
                            var lt = (LinetypeTableRecord)tr.GetObject(id, OpenMode.ForRead);
                            arr.Add(new JsonObject { ["name"] = lt.Name, ["description"] = lt.AsciiDescription });
                        }
                        return new JsonObject { ["linetypes"] = arr, ["count"] = arr.Count };
                    });
                }
                case "get_units":
                {
                    return WithDb((doc, db, tr) => new JsonObject
                    {
                        ["insertion_units"] = db.Insunits.ToString(),
                        ["linear_format"] = db.Lunits, ["linear_precision"] = db.Luprec,
                        ["angular_format"] = db.Aunits, ["angular_precision"] = db.Auprec,
                        ["note"] = "linear_format: 1 scientific, 2 decimal, 3 engineering, 4 architectural, 5 fractional. angular_format: 0 decimal degrees, 1 deg/min/sec, 2 grads, 3 radians, 4 surveyor.",
                    });
                }
                case "set_units":
                {
                    string? ins = OptStr(p, "insertion_units");
                    int? lf = OptInt(p, "linear_format"), lp = OptInt(p, "linear_precision"), af = OptInt(p, "angular_format"), ap = OptInt(p, "angular_precision");
                    if (lf is < 1 or > 5) throw Bad("linear_format must be 1 to 5.");
                    if (af is < 0 or > 4) throw Bad("angular_format must be 0 to 4.");
                    if (lp is < 0 or > 8 || ap is < 0 or > 8) throw Bad("precision must be 0 to 8.");
                    return WithDb((doc, db, tr) =>
                    {
                        dynamic d = db;                                  // settable properties checked at run time
                        if (ins != null)
                        {
                            if (!Enum.TryParse<UnitsValue>(ins, true, out UnitsValue u))
                                throw Bad($"Unknown insertion_units '{ins}'. Examples: Inches, Feet, Millimeters, Meters.");
                            d.Insunits = u;
                        }
                        if (lf != null) d.Lunits = lf.Value;
                        if (lp != null) d.Luprec = lp.Value;
                        if (af != null) d.Aunits = af.Value;
                        if (ap != null) d.Auprec = ap.Value;
                        return new JsonObject { ["insertion_units"] = db.Insunits.ToString(), ["linear_format"] = db.Lunits,
                            ["linear_precision"] = db.Luprec, ["angular_format"] = db.Aunits, ["angular_precision"] = db.Auprec };
                    });
                }
                case "set_limits":
                {
                    Point3d lo = ReqPoint(p, "lower_left"), hi = ReqPoint(p, "upper_right");
                    if (hi.X <= lo.X || hi.Y <= lo.Y) throw Bad("upper_right must be above and to the right of lower_left.");
                    return WithDb((doc, db, tr) =>
                    {
                        dynamic d = db;
                        d.Limmin = new Point2d(lo.X, lo.Y);
                        d.Limmax = new Point2d(hi.X, hi.Y);
                        return new JsonObject { ["lower_left"] = PointJson(lo), ["upper_right"] = PointJson(hi) };
                    });
                }
                case "get_variable":
                case "set_variable":
                {
                    string name = ReqStr(p, "name").Trim().ToUpperInvariant();
                    if (!SafeVariables.Contains(name))
                        throw Bad($"'{name}' is not on the allowed list: {string.Join(", ", SafeVariables.OrderBy(x => x))}.");
                    return WithDb((doc, db, tr) =>
                    {
                        object current = AcAppCore.GetSystemVariable(name);
                        if (method == "get_variable") return new JsonObject { ["name"] = name, ["value"] = JsonValue.Create(Convert.ToDouble(current)) };
                        double wanted = ReqDouble(p, "value");
                        AcAppCore.SetSystemVariable(name, Convert.ChangeType(wanted, current.GetType()));
                        return new JsonObject { ["name"] = name, ["was"] = Convert.ToDouble(current), ["now"] = wanted };
                    });
                }
                case "delete_layout":
                {
                    string name = ReqStr(p, "name");
                    if (name.Equals("Model", StringComparison.OrdinalIgnoreCase)) throw Bad("The Model tab cannot be deleted.");
                    return WithDb((doc, db, tr) =>
                    {
                        if (!LayoutManager.Current.LayoutExists(name)) throw new BridgeException("not_found", $"No layout named '{name}'.");
                        LayoutManager.Current.DeleteLayout(name);
                        return new JsonObject { ["deleted"] = name };
                    });
                }
                case "rename_layout":
                {
                    string oldName = ReqStr(p, "name"), to = ValidLayoutName(ReqStr(p, "new_name"));
                    return WithDb((doc, db, tr) =>
                    {
                        if (!LayoutManager.Current.LayoutExists(oldName)) throw new BridgeException("not_found", $"No layout named '{oldName}'.");
                        LayoutManager.Current.RenameLayout(oldName, to);
                        return new JsonObject { ["renamed"] = oldName, ["to"] = to };
                    });
                }
                case "copy_layout":
                {
                    string oldName = ReqStr(p, "name"), to = ValidLayoutName(ReqStr(p, "new_name"));
                    return WithDb((doc, db, tr) =>
                    {
                        if (!LayoutManager.Current.LayoutExists(oldName)) throw new BridgeException("not_found", $"No layout named '{oldName}'.");
                        int tab = ((DBDictionary)tr.GetObject(db.LayoutDictionaryId, OpenMode.ForRead)).Count;
                        LayoutManager.Current.CloneLayout(oldName, to, tab);
                        return new JsonObject { ["copied"] = oldName, ["to"] = to };
                    });
                }
                case "set_viewport_scale":
                case "lock_viewport":
                {
                    string handle = ReqStr(p, "handle");
                    return WithDb((doc, db, tr) =>
                    {
                        var vp = tr.GetObject(ResolveHandle(db, handle), OpenMode.ForWrite) as Viewport ?? throw Bad("That handle is not a viewport.");
                        if (method == "set_viewport_scale")
                        {
                            double scale = ReqPositive(p, "scale", 1e6);  // paper units per model unit: 1/48 inch = 0.0208333 for 1/4"=1'-0"
                            vp.CustomScale = scale;
                            return new JsonObject { ["handle"] = handle, ["scale"] = vp.CustomScale };
                        }
                        vp.Locked = OptBool(p, "locked") ?? true;
                        return new JsonObject { ["handle"] = handle, ["locked"] = vp.Locked };
                    });
                }
                default:
                    return null;
            }
        }
    }
}
#endif
