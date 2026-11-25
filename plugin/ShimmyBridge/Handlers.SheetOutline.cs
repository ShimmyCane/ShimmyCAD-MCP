using System;
using System.Text.Json.Nodes;
using Autodesk.AutoCAD.Colors;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;

namespace ShimmyBridge
{
    /// <summary>
    /// No-plot sheet outlines in model space (todo v0.2 extra). A closed rectangle the size of a sheet, with its name
    /// above it, on a layer that does not plot. Each sheet gets its own area in model space so several sheets do not
    /// crowd each other. UNVERIFIED in AutoCAD 2027 until a live run.
    /// </summary>
    internal static partial class Handlers
    {
        private const string SheetOutlineLayer = "SHIMMY_SHEET_OUTLINE";

        private static JsonNode? AddSheetOutline(JsonObject p)
        {
            string name = ReqStr(p, "name");
            double x = ReqDouble(p, "x_in");
            double y = ReqDouble(p, "y_in");
            double w = ReqPositive(p, "width_in", 1000);
            double h = ReqPositive(p, "height_in", 1000);

            return WithDb((doc, db, tr) =>
            {
                Ctx.At("ensure the no-plot outline layer");
                var lt = (LayerTable)tr.GetObject(db.LayerTableId, OpenMode.ForRead);
                if (!lt.Has(SheetOutlineLayer))
                {
                    lt.UpgradeOpen();
                    var ltr = new LayerTableRecord
                    {
                        Name = SheetOutlineLayer,
                        Color = Color.FromColorIndex(ColorMethod.ByAci, 8),
                        IsPlottable = false,
                    };
                    lt.Add(ltr);
                    tr.AddNewlyCreatedDBObject(ltr, true);
                }

                Ctx.At("draw sheet rectangle");
                var pl = new Polyline();
                pl.AddVertexAt(0, new Point2d(x, y), 0, 0, 0);
                pl.AddVertexAt(1, new Point2d(x + w, y), 0, 0, 0);
                pl.AddVertexAt(2, new Point2d(x + w, y + h), 0, 0, 0);
                pl.AddVertexAt(3, new Point2d(x, y + h), 0, 0, 0);
                pl.Closed = true;
                AddToModelSpace(db, tr, pl, SheetOutlineLayer, null);

                Ctx.At("label sheet outline");
                var t = new DBText
                {
                    TextString = name,
                    Position = new Point3d(x, y + h + 1.0, 0),
                    Height = 1.0,
                };
                AddToModelSpace(db, tr, t, SheetOutlineLayer, null);

                Log.Info("Layouts", $"sheet outline '{name}' at {x},{y} size {w}x{h} (no plot)");
                return new JsonObject
                {
                    ["name"] = name,
                    ["layer"] = SheetOutlineLayer,
                    ["plottable"] = false,
                    ["handle"] = pl.Handle.ToString(),
                };
            });
        }
    }
}
