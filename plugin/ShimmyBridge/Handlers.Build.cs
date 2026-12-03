using System;
using System.IO;
using System.Text.Json.Nodes;
using Autodesk.AutoCAD.ApplicationServices;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.EditorInput;
using Autodesk.AutoCAD.Geometry;

namespace ShimmyBridge
{
    /// <summary>
    /// Build tools from the to-do list: define a block from existing objects, draw a table, undo, zoom to extents,
    /// and attach an xref. UNVERIFIED in AutoCAD 2027 until a live run (see todo.md, "Done").
    /// Erasing the originals needs confirm on the server side.
    /// </summary>
    internal static partial class Handlers
    {
        private static JsonNode? CreateBlock(JsonObject p)
        {
            Ctx.At("validate create block");
            string name = ReqStr(p, "name");
            Point3d basePt = ReqPoint(p, "base_point");
            bool erase = p["erase_originals"]?.GetValue<bool>() ?? false;
            bool insert = p["insert"]?.GetValue<bool>() ?? erase;
            if (!(p["handles"] is JsonArray handles) || handles.Count == 0)
                throw Bad("'handles' must list at least one entity handle.");

            return WithDb((doc, db, tr) =>
            {
                Ctx.At("open block table");
                var bt = (BlockTable)tr.GetObject(db.BlockTableId, OpenMode.ForWrite);
                if (bt.Has(name))
                    throw new BridgeException("already_exists", $"A block named '{name}' already exists. Pick another name.");

                Ctx.At("create block record " + name);
                var btr = new BlockTableRecord { Name = name, Origin = basePt };
                bt.Add(btr);
                tr.AddNewlyCreatedDBObject(btr, true);

                int copied = 0;
                foreach (JsonNode? node in handles)
                {
                    string handle = node?.GetValue<string>() ?? throw Bad("Each handle must be a string.");
                    Ctx.At("read entity " + handle);
                    ObjectId id = ResolveHandle(db, handle);
                    var source = tr.GetObject(id, OpenMode.ForRead) as Entity
                                 ?? throw Bad($"Handle {handle} is not an entity.");
                    var clone = (Entity)source.Clone();
                    btr.AppendEntity(clone);
                    tr.AddNewlyCreatedDBObject(clone, true);
                    copied++;
                }

                if (erase)
                {
                    foreach (JsonNode? node in handles)
                    {
                        string handle = node!.GetValue<string>();
                        Ctx.At("erase original " + handle);
                        var original = tr.GetObject(ResolveHandle(db, handle), OpenMode.ForWrite) as Entity;
                        original?.Erase();
                    }
                }

                JsonObject json = new JsonObject { ["name"] = name, ["entities"] = copied, ["base_point"] = new JsonArray(basePt.X, basePt.Y) };
                if (insert)
                {
                    Ctx.At("insert the new block at its base point");
                    var br = new BlockReference(basePt, bt[name]);
                    AddToModelSpace(db, tr, br, null, null);
                    json["reference"] = EntityJson(br);
                }
                Log.Info("Blocks", $"created block '{name}' from {copied} entities (erased {(erase ? "yes" : "no")}, inserted {insert})");
                return json;
            });
        }

        private static JsonNode? AddTable(JsonObject p)
        {
            Ctx.At("validate table");
            Point3d at = ReqPoint(p, "point");
            int rows = (int)ReqDouble(p, "rows");
            int cols = (int)ReqDouble(p, "cols");
            if (rows < 1 || rows > 50 || cols < 1 || cols > 20) throw Bad("rows must be 1 to 50 and cols 1 to 20.");
            double rowHeight = OptDouble(p, "row_height") ?? 0.3;
            double colWidth = OptDouble(p, "col_width") ?? 1.5;
            double textHeight = OptDouble(p, "text_height") ?? 0.125;
            string? layer = OptStr(p, "layer");
            string? styleName = OptStr(p, "table_style");
            JsonArray? values = p["values"] as JsonArray;

            return WithDb((doc, db, tr) =>
            {
                Ctx.At("create table");
                var table = new Table();
                table.TableStyle = TableStyleId(db, tr, styleName);
                table.Position = at;
                table.SetSize(rows, cols);
                table.SetRowHeight(rowHeight);
                table.SetColumnWidth(colWidth);
                // A new table starts with a title row and a header row, so the first value row landed in the
                // title. Set every row to a header (row 0) or data (the rest) so the values sit where they belong.
                Ctx.At("set row styles");
                for (int r = 0; r < rows; r++)
                {
                    table.Rows[r].Style = r == 0 ? "Header" : "Data";
                }
                for (int r = 0; r < rows; r++)
                {
                    for (int c = 0; c < cols; c++)
                    {
                        Ctx.At($"fill cell {r},{c}");
                        table.Cells[r, c].TextHeight = textHeight;
                        string? text = values != null && r < values.Count && values[r] is JsonArray row && c < row.Count
                            ? row[c]?.ToString() : null;
                        if (!string.IsNullOrEmpty(text)) table.Cells[r, c].TextString = text;
                    }
                }
                Ctx.At("lay out the table");
                table.GenerateLayout();
                AddToModelSpace(db, tr, table, layer, null);
                Log.Info("Geometry", $"table {rows}x{cols} at {at.X},{at.Y}");
                // Readback for the 027 header fault: what the first row holds once the table is laid out.
                var result = EntityJson(table);
                var firstRow = new JsonArray();
                for (int c = 0; c < cols; c++) firstRow.Add(table.Cells[0, c].TextString);
                result["row0_text"] = firstRow;
                result["rows_read"] = table.Rows.Count;
                return result;
            });
        }

        private static JsonNode? AttachXref(JsonObject p)
        {
            Ctx.At("validate xref");
            string path = ReqStr(p, "path");
            string name = OptStr(p, "name") ?? Path.GetFileNameWithoutExtension(path);
            Point3d at = ReqPoint(p, "point");
            string? layer = OptStr(p, "layer");
            if (!File.Exists(path)) throw new BridgeException("not_found", $"Xref file not found: {path}");

            return WithDb((doc, db, tr) =>
            {
                Ctx.At("attach xref " + name);
                ObjectId xrefId = db.AttachXref(path, name);
                Ctx.At("insert the xref");
                var br = new BlockReference(at, xrefId);
                AddToModelSpace(db, tr, br, layer, null);
                Log.Info("Blocks", $"attached xref '{name}' from {path}");
                var json = EntityJson(br);
                json["xref"] = name;
                return json;
            });
        }
    }
}
