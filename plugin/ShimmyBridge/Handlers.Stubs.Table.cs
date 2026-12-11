#if !NOSTUBS
using System;
using System.Linq;
using System.Text.Json.Nodes;
using Autodesk.AutoCAD.DatabaseServices;

namespace ShimmyBridge
{
    /// <summary>UNTESTED STUBS: editing an existing table. See Handlers.Stubs.cs and docs/STUBS.md.</summary>
    internal static partial class Handlers
    {
        private static Table OpenTable(Transaction tr, Database db, string handle, bool write)
        {
            var obj = tr.GetObject(ResolveHandle(db, handle), write ? OpenMode.ForWrite : OpenMode.ForRead);
            return obj as Table ?? throw Bad("That handle is not a table. Use acad_add_table to make one.");
        }

        private static void CheckCell(Table t, int r, int c)
        {
            if (r < 0 || r >= t.Rows.Count || c < 0 || c >= t.Columns.Count)
                throw Bad($"Cell {r},{c} is outside the table ({t.Rows.Count} rows by {t.Columns.Count} columns; counting from 0).");
        }

        private static JsonNode? StubTable(string method, JsonObject p)
        {
            switch (method)
            {
                case "table_read":
                {
                    string handle = ReqStr(p, "handle");
                    return WithDb((doc, db, tr) =>
                    {
                        var t = OpenTable(tr, db, handle, false);
                        var rows = new JsonArray();
                        for (int r = 0; r < t.Rows.Count; r++)
                        {
                            var row = new JsonArray();
                            for (int c = 0; c < t.Columns.Count; c++) row.Add(t.Cells[r, c].TextString ?? "");
                            rows.Add(row);
                        }
                        return new JsonObject
                        {
                            ["handle"] = handle, ["rows"] = t.Rows.Count, ["cols"] = t.Columns.Count,
                            ["cells"] = rows,
                            ["row_heights"] = new JsonArray(t.Rows.Cast<Row>().Select(x => (JsonNode)x.Height).ToArray()),
                            ["col_widths"] = new JsonArray(t.Columns.Cast<Column>().Select(x => (JsonNode)x.Width).ToArray()),
                        };
                    });
                }
                case "table_set_cells":
                {
                    string handle = ReqStr(p, "handle");
                    var cells = p["cells"] as JsonArray ?? throw Bad("'cells' must be a list.");
                    if (cells.Count < 1 || cells.Count > 1000) throw Bad("'cells' needs 1 to 1000 entries.");
                    return WithDb((doc, db, tr) =>
                    {
                        var t = OpenTable(tr, db, handle, true);
                        foreach (var n in cells)
                        {
                            var o = n as JsonObject ?? throw Bad("Each cell must be an object with row and col.");
                            int r = (int)ReqDouble(o, "row"), c = (int)ReqDouble(o, "col");
                            CheckCell(t, r, c);
                            var cell = t.Cells[r, c];
                            string? text = OptStr(o, "text");
                            if (text != null) cell.TextString = text;
                            double? th = OptDouble(o, "text_height");
                            if (th.HasValue) cell.TextHeight = th.Value;
                            double? ink = OptDouble(o, "color_index");
                            if (ink.HasValue) cell.ContentColor = Autodesk.AutoCAD.Colors.Color.FromColorIndex(Autodesk.AutoCAD.Colors.ColorMethod.ByAci, (short)ink.Value);
                            double? bg = OptDouble(o, "background_index");
                            if (bg.HasValue) { cell.BackgroundColor = Autodesk.AutoCAD.Colors.Color.FromColorIndex(Autodesk.AutoCAD.Colors.ColorMethod.ByAci, (short)bg.Value); }
                            string? align = OptStr(o, "alignment");
                            if (align != null) cell.Alignment = (CellAlignment)Enum.Parse(typeof(CellAlignment), align, true);
                        }
                        t.GenerateLayout();
                        return new JsonObject { ["handle"] = handle, ["cells_set"] = cells.Count };
                    });
                }
                case "table_insert_rows":
                {
                    string handle = ReqStr(p, "handle");
                    int at = (int)ReqDouble(p, "row"), count = (int)(OptDouble(p, "count") ?? 1);
                    double height = OptDouble(p, "height") ?? 0.3;
                    if (count < 1 || count > 50) throw Bad("count must be 1 to 50.");
                    return WithDb((doc, db, tr) =>
                    {
                        var t = OpenTable(tr, db, handle, true);
                        if (at < 0 || at > t.Rows.Count) throw Bad($"row must be 0 to {t.Rows.Count}.");
                        t.InsertRows(at, height, count);
                        t.GenerateLayout();
                        return new JsonObject { ["handle"] = handle, ["rows"] = t.Rows.Count };
                    });
                }
                case "table_delete_rows":
                {
                    string handle = ReqStr(p, "handle");
                    int at = (int)ReqDouble(p, "row"), count = (int)(OptDouble(p, "count") ?? 1);
                    return WithDb((doc, db, tr) =>
                    {
                        var t = OpenTable(tr, db, handle, true);
                        if (at < 0 || count < 1 || at + count > t.Rows.Count) throw Bad("Those rows are outside the table.");
                        if (count >= t.Rows.Count) throw Bad("A table must keep at least one row.");
                        t.DeleteRows(at, count);
                        t.GenerateLayout();
                        return new JsonObject { ["handle"] = handle, ["rows"] = t.Rows.Count };
                    });
                }
                case "table_insert_columns":
                {
                    string handle = ReqStr(p, "handle");
                    int at = (int)ReqDouble(p, "col"), count = (int)(OptDouble(p, "count") ?? 1);
                    double width = OptDouble(p, "width") ?? 1.5;
                    if (count < 1 || count > 20) throw Bad("count must be 1 to 20.");
                    return WithDb((doc, db, tr) =>
                    {
                        var t = OpenTable(tr, db, handle, true);
                        if (at < 0 || at > t.Columns.Count) throw Bad($"col must be 0 to {t.Columns.Count}.");
                        t.InsertColumns(at, width, count);
                        t.GenerateLayout();
                        return new JsonObject { ["handle"] = handle, ["cols"] = t.Columns.Count };
                    });
                }
                case "table_delete_columns":
                {
                    string handle = ReqStr(p, "handle");
                    int at = (int)ReqDouble(p, "col"), count = (int)(OptDouble(p, "count") ?? 1);
                    return WithDb((doc, db, tr) =>
                    {
                        var t = OpenTable(tr, db, handle, true);
                        if (at < 0 || count < 1 || at + count > t.Columns.Count) throw Bad("Those columns are outside the table.");
                        if (count >= t.Columns.Count) throw Bad("A table must keep at least one column.");
                        t.DeleteColumns(at, count);
                        t.GenerateLayout();
                        return new JsonObject { ["handle"] = handle, ["cols"] = t.Columns.Count };
                    });
                }
                case "table_merge_cells":
                {
                    string handle = ReqStr(p, "handle");
                    int r1 = (int)ReqDouble(p, "row1"), c1 = (int)ReqDouble(p, "col1");
                    int r2 = (int)ReqDouble(p, "row2"), c2 = (int)ReqDouble(p, "col2");
                    bool unmerge = p["unmerge"]?.GetValue<bool>() ?? false;
                    return WithDb((doc, db, tr) =>
                    {
                        var t = OpenTable(tr, db, handle, true);
                        CheckCell(t, r1, c1); CheckCell(t, r2, c2);
                        var range = CellRange.Create(t, Math.Min(r1, r2), Math.Min(c1, c2), Math.Max(r1, r2), Math.Max(c1, c2));
                        if (unmerge) t.UnmergeCells(range); else t.MergeCells(range);
                        t.GenerateLayout();
                        return new JsonObject { ["handle"] = handle, ["merged"] = !unmerge };
                    });
                }
                case "table_set_size":
                {
                    string handle = ReqStr(p, "handle");
                    var widths = p["col_widths"] as JsonArray;
                    var heights = p["row_heights"] as JsonArray;
                    if (widths == null && heights == null) throw Bad("Give col_widths, row_heights or both.");
                    return WithDb((doc, db, tr) =>
                    {
                        var t = OpenTable(tr, db, handle, true);
                        if (widths != null)
                        {
                            if (widths.Count != t.Columns.Count) throw Bad($"col_widths needs {t.Columns.Count} numbers.");
                            for (int c = 0; c < widths.Count; c++) t.Columns[c].Width = widths[c]!.GetValue<double>();
                        }
                        if (heights != null)
                        {
                            if (heights.Count != t.Rows.Count) throw Bad($"row_heights needs {t.Rows.Count} numbers.");
                            for (int r = 0; r < heights.Count; r++) t.Rows[r].Height = heights[r]!.GetValue<double>();
                        }
                        t.GenerateLayout();
                        return new JsonObject { ["handle"] = handle, ["rows"] = t.Rows.Count, ["cols"] = t.Columns.Count };
                    });
                }
            }
            return null;
        }
    }
}
#endif
