using System.Text.Json.Nodes;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;

namespace ShimmyBridge
{
    /// <summary>
    /// Multi-line text (MTEXT) in model space, with a named text style (for example Annotative).
    /// Newlines in the text are written as \P. UNVERIFIED in AutoCAD 2027 until a live run.
    /// </summary>
    internal static partial class Handlers
    {
        private const int MaxMTextLength = 2000;

        private static JsonNode? AddMText(JsonObject p)
        {
            Ctx.At("validate mtext");
            Point3d pt = ReqPoint(p, "point");
            string text = OptStr(p, "text") ?? "";
            if (text.Length == 0 || text.Length > MaxMTextLength) throw Bad($"'text' must be 1 to {MaxMTextLength} characters.");
            double height = OptDouble(p, "height") ?? 0.125;
            if (height <= 0 || height > 10) throw Bad("'height' must be above 0 and at most 10 inches.");
            double width = OptDouble(p, "width") ?? 10.0;
            if (width <= 0 || width > 100) throw Bad("'width' must be above 0 and at most 100 inches.");
            string? layer = OptStr(p, "layer");
            string? style = OptStr(p, "style");
            int? colorIndex = ValidColorIndex(OptInt(p, "color_index"), allowZero: true);
            string? layoutName = OptStr(p, "layout") is string lay ? ValidLayoutName(lay) : null;

            return WithDb((doc, db, tr) =>
            {
                Ctx.At("create MTEXT entity");
                var mt = new MText();
                mt.SetDatabaseDefaults(db);
                mt.Location = pt;
                mt.TextHeight = height;
                mt.Width = width;
                mt.Contents = text;
                if (style != null) mt.TextStyleId = ResolveTextStyleId(db, tr, style);

                if (layoutName == null)
                {
                    Ctx.At("add to model space");
                    AddToModelSpace(db, tr, mt, layer, colorIndex);
                }
                else
                {
                    Ctx.At("find layout " + layoutName);
                    Layout layout = FindLayout(db, tr, layoutName);
                    Ctx.At("add to paper space of " + layoutName);
                    var psp = (BlockTableRecord)tr.GetObject(layout.BlockTableRecordId, OpenMode.ForWrite);
                    if (layer != null) mt.Layer = layer;
                    if (colorIndex.HasValue) mt.ColorIndex = colorIndex.Value;
                    psp.AppendEntity(mt);
                    tr.AddNewlyCreatedDBObject(mt, true);
                }
                return EntityJson(mt);
            });
        }

        /// <summary>Finds a text style by name. Refuses unknown names rather than falling back to Standard.</summary>
        private static ObjectId ResolveTextStyleId(Database db, Transaction tr, string name)
        {
            var table = (TextStyleTable)tr.GetObject(db.TextStyleTableId, OpenMode.ForRead);
            if (!table.Has(name)) throw new BridgeException("not_found", $"No text style named '{name}' in this drawing.");
            return table[name];
        }
    }
}
