using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json.Nodes;
using Autodesk.AutoCAD.Colors;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;

namespace ShimmyBridge
{
    /// <summary>
    /// Draws a sheet frame on a layout's paper space: double border, title block on the right, notes column to its left,
    /// and the main area for plan and details. Also reports a layout's plot settings, so the corner problem can be read
    /// from real values. Geometry is in paper inches. UNVERIFIED in AutoCAD 2027 until a live run.
    /// </summary>
    internal static partial class Handlers
    {
        private const string FrameLayer = "SHIMMY_SHEET_FRAME";
        private const string TextLayer = "SHIMMY_SHEET_TEXT";
        private const double SheetMargin = 0.5;
        private const double TitleBlockWidth = 4.0;
        private const double NotesWidth = 5.0;
        private const double Gutter = 0.25;

        private static JsonNode? BuildSheet(JsonObject p)
        {
            string layoutName = ValidLayoutName(ReqStr(p, "layout"));
            string title = ReqStr(p, "title");
            string sheetNumber = OptStr(p, "sheet_number") ?? "";
            string project = OptStr(p, "project") ?? "";
            string date = OptStr(p, "date") ?? "";
            double w = ReqPositive(p, "width_in", 200);
            double h = ReqPositive(p, "height_in", 200);
            var notes = (p["notes"] as JsonArray) ?? new JsonArray();
            if (notes.Count > 30) throw Bad("At most 30 notes.");

            return WithDb((doc, db, tr) =>
            {
                Ctx.At("find layout " + layoutName);
                Layout layout = FindLayout(db, tr, layoutName);
                var psp = (BlockTableRecord)tr.GetObject(layout.BlockTableRecordId, OpenMode.ForWrite);

                Ctx.At("ensure frame layers");
                EnsureLayer(db, tr, FrameLayer, 7, LineWeight.LineWeight050);
                EnsureLayer(db, tr, TextLayer, 7, LineWeight.LineWeight025);

                double m = SheetMargin;
                double top = h - m;
                double tbX0 = w - m - TitleBlockWidth;
                double tbX1 = w - m;
                double notesX0 = tbX0 - NotesWidth;

                Ctx.At("outer and inner border");
                SheetRect(psp, tr, m, m, w - m, h - m, FrameLayer);
                SheetRect(psp, tr, m + 0.1, m + 0.1, w - m - 0.1, h - m - 0.1, TextLayer);

                Ctx.At("title block frame");
                SheetLine(psp, tr, tbX0, m, tbX0, h - m, FrameLayer);
                double yProject = top - 1.6;
                double yTitle = yProject - 3.2;
                double ySheet = yTitle - 4.2;
                double yDate = ySheet - 1.4;
                foreach (double y in new[] { yProject, yTitle, ySheet, yDate })
                {
                    SheetLine(psp, tr, tbX0, y, tbX1, y, FrameLayer);
                }

                Ctx.At("title block text");
                SheetText(psp, tr, "PROJECT", tbX0 + 0.15, top - 0.3, 0.15);
                SheetText(psp, tr, project, tbX0 + 0.15, top - 0.9, 0.3);
                SheetText(psp, tr, "TITLE", tbX0 + 0.15, yProject - 0.3, 0.15);
                SheetText(psp, tr, title, tbX0 + 0.15, yProject - 1.0, 0.45);
                SheetText(psp, tr, "SHEET", tbX0 + 0.15, yTitle - 0.3, 0.15);
                SheetText(psp, tr, sheetNumber, tbX0 + 0.15, yTitle - 1.9, 1.4);
                SheetText(psp, tr, "DATE", tbX0 + 0.15, ySheet - 0.3, 0.15);
                SheetText(psp, tr, date, tbX0 + 0.15, ySheet - 0.7, 0.3);

                Ctx.At("notes column");
                SheetLine(psp, tr, notesX0, m, notesX0, h - m, FrameLayer);
                SheetText(psp, tr, "NOTES", notesX0 + 0.2, top - 0.3, 0.25);
                double y0 = top - 0.9;
                for (int i = 0; i < notes.Count; i++)
                {
                    string note = Str(notes[i]) ?? "";
                    double y = y0 - i * 0.36;
                    if (y < m + 0.5) throw Bad("Notes do not fit on the sheet. Shorten or remove some.");
                    SheetText(psp, tr, $"{i + 1}. {note}", notesX0 + 0.2, y, 0.2);
                }

                // Main area for plan and details: between the gutter and the notes column.
                double mx0 = m + Gutter, my0 = m + Gutter, mx1 = notesX0 - Gutter, my1 = h - m - Gutter;
                Log.Info("Layouts", $"built sheet frame on '{layoutName}' {w}x{h}");
                return new JsonObject
                {
                    ["layout"] = layoutName,
                    ["main_area"] = new JsonArray(JsonValue.Create(mx0), JsonValue.Create(my0), JsonValue.Create(mx1), JsonValue.Create(my1)),
                    ["notes_count"] = notes.Count,
                };
            });
        }

        private static JsonNode? LayoutInfo(JsonObject p)
        {
            string name = ValidLayoutName(ReqStr(p, "name"));
            return WithDb((doc, db, tr) =>
            {
                Ctx.At("find layout " + name);
                Layout layout = FindLayout(db, tr, name);
                Ctx.At("read plot settings");
                return new JsonObject
                {
                    ["name"] = layout.LayoutName,
                    ["paper_size"] = layout.PlotPaperSize.ToString(),
                    ["paper_units"] = layout.PlotPaperUnits.ToString(),
                    ["rotation"] = layout.PlotRotation.ToString(),
                    ["plot_origin"] = layout.PlotOrigin.ToString(),
                    ["plot_window_area"] = layout.PlotWindowArea.ToString(),
                    ["plot_type"] = layout.PlotType.ToString(),
                    ["centred"] = layout.PlotCentered,
                    ["use_standard_scale"] = layout.UseStandardScale,
                    ["std_scale_type"] = layout.StdScaleType.ToString(),
                    ["media"] = layout.CanonicalMediaName,
                    ["plotter"] = layout.PlotConfigurationName,
                    ["plot_style_table"] = layout.CurrentStyleSheet,
                };
            });
        }

        private static void EnsureLayer(Database db, Transaction tr, string name, short colour, LineWeight weight)
        {
            var lt = (LayerTable)tr.GetObject(db.LayerTableId, OpenMode.ForRead);
            if (lt.Has(name)) return;
            lt.UpgradeOpen();
            var ltr = new LayerTableRecord
            {
                Name = name,
                Color = Color.FromColorIndex(ColorMethod.ByAci, colour),
                LineWeight = weight,
            };
            lt.Add(ltr);
            tr.AddNewlyCreatedDBObject(ltr, true);
        }

        private static void SheetRect(BlockTableRecord psp, Transaction tr, double x0, double y0, double x1, double y1, string layer)
        {
            var pl = new Polyline();
            pl.AddVertexAt(0, new Point2d(x0, y0), 0, 0, 0);
            pl.AddVertexAt(1, new Point2d(x1, y0), 0, 0, 0);
            pl.AddVertexAt(2, new Point2d(x1, y1), 0, 0, 0);
            pl.AddVertexAt(3, new Point2d(x0, y1), 0, 0, 0);
            pl.Closed = true;
            pl.Layer = layer;
            psp.AppendEntity(pl);
            tr.AddNewlyCreatedDBObject(pl, true);
        }

        private static void SheetLine(BlockTableRecord psp, Transaction tr, double x0, double y0, double x1, double y1, string layer)
        {
            var ln = new Line(new Point3d(x0, y0, 0), new Point3d(x1, y1, 0)) { Layer = layer };
            psp.AppendEntity(ln);
            tr.AddNewlyCreatedDBObject(ln, true);
        }

        private static void SheetText(BlockTableRecord psp, Transaction tr, string text, double x, double y, double height)
        {
            if (string.IsNullOrEmpty(text)) return;
            var t = new DBText { TextString = text, Position = new Point3d(x, y, 0), Height = height, Layer = TextLayer };
            psp.AppendEntity(t);
            tr.AddNewlyCreatedDBObject(t, true);
        }
    }
}
