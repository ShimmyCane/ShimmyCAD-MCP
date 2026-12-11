using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.Json.Nodes;
using Autodesk.AutoCAD.ApplicationServices;
using Autodesk.AutoCAD.Colors;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;
using AcApp = Autodesk.AutoCAD.ApplicationServices.Core.Application;

namespace ShimmyBridge
{
    /// <summary>
    /// An error the MCP server can show. Code is machine-readable, Message is for people.
    /// Module and Step say where in the plugin it happened (captured from Ctx when thrown).
    /// </summary>
    internal sealed class BridgeException : Exception
    {
        public BridgeException(string code, string message) : base(message)
        {
            Code = code;
            Module = Ctx.Module;
            Step = Ctx.Step;
        }

        public string Code { get; }
        public string Module { get; }
        public string Step { get; }
    }

    /// <summary>
    /// Method handlers. All run on AutoCAD's main thread. Units are drawing units (inches for imperial).
    /// Split across files: this file (session, files, layers, lines, queries), Handlers.Layouts.cs,
    /// Handlers.Markup.cs, Handlers.Geometry.cs, Handlers.Plot.cs, Handlers.Diagnostics.cs.
    /// </summary>
    internal static partial class Handlers
    {
        private const int MaxVertices = 10000;
        private const int DefaultListLimit = 200;
        private const int MaxListLimit = 2000;
        private const int MaxNameLength = 255;

        // Friendly entity type names -> DXF class names used by AutoCAD.
        private static readonly Dictionary<string, string> DxfByType =
            new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase)
            {
                ["line"] = "LINE",
                ["polyline"] = "LWPOLYLINE",
                ["circle"] = "CIRCLE",
                ["arc"] = "ARC",
                ["text"] = "TEXT",
                ["mtext"] = "MTEXT",
                ["insert"] = "INSERT",
                ["hatch"] = "HATCH",
                ["dimension"] = "DIMENSION",
                // Round 17: pictures, splines and the rest, so a listing can cover every kind of object.
                ["image"] = "IMAGE",
                ["spline"] = "SPLINE",
                ["ellipse"] = "ELLIPSE",
                ["table"] = "ACAD_TABLE",
                ["viewport"] = "VIEWPORT",
                ["leader"] = "LEADER",
            };

        // Characters AutoCAD does not allow in layer names.
        private static readonly char[] ForbiddenLayerChars = { '<', '>', '/', '\\', '"', ':', ';', '?', '*', '|', '=', '`' };

        private const string SavedPathKey = "ShimmySavePath";
        private const string SavedNameKey = "ShimmySaveName";

        /// <summary>The path of this drawing's last save_as through the bridge. It is kept on the drawing itself, so one
        /// drawing can never be saved over another. It is ignored if AutoCAD has since renamed the drawing.</summary>
        private static string? BridgeSavePath(Document doc) =>
            doc.UserData[SavedPathKey] is string path && doc.UserData[SavedNameKey] is string name && name == doc.Name
                ? path : null;

        /// <summary>Where Save writes this drawing: its own bridge save_as path, or else its own file. Null if neither
        /// is a .dwg. A new drawing's Database.Filename can point at the template, which is not a .dwg.</summary>
        private static string? SaveTarget(Document doc)
        {
            string? path = BridgeSavePath(doc) ?? doc.Database.Filename;
            return !string.IsNullOrEmpty(path) && IsDrawingPath(path) ? path : null;
        }

        /// <summary>Which module a method belongs to. Shown in logs and error replies.</summary>
        public static string ModuleFor(string method)
        {
            switch (method)
            {
                case "ping":
                case "get_status": return "Session";
                case "open_drawing":
                case "save_drawing":
                case "save_as":
                case "close_drawing": return "Files";
                case "create_layer":
                case "set_layer":
                case "list_layers": return "Layers";
                case "add_line":
                case "add_polyline":
                case "add_spline":
                case "load_linetype":
                case "add_circle":
                case "add_polyarc":
                case "offset_entity":
                case "list_entities":
                case "count_entities":
                case "get_extents": return "Entities";
                case "list_layouts":
                case "create_layout":
                case "set_current_layout":
                case "add_viewport":
                case "add_sheet_text":
                case "add_sheet_outline":
                case "build_sheet":
                case "layout_info": return "Layouts";
                case "add_markup": return "Markup";
                case "get_geometry": return "Geometry";
                case "plot_pdf": return "Plot";
                case "diagnose": return "Diagnostics";
                case "transform_entity":
                case "change_text": return "Edit";
                case "restore_text": return "Edit";
                case "insert_block":
                case "list_blocks":
                case "get_attributes":
                case "set_attributes":
                case "list_file_blocks":
                case "import_block": return "Blocks";
                case "add_hatch": return "Hatch";
                case "add_text":
                case "add_mtext": return "Geometry";
                case "new_drawing": return "Files";
                case "regen": return "Session";
                case "change_layer": return "Edit";
                case "set_viewport_view": return "Layouts";
                case "get_page_setup":
                case "set_page_setup":
                case "create_page_setup":
                case "apply_page_setup": return "Layouts";
                case "create_block": return "Blocks";
                case "attach_xref": return "Blocks";
                case "bind_xref": return "Blocks";
                case "fillet_lines": return "Edit";
                case "trim_line": return "Edit";
                case "add_associative_hatch": return "Hatch";
                case "attach_image": return "Blocks";
                case "attach_pdf": return "Blocks";
                case "undo_idle": return "Edit";
                case "zoom_idle": return "Session";
                case "fillet_polyline_corner": return "Edit";
                case "add_radial_dimension": return "Markup";
                case "add_diameter_dimension": return "Markup";
                case "add_rotated_dimension": return "Markup";
                case "extend_line": return "Edit";
                case "break_line": return "Edit";
                case "chamfer_lines": return "Edit";
                case "detach_xref": return "Blocks";
                case "reload_xref": return "Blocks";
                case "trim_arc": return "Edit";
                case "redefine_block": return "Blocks";
                case "send_command": return "Session";
                case "add_arc": return "Geometry";
                case "entity_extents": return "Entities";
                case "evaluate_hatch": return "Hatch";
                case "set_dimension_text": return "Markup";
                case "trim_circle": return "Edit";
                case "list_images": return "Blocks";
                case "activate_drawing": return "Files";
                case "list_open_drawings": return "Files";
                case "quick_select": return "Edit";
                case "query_properties": return "Entities";
                case "select_by_properties": return "Edit";
                case "deselect": return "Edit";
                case "set_transparency": return "Edit";
                case "convert_revision_cloud": return "Markup";
                case "refresh_hatch": return "Hatch";
                case "fillet_line_arc": return "Edit";
                case "fillet_arc_arc": return "Edit";
                case "match_properties": return "Edit";
                case "set_layer_plot": return "Layers";
                case "add_table": return "Geometry";
                case "list_table_styles": return "Geometry";
                case "sheetset_probe":
                case "sheetset_list":
                case "sheetset_add_sheet":
                case "sheetset_renumber": return "SheetSets";
                default: return IsStub(method) ? "Stubs" : "Dispatch";
            }
        }

        public static JsonNode? Dispatch(string method, JsonObject p)
        {
            switch (method)
            {
                case "ping": return Ping();
                case "get_status": return GetStatus();
                case "open_drawing": return OpenDrawing(p);
                case "save_drawing": return SaveDrawing();
                case "save_as": return SaveAs(p);
                case "close_drawing": return CloseDrawing(p);
                case "create_layer": return CreateLayer(p);
                case "set_layer": return SetLayer(p);
                case "list_layers": return ListLayers();
                case "add_line": return AddLine(p);
                case "add_polyline": return AddPolyline(p);
                case "add_spline": return AddSpline(p);
                case "add_circle": return AddCircle(p);
                case "add_polyarc": return AddPolyarc(p);
                case "offset_entity": return OffsetEntity(p);
                case "load_linetype": return LoadLinetype(p);
                case "list_entities": return ListEntities(p);
                case "count_entities": return CountEntities(p);
                case "get_extents": return GetExtents();
                case "list_layouts": return ListLayouts();
                case "create_layout": return CreateLayout(p);
                case "set_current_layout": return SetCurrentLayout(p);
                case "add_viewport": return AddViewport(p);
                case "add_sheet_text": return AddSheetText(p);
                case "add_sheet_outline": return AddSheetOutline(p);
                case "build_sheet": return BuildSheet(p);
                case "layout_info": return LayoutInfo(p);
                case "add_markup": return AddMarkup(p);
                case "get_geometry": return GetGeometry(p);
                case "plot_pdf": return PlotPdf(p);
                case "diagnose": return Diagnose(p);
                case "transform_entity": return TransformEntity(p);
                case "insert_block": return InsertBlock(p);
                case "list_blocks": return ListBlocks();
                case "get_attributes": return GetAttributes(p);
                case "set_attributes": return SetAttributes(p);
                case "list_file_blocks": return ListFileBlocks(p);
                case "import_block": return ImportBlock(p);
                case "add_hatch": return AddHatch(p);
                case "add_text": return AddText(p);
                case "add_mtext": return AddMText(p);
                case "new_drawing": return NewDrawing();
                case "regen": return Regen();
                case "change_layer": return ChangeLayer(p);
                case "set_viewport_view": return SetViewportView(p);
                case "get_page_setup": return GetPageSetup(p);
                case "set_page_setup": return SetPageSetup(p);
                case "create_page_setup": return CreatePageSetup(p);
                case "apply_page_setup": return ApplyPageSetup(p);
                case "create_block": return CreateBlock(p);
                case "attach_xref": return AttachXref(p);
                case "bind_xref": return BindXref(p);
                case "fillet_lines": return FilletLines(p);
                case "trim_line": return TrimLine(p);
                case "add_associative_hatch": return AddAssociativeHatch(p);
                case "attach_image": return AttachImage(p);
                case "attach_pdf": return AttachPdf(p);
                case "undo_idle": return UndoOnIdle(p);
                case "zoom_idle": return ZoomOnIdle();
                case "fillet_polyline_corner": return FilletPolylineCorner(p);
                case "add_radial_dimension": return AddRadialDimension(p);
                case "add_diameter_dimension": return AddDiameterDimension(p);
                case "add_rotated_dimension": return AddRotatedDimension(p);
                case "extend_line": return ExtendLine(p);
                case "break_line": return BreakLine(p);
                case "chamfer_lines": return ChamferLines(p);
                case "detach_xref": return DetachXref(p);
                case "reload_xref": return ReloadXref(p);
                case "trim_arc": return TrimArcByLine(p);
                case "redefine_block": return RedefineBlock(p);
                case "send_command": return SendCommandLine(p);
                case "add_arc": return AddArc(p);
                case "entity_extents": return EntityExtents(p);
                case "evaluate_hatch": return EvaluateHatch(p);
                case "set_dimension_text": return SetDimensionText(p);
                case "trim_circle": return TrimCircleByLine(p);
                case "list_images": return ListImages();
                case "activate_drawing": return ActivateDrawing(p);
                case "list_open_drawings": return ListOpenDrawings();
                case "quick_select": return QuickSelect(p);
                case "query_properties": return QueryProperties(p);
                case "select_by_properties": return SelectByProperties(p);
                case "deselect": return Deselect(p);
                case "set_transparency": return SetTransparency(p);
                case "convert_revision_cloud": return ConvertToRevisionCloud(p);
                case "refresh_hatch": return RefreshHatch(p);
                case "fillet_line_arc": return FilletLineArc(p);
                case "fillet_arc_arc": return FilletArcArc(p);
                case "match_properties": return MatchProperties(p);
                case "set_layer_plot": return SetLayerPlot(p);
                case "add_table": return AddTable(p);
                case "list_table_styles": return ListTableStyles();
                case "sheetset_probe": return SheetSetProbe();
                case "sheetset_list": return SheetSetList(p);
                case "sheetset_add_sheet": return SheetSetAddSheet(p);
                case "sheetset_renumber": return SheetSetRenumber(p);
                case "change_text": return ChangeText(p);
                case "restore_text": return RestoreText(p);
                default:
                    if (IsStub(method)) return StubDispatch(method, p);
                    throw new BridgeException("unknown_method", $"Unknown method '{method}'.");
            }
        }

        // ---------- Session and files ----------

        private static JsonNode Ping() => new JsonObject
        {
            ["pong"] = true,
            ["utc"] = DateTime.UtcNow.ToString("o"),
        };

        private static JsonNode GetStatus()
        {
            Ctx.At("read document collection");
            DocumentCollection docs = AcApp.DocumentManager;
            Document? doc = docs.MdiActiveDocument;
            return new JsonObject
            {
                ["acad_version"] = AcApp.Version.ToString(),
                ["open_documents"] = docs.Count,
                ["active_document"] = doc?.Name,
                ["active_path"] = doc?.Database.Filename,
                ["last_save_as_path"] = doc == null ? null : BridgeSavePath(doc),
                ["save_target"] = doc == null ? null : SaveTarget(doc),
                ["bridge_protocol"] = BridgeServer.ProtocolVersion,
            };
        }

        private static JsonNode OpenDrawing(JsonObject p)
        {
            Ctx.At("validate path");
            string path = ValidFilePath(ReqStr(p, "path"), ".dwg", mustExist: true);
            Ctx.At("open " + path);
            try
            {
                Document doc = AcApp.DocumentManager.Open(path, false);
                Log.Info("Files", $"opened {path}");
                return new JsonObject { ["name"] = doc.Name, ["path"] = path };
            }
            catch (Exception ex) when (!(ex is BridgeException))
            {
                throw new BridgeException("open_failed", $"AutoCAD could not open '{path}': {ex.Message}");
            }
        }

        private static JsonNode SaveDrawing()
        {
            Document doc = ActiveDoc();
            Ctx.At("resolve save path");
            string? path = SaveTarget(doc);
            if (path == null)
            {
                throw new BridgeException("no_path",
                    "This drawing has no .dwg path yet. Use save_as with a .dwg path first.");
            }
            return SaveTo(doc, path);
        }

        private static JsonNode SaveAs(JsonObject p)
        {
            Ctx.At("validate path");
            string path = ValidFilePath(ReqStr(p, "path"), ".dwg", mustExist: false);
            string? dir = Path.GetDirectoryName(path);
            if (dir != null)
            {
                Ctx.At("create folder " + dir);
                Directory.CreateDirectory(dir);
            }
            Document doc = ActiveDoc();
            return SaveTo(doc, path);
        }

        /// <summary>Saves the active database to a .dwg path with lock, error trapping and a lock-file check.</summary>
        private static JsonNode SaveTo(Document doc, string path)
        {
            Ctx.At("lock document");
            using (doc.LockDocument())
            {
                Ctx.At("SaveAs " + path);
                try
                {
                    if (string.Equals(path, doc.Name, StringComparison.OrdinalIgnoreCase))
                    {
                        // The drawing's own opened file: AutoCAD holds it, so it must be saved with backup-and-rename.
                        doc.Database.SaveAs(path, true, DwgVersion.Current, doc.Database.SecurityParameters);
                    }
                    else
                    {
                        doc.Database.SaveAs(path, DwgVersion.Current);
                    }
                }
                catch (Exception ex)
                {
                    string dwl = Path.ChangeExtension(path, ".dwl");
                    string hint = File.Exists(dwl)
                        ? " A lock file (.dwl) exists, so the file may be open elsewhere."
                        : "";
                    Log.Error("Files", $"SaveAs failed for {path} (database filename is '{doc.Database.Filename}').{hint}", ex);
                    throw new BridgeException("save_failed",
                        $"AutoCAD could not save '{path}': {ex.Message}.{hint}");
                }
                doc.UserData[SavedPathKey] = path;
                doc.UserData[SavedNameKey] = doc.Name;
                Log.Info("Files", $"saved {path}");
            }
            return new JsonObject { ["path"] = path };
        }

        private static JsonNode CloseDrawing(JsonObject p)
        {
            bool save = OptBool(p, "save") ?? false;
            Ctx.At("resolve active document");
            Document doc = ActiveDoc();
            string name = doc.Name;
            if (save)
            {
                string? path = SaveTarget(doc);
                if (path == null)
                {
                    throw new BridgeException("no_path", "This drawing has no .dwg path yet. Use save_as first.");
                }
                Ctx.At("CloseAndSave " + path);
                doc.CloseAndSave(path);
            }
            else
            {
                Ctx.At("CloseAndDiscard");
                doc.CloseAndDiscard();
            }
            Log.Info("Files", $"closed {name} (save={save})");
            return new JsonObject { ["closed"] = name, ["saved"] = save };
        }

        // ---------- Layers ----------

        private static JsonNode? CreateLayer(JsonObject p)
        {
            string name = ValidLayerName(ReqStr(p, "name"));
            return WithDb((doc, db, tr) =>
            {
                Ctx.At("open layer table");
                var lt = (LayerTable)tr.GetObject(db.LayerTableId, OpenMode.ForRead);
                if (lt.Has(name)) throw new BridgeException("already_exists", $"Layer '{name}' already exists.");

                Ctx.At("new layer record");
                lt.UpgradeOpen();
                var ltr = new LayerTableRecord { Name = name };
                // A new layer has no linetype id until one is set. Default to Continuous.
                Ctx.At("default linetype Continuous");
                var ltt = (LinetypeTable)tr.GetObject(db.LinetypeTableId, OpenMode.ForRead);
                ltr.LinetypeObjectId = ltt["Continuous"];
                ApplyLayerProperties(ltr, p, db, tr);
                Ctx.At("add layer to table");
                lt.Add(ltr);
                tr.AddNewlyCreatedDBObject(ltr, true);
                return LayerJson(ltr, tr);
            });
        }

        private static JsonNode? SetLayer(JsonObject p)
        {
            string name = ValidLayerName(ReqStr(p, "name"));
            bool? makeCurrent = OptBool(p, "make_current");
            return WithDb((doc, db, tr) =>
            {
                Ctx.At("open layer table");
                var lt = (LayerTable)tr.GetObject(db.LayerTableId, OpenMode.ForRead);
                if (!lt.Has(name)) throw new BridgeException("not_found", $"Layer '{name}' does not exist.");

                Ctx.At("open layer for write");
                var ltr = (LayerTableRecord)tr.GetObject(lt[name], OpenMode.ForWrite);
                ApplyLayerProperties(ltr, p, db, tr);
                if (makeCurrent == true)
                {
                    Ctx.At("make current layer");
                    db.Clayer = lt[name];
                }
                return LayerJson(ltr, tr);
            });
        }

        private static JsonNode? ListLayers() => WithDb((doc, db, tr) =>
        {
            Ctx.At("open layer table");
            var lt = (LayerTable)tr.GetObject(db.LayerTableId, OpenMode.ForRead);
            var layers = new JsonArray();
            foreach (ObjectId id in lt)
            {
                var ltr = (LayerTableRecord)tr.GetObject(id, OpenMode.ForRead);
                layers.Add(LayerJson(ltr, tr));
            }
            return new JsonObject { ["layers"] = layers, ["count"] = layers.Count };
        });

        private static void ApplyLayerProperties(LayerTableRecord ltr, JsonObject p, Database db, Transaction tr)
        {
            int? colorIndex = ValidColorIndex(OptInt(p, "color_index"), allowZero: false);
            if (colorIndex.HasValue)
            {
                Ctx.At("set layer colour " + colorIndex.Value);
                ltr.Color = Color.FromColorIndex(ColorMethod.ByAci, (short)colorIndex.Value);
            }

            string? linetype = OptStr(p, "linetype");
            if (linetype != null)
            {
                Ctx.At("look up linetype " + linetype);
                var ltt = (LinetypeTable)tr.GetObject(db.LinetypeTableId, OpenMode.ForRead);
                if (!ltt.Has(linetype))
                {
                    throw new BridgeException("not_found",
                        $"Linetype '{linetype}' is not loaded in this drawing. Load it in AutoCAD first.");
                }
                ltr.LinetypeObjectId = ltt[linetype];
            }

            int? lineweight = OptInt(p, "lineweight_hundredths_mm");
            if (lineweight.HasValue)
            {
                Ctx.At("set lineweight " + lineweight.Value);
                var lw = (LineWeight)lineweight.Value;
                if (!Enum.IsDefined(typeof(LineWeight), lw))
                {
                    throw Bad("'lineweight_hundredths_mm' must be an AutoCAD standard value, e.g. 0, 13, 25, 50.");
                }
                ltr.LineWeight = lw;
            }

            bool? on = OptBool(p, "on");
            if (on.HasValue) ltr.IsOff = !on.Value;

            bool? frozen = OptBool(p, "frozen");
            if (frozen.HasValue) ltr.IsFrozen = frozen.Value;

            bool? locked = OptBool(p, "locked");
            if (locked.HasValue) ltr.IsLocked = locked.Value;
        }

        private static JsonObject LayerJson(LayerTableRecord ltr, Transaction tr)
        {
            string linetypeName = ltr.LinetypeObjectId.IsNull
                ? "Continuous"
                : ((LinetypeTableRecord)tr.GetObject(ltr.LinetypeObjectId, OpenMode.ForRead)).Name;
            return new JsonObject
            {
                ["name"] = ltr.Name,
                ["color_index"] = ltr.Color.ColorIndex,
                ["linetype"] = linetypeName,
                ["lineweight_hundredths_mm"] = (int)ltr.LineWeight,
                ["on"] = !ltr.IsOff,
                ["frozen"] = ltr.IsFrozen,
                ["locked"] = ltr.IsLocked,
            };
        }

        // ---------- Entities ----------

        private static JsonNode? AddLine(JsonObject p)
        {
            Point3d start = ReqPoint(p, "start");
            Point3d end = ReqPoint(p, "end");
            string? layer = OptStr(p, "layer");
            int? colorIndex = ValidColorIndex(OptInt(p, "color_index"), allowZero: true);

            return WithDb((doc, db, tr) =>
            {
                Ctx.At("create line entity");
                var line = new Line(start, end);
                AddToModelSpace(db, tr, line, layer, colorIndex);
                return EntityJson(line);
            });
        }

        private static JsonNode? AddPolyline(JsonObject p)
        {
            Ctx.At("validate vertices");
            var arr = p["vertices"] as JsonArray
                      ?? throw Bad("'vertices' must be a list of [x, y] or [x, y, bulge].");
            if (arr.Count < 2 || arr.Count > MaxVertices)
            {
                throw Bad($"A polyline needs 2 to {MaxVertices} vertices.");
            }

            var vertices = new List<(Point2d Pt, double Bulge)>(arr.Count);
            foreach (JsonNode? node in arr)
            {
                var v = node as JsonArray;
                if (v == null || v.Count < 2 || v.Count > 3)
                {
                    throw Bad("Each vertex must be [x, y] or [x, y, bulge].");
                }
                double x = Num(v[0], "vertex x");
                double y = Num(v[1], "vertex y");
                double bulge = v.Count == 3 ? Num(v[2], "vertex bulge") : 0.0;
                vertices.Add((new Point2d(x, y), bulge));
            }

            bool closed = OptBool(p, "closed") ?? false;
            string? layer = OptStr(p, "layer");
            int? colorIndex = ValidColorIndex(OptInt(p, "color_index"), allowZero: true);
            double width = OptDouble(p, "width_in") ?? 0.0;
            if (width < 0 || width > 100) throw Bad("'width_in' must be 0 to 100.");

            return WithDb((doc, db, tr) =>
            {
                Ctx.At("create polyline entity with " + vertices.Count + " vertices");
                var pl = new Polyline();
                for (int i = 0; i < vertices.Count; i++)
                {
                    pl.AddVertexAt(i, vertices[i].Pt, vertices[i].Bulge, 0, 0);
                }
                if (width > 0)
                {
                    for (int i = 0; i < vertices.Count; i++)
                    {
                        pl.SetStartWidthAt(i, width);
                        pl.SetEndWidthAt(i, width);
                    }
                }
                pl.Closed = closed;
                AddToModelSpace(db, tr, pl, layer, colorIndex);
                return EntityJson(pl);
            });
        }

        private static JsonNode? ListEntities(JsonObject p)
        {
            string? dxf = ResolveType(OptStr(p, "type"));
            string? layer = OptStr(p, "layer");
            int limit = Math.Clamp(OptInt(p, "limit") ?? DefaultListLimit, 1, MaxListLimit);

            return WithDb((doc, db, tr) =>
            {
                Ctx.At("scan model space");
                List<Entity> ents = ModelEntities(db, tr, dxf, layer, limit);
                var items = new JsonArray();
                foreach (Entity e in ents) items.Add(EntityJson(e));
                return new JsonObject { ["entities"] = items, ["count"] = items.Count, ["limited"] = items.Count >= limit };
            });
        }

        private static JsonNode? CountEntities(JsonObject p)
        {
            string? dxf = ResolveType(OptStr(p, "type"));
            string? layer = OptStr(p, "layer");

            return WithDb((doc, db, tr) =>
            {
                Ctx.At("count model space");
                int count = ModelEntities(db, tr, dxf, layer, int.MaxValue).Count;
                return new JsonObject { ["count"] = count };
            });
        }

        private static JsonNode? GetExtents() => WithDb((doc, db, tr) =>
        {
            Ctx.At("read extents");
            if (db.Extmin.X > db.Extmax.X)
            {
                return new JsonObject { ["empty"] = true };
            }
            return new JsonObject
            {
                ["empty"] = false,
                ["min"] = PointJson(db.Extmin),
                ["max"] = PointJson(db.Extmax),
            };
        });

        private static List<Entity> ModelEntities(Database db, Transaction tr, string? dxf, string? layer, int limit)
        {
            Ctx.At("open model space");
            var bt = (BlockTable)tr.GetObject(db.BlockTableId, OpenMode.ForRead);
            var ms = (BlockTableRecord)tr.GetObject(bt[BlockTableRecord.ModelSpace], OpenMode.ForRead);
            var result = new List<Entity>();
            foreach (ObjectId id in ms)
            {
                if (!(tr.GetObject(id, OpenMode.ForRead) is Entity ent)) continue;
                if (dxf != null && !string.Equals(ent.GetRXClass().DxfName, dxf, StringComparison.OrdinalIgnoreCase)) continue;
                if (layer != null && !string.Equals(ent.Layer, layer, StringComparison.OrdinalIgnoreCase)) continue;
                result.Add(ent);
                if (result.Count >= limit) break;
            }
            return result;
        }

        private static void AddToModelSpace(Database db, Transaction tr, Entity ent, string? layer, int? colorIndex)
        {
            if (layer != null)
            {
                Ctx.At("check layer " + layer);
                var lt = (LayerTable)tr.GetObject(db.LayerTableId, OpenMode.ForRead);
                if (!lt.Has(layer)) throw new BridgeException("not_found", $"Layer '{layer}' does not exist.");
                ent.Layer = layer;
            }
            if (colorIndex.HasValue) ent.ColorIndex = (short)colorIndex.Value;

            Ctx.At("append to model space");
            var bt = (BlockTable)tr.GetObject(db.BlockTableId, OpenMode.ForRead);
            var ms = (BlockTableRecord)tr.GetObject(bt[BlockTableRecord.ModelSpace], OpenMode.ForWrite);
            ms.AppendEntity(ent);
            tr.AddNewlyCreatedDBObject(ent, true);
        }

        private static JsonObject EntityJson(Entity e) => new JsonObject
        {
            ["handle"] = e.Handle.ToString(),
            ["type"] = e.GetRXClass().DxfName,
            ["layer"] = e.Layer,
            ["color_index"] = e.ColorIndex,
        };

        // ---------- Shared helpers ----------

        /// <summary>Locks the active document, opens a transaction, commits on success. Every step is traced.</summary>
        private static JsonNode? WithDb(Func<Document, Database, Transaction, JsonNode?> body)
        {
            Document doc = ActiveDoc();
            Ctx.At("lock document");
            using (doc.LockDocument())
            {
                Ctx.At("start transaction");
                using (Transaction tr = doc.Database.TransactionManager.StartTransaction())
                {
                    JsonNode? result = body(doc, doc.Database, tr);
                    Ctx.At("commit transaction");
                    tr.Commit();
                    return result;
                }
            }
        }

        private static Document ActiveDoc()
        {
            Ctx.At("get active document");
            return AcApp.DocumentManager.MdiActiveDocument
                   ?? throw new BridgeException("no_document", "No drawing is open in AutoCAD.");
        }

        private static BridgeException Bad(string message) => new BridgeException("bad_request", message);

        private static bool IsDrawingPath(string path) =>
            string.Equals(Path.GetExtension(path), ".dwg", StringComparison.OrdinalIgnoreCase);

        private static string? Str(JsonNode? node) =>
            node is JsonValue v && v.TryGetValue(out string? s) ? s : null;

        private static string ReqStr(JsonObject p, string key) =>
            Str(p[key]) ?? throw Bad($"Missing text value '{key}'.");

        private static string? OptStr(JsonObject p, string key) => Str(p[key]);

        private static double Num(JsonNode? node, string name)
        {
            if (node is JsonValue v && v.TryGetValue(out double d) && double.IsFinite(d)) return d;
            throw Bad($"'{name}' must be a finite number.");
        }

        private static double ReqDouble(JsonObject p, string key)
        {
            if (!p.TryGetPropertyValue(key, out JsonNode? node) || node == null) throw Bad($"Missing number '{key}'.");
            return Num(node, key);
        }

        private static double? OptDouble(JsonObject p, string key)
        {
            if (!p.TryGetPropertyValue(key, out JsonNode? node) || node == null) return null;
            return Num(node, key);
        }

        private static double ReqPositive(JsonObject p, string key, double max = 1000.0)
        {
            double v = ReqDouble(p, key);
            if (v <= 0 || v > max) throw Bad($"'{key}' must be greater than 0 and at most {max}.");
            return v;
        }

        private static int? OptInt(JsonObject p, string key)
        {
            if (!p.TryGetPropertyValue(key, out JsonNode? node) || node == null) return null;
            if (node is JsonValue v && v.TryGetValue(out int i)) return i;
            throw Bad($"'{key}' must be a whole number.");
        }

        private static bool? OptBool(JsonObject p, string key)
        {
            if (!p.TryGetPropertyValue(key, out JsonNode? node) || node == null) return null;
            if (node is JsonValue v && v.TryGetValue(out bool b)) return b;
            throw Bad($"'{key}' must be true or false.");
        }

        private static Point3d ReqPoint(JsonObject p, string key)
        {
            var a = p[key] as JsonArray ?? throw Bad($"'{key}' must be [x, y] or [x, y, z].");
            if (a.Count < 2 || a.Count > 3) throw Bad($"'{key}' must be [x, y] or [x, y, z].");
            double x = Num(a[0], key + " x");
            double y = Num(a[1], key + " y");
            double z = a.Count == 3 ? Num(a[2], key + " z") : 0.0;
            return new Point3d(x, y, z);
        }

        private static JsonArray PointJson(Point3d pt) => new JsonArray { pt.X, pt.Y, pt.Z };

        private static int? ValidColorIndex(int? value, bool allowZero)
        {
            if (!value.HasValue) return null;
            int min = allowZero ? 0 : 1;
            if (value.Value < min || value.Value > 255)
            {
                throw Bad($"'color_index' must be {min} to 255 (AutoCAD colour index).");
            }
            return value;
        }

        private static string ValidLayerName(string name)
        {
            if (string.IsNullOrWhiteSpace(name) || name.Length > MaxNameLength)
            {
                throw Bad($"Layer name must be 1 to {MaxNameLength} characters.");
            }
            if (name.IndexOfAny(ForbiddenLayerChars) >= 0)
            {
                throw Bad("Layer name contains a character AutoCAD does not allow: < > / \\ \" : ; ? * | = `");
            }
            return name;
        }

        private static string? ResolveType(string? friendly)
        {
            if (friendly == null) return null;
            if (DxfByType.TryGetValue(friendly, out string? dxf)) return dxf;
            throw Bad($"Unknown entity type '{friendly}'. Use one of: {string.Join(", ", DxfByType.Keys)}.");
        }

        /// <summary>Checks an absolute output or input path with the given extension. Creates nothing.</summary>
        private static string ValidFilePath(string path, string extension, bool mustExist)
        {
            if (string.IsNullOrWhiteSpace(path) || path.IndexOfAny(Path.GetInvalidPathChars()) >= 0)
            {
                throw Bad("Path is empty or has invalid characters.");
            }
            if (!Path.IsPathFullyQualified(path))
            {
                throw Bad("Path must be absolute.");
            }
            string full = Path.GetFullPath(path);
            if (!string.Equals(Path.GetExtension(full), extension, StringComparison.OrdinalIgnoreCase))
            {
                throw Bad($"Path must end in {extension}.");
            }
            if (mustExist && !File.Exists(full))
            {
                throw new BridgeException("not_found", $"File not found: {full}");
            }
            return full;
        }

        /// <summary>Finds an entity by its hex handle (as returned by add_* tools).</summary>
        private static ObjectId ResolveHandle(Database db, string handleHex)
        {
            Ctx.At("resolve handle " + handleHex);
            if (!long.TryParse(handleHex, System.Globalization.NumberStyles.HexNumber, null, out long raw) || raw <= 0)
            {
                throw Bad($"'{handleHex}' is not a valid entity handle.");
            }
            if (!db.TryGetObjectId(new Handle(raw), out ObjectId id) || id.IsNull)
            {
                throw new BridgeException("not_found", $"No entity with handle {handleHex} in this drawing.");
            }
            if (id.IsErased)
            {
                throw new BridgeException("not_found",
                    $"Entity {handleHex} was erased. Use the handle returned by the add_* call that created it.");
            }
            return id;
        }
    }
}
